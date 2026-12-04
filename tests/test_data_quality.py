"""
Batería automatizada de pruebas de calidad de datos e integridad de negocio (QA)
para nonwoven-ops-bi-gmao sobre db/nonwoven_ops.db.

Ejecución:
    pytest tests/test_data_quality.py -v
"""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3

import pytest


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "db" / "nonwoven_ops.db"

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


@pytest.fixture(scope="module")
def db_conn() -> sqlite3.Connection:
    assert DB_PATH.exists(), f"No existe la base de datos SQLite en {DB_PATH}"
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    yield conn
    conn.close()


def test_01_tiempo_operativo_no_supera_planificado(db_conn: sqlite3.Connection) -> None:
    """Regla 1: Ninguna OF puede tener tiempo_operativo_h > tiempo_planificado_h."""
    invalid = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM clean_ordenes_fabricacion
        WHERE tiempo_operativo_h > tiempo_planificado_h
           OR tiempo_operativo_h < 0
           OR tiempo_planificado_h <= 0
        """
    ).fetchone()[0]
    assert invalid == 0, f"Se encontraron {invalid} OFs con tiempos operativos/planificados inválidos."


def test_02_merma_no_negativa_ni_superior_a_produccion_total(db_conn: sqlite3.Connection) -> None:
    """Regla 2: Ninguna merma puede ser negativa ni superar la producción total (buena + merma)."""
    invalid = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM clean_ordenes_fabricacion
        WHERE merma_scrap < 0
           OR cantidad_buena < 0
           OR merma_scrap > (cantidad_buena + merma_scrap)
        """
    ).fetchone()[0]
    assert invalid == 0, f"Se encontraron {invalid} OFs con merma negativa o inconsistente."


def test_03_gmao_referencia_maquinas_existentes(db_conn: sqlite3.Connection) -> None:
    """Regla 3: El 100% de las OT del GMAO deben referenciar una máquina existente en clean_maestros_maquinas."""
    orphans = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM clean_ordenes_trabajo_gmao g
        LEFT JOIN clean_maestros_maquinas m ON g.cod_maquina = m.cod_maquina
        WHERE m.cod_maquina IS NULL
           OR g.cod_maquina != TRIM(g.cod_maquina)
        """
    ).fetchone()[0]
    assert orphans == 0, f"Se encontraron {orphans} OTs de GMAO huérfanas o con espacios en cod_maquina."


def test_04_gmao_fechas_coherentes_y_horas_no_nulas(db_conn: sqlite3.Connection) -> None:
    """Regla 4: Ninguna OT tiene fecha_fin anterior a fecha_inicio ni horas_reparacion nulas/negativas."""
    invalid = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM clean_ordenes_trabajo_gmao
        WHERE fecha_fin < fecha_inicio
           OR horas_reparacion IS NULL
           OR horas_reparacion < 0
        """
    ).fetchone()[0]
    assert invalid == 0, f"Se encontraron {invalid} OTs de GMAO con cronología o duración inválida."


def test_05_cero_doble_conteo_en_vw_calidad(db_conn: sqlite3.Connection) -> None:
    """Regla 5: La suma de cantidad_buena y merma_scrap en vw_calidad_sin_doble_conteo coincide exactamente con clean_ordenes_fabricacion."""
    of_rows, of_buena, of_merma = db_conn.execute(
        """
        SELECT COUNT(*), ROUND(SUM(cantidad_buena), 2), ROUND(SUM(merma_scrap), 2)
        FROM clean_ordenes_fabricacion
        """
    ).fetchone()

    vw_rows, vw_buena, vw_merma, vw_defectos = db_conn.execute(
        """
        SELECT COUNT(*), ROUND(SUM(cantidad_buena), 2), ROUND(SUM(merma_scrap), 2), SUM(conteo_defectos)
        FROM vw_calidad_sin_doble_conteo
        """
    ).fetchone()

    total_inc = db_conn.execute("SELECT COUNT(*) FROM clean_incidencias_calidad").fetchone()[0]

    assert vw_rows == of_rows, f"Conteo de filas distinto: OF={of_rows}, VW={vw_rows}"
    assert vw_buena == of_buena, f"Doble conteo en cantidad_buena: OF={of_buena}, VW={vw_buena}"
    assert vw_merma == of_merma, f"Doble conteo en merma_scrap: OF={of_merma}, VW={vw_merma}"
    assert vw_defectos == total_inc, f"Pérdida de incidencias al agregar: clean={total_inc}, VW={vw_defectos}"


def test_06_sin_duplicados_id_of_en_capa_clean(db_conn: sqlite3.Connection) -> None:
    """Regla 6: No existen duplicados de id_of en clean_ordenes_fabricacion (y sí se preservan en raw para auditoría)."""
    dup_clean = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT id_of
            FROM clean_ordenes_fabricacion
            GROUP BY id_of
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    raw_count = db_conn.execute("SELECT COUNT(*) FROM raw_ordenes_fabricacion").fetchone()[0]
    clean_count = db_conn.execute("SELECT COUNT(*) FROM clean_ordenes_fabricacion").fetchone()[0]

    assert dup_clean == 0, f"Existen {dup_clean} id_of duplicados en clean_ordenes_fabricacion."
    assert raw_count > clean_count, "La capa raw_ordenes_fabricacion debe conservar los duplicados originales para auditoría."


def test_07_fibra_reciclada_construccion_minimo_80_pct(db_conn: sqlite3.Connection) -> None:
    """Regla 7: Todas las referencias de la familia Construcción tienen pct_fibra_reciclada >= 80%."""
    total_const = db_conn.execute(
        "SELECT COUNT(*) FROM clean_maestros_productos WHERE familia = 'Construcción'"
    ).fetchone()[0]
    below_80 = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM clean_maestros_productos
        WHERE familia = 'Construcción'
          AND (pct_fibra_reciclada < 80.0 OR pct_fibra_reciclada > 85.0)
        """
    ).fetchone()[0]

    assert total_const > 0, "No se encontraron referencias de la familia Construcción."
    assert below_80 == 0, f"Hay {below_80} referencias de Construcción fuera del rango [80%, 85%] de fibra reciclada."


def test_08_integridad_referencial_y_fechas_iso(db_conn: sqlite3.Connection) -> None:
    """Regla 8: Cero violaciones de claves foráneas y 100% de fechas normalizadas en formato ISO-8601."""
    fk_violations = db_conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert fk_violations == [], f"Violaciones de integridad referencial: {fk_violations}"

    bad_of_dates = [
        row[0]
        for row in db_conn.execute("SELECT fecha FROM clean_ordenes_fabricacion").fetchall()
        if not ISO_DATE_RE.match(str(row[0]))
    ]
    bad_inc_dates = [
        row[0]
        for row in db_conn.execute("SELECT fecha_deteccion FROM clean_incidencias_calidad").fetchall()
        if not ISO_DATE_RE.match(str(row[0]))
    ]
    bad_gmao_dates = [
        (r[0], r[1])
        for r in db_conn.execute("SELECT fecha_inicio, fecha_fin FROM clean_ordenes_trabajo_gmao").fetchall()
        if not ISO_DATETIME_RE.match(str(r[0])) or not ISO_DATETIME_RE.match(str(r[1]))
    ]

    assert bad_of_dates == [], f"Fechas no ISO en clean_ordenes_fabricacion: {bad_of_dates[:5]}"
    assert bad_inc_dates == [], f"Fechas no ISO en clean_incidencias_calidad: {bad_inc_dates[:5]}"
    assert bad_gmao_dates == [], f"Timestamps no ISO en clean_ordenes_trabajo_gmao: {bad_gmao_dates[:5]}"


def test_09_kpis_oee_en_rango_valido_y_vision_artificial(db_conn: sqlite3.Connection) -> None:
    """Regla 9: OEE y sus 3 factores están en [0, 1] y existen alertas trazables de Vision_Artificial_Linea."""
    invalid_oee = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM vw_oee_diario_maquina
        WHERE disponibilidad < 0 OR disponibilidad > 1
           OR rendimiento < 0 OR rendimiento > 1.05
           OR calidad < 0 OR calidad > 1
           OR oee < 0 OR oee > 1
           OR coste_merma_eur < 0
        """
    ).fetchone()[0]
    va_alerts_vw = db_conn.execute(
        "SELECT SUM(conteo_alertas_vision_artificial) FROM vw_calidad_sin_doble_conteo"
    ).fetchone()[0]
    va_alerts_clean = db_conn.execute(
        "SELECT COUNT(*) FROM clean_incidencias_calidad WHERE origen_deteccion = 'Vision_Artificial_Linea'"
    ).fetchone()[0]

    assert invalid_oee == 0, f"Se encontraron {invalid_oee} filas en vw_oee_diario_maquina fuera de rango."
    assert va_alerts_vw > 0 and va_alerts_vw == va_alerts_clean, (
        f"Inconsistencia en alertas Vision_Artificial_Linea: VW={va_alerts_vw}, clean={va_alerts_clean}"
    )
