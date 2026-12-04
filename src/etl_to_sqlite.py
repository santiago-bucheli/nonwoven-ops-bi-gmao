"""
Pipeline ETL de calidad de datos (Arquitectura de 3 capas) para nonwoven-ops-bi-gmao.

Ingiere los libros Excel en data/raw_excel/ hacia db/nonwoven_ops.db:
  - Capa 1 (Bronze / raw_*):   Ingesta intacta de las 5 hojas para trazabilidad y auditoría.
  - Capa 2 (Silver / clean_*): Tablas depuradas con claves consistentes, tipos normalizados,
                               integridad referencial (PRIMARY KEY / FOREIGN KEY) y reglas
                               de calidad aplicadas.
  - Capa 3 (Gold / mart_*):    Vistas analíticas listas para KPIs de OEE, GMAO y Calidad.

Adicionalmente:
  - Exporta las tablas clean_* en CSV a data/clean_exports/.
  - Genera automáticamente el informe de auditoría en docs/log_limpieza_datos.md.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_EXCEL_DIR = PROJECT_ROOT / "data" / "raw_excel"
CLEAN_EXPORTS_DIR = PROJECT_ROOT / "data" / "clean_exports"
DB_PATH = PROJECT_ROOT / "db" / "nonwoven_ops.db"
AUDIT_LOG_PATH = PROJECT_ROOT / "docs" / "log_limpieza_datos.md"

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")
DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%Y/%m/%d %H:%M:%S",
)


def parse_date_to_iso(value: Any) -> tuple[str, bool]:
    """Convierte una fecha con formato mixto a YYYY-MM-DD. Devuelve (iso_str, was_corrected)."""
    if pd.isna(value):
        raise ValueError("Fecha nula no permitida en registro transaccional.")
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%Y-%m-%d"), True

    text = str(value).strip()
    if ISO_DATE_RE.match(text):
        return text, False

    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d"), True
        except ValueError:
            continue

    dt = pd.to_datetime(text, dayfirst=True)
    return dt.strftime("%Y-%m-%d"), True


def parse_datetime_to_iso(value: Any) -> tuple[str, bool]:
    """Convierte un timestamp con formato mixto a YYYY-MM-DD HH:MM:SS."""
    if pd.isna(value):
        raise ValueError("Timestamp nulo no permitido en orden GMAO.")
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%Y-%m-%d %H:%M:%S"), True

    text = str(value).strip()
    if ISO_DATETIME_RE.match(text):
        return text, False

    for fmt in DATETIME_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S"), True
        except ValueError:
            continue

    dt = pd.to_datetime(text, dayfirst=True)
    return dt.strftime("%Y-%m-%d %H:%M:%S"), True


def trim_machine_code(df: pd.DataFrame, col: str = "cod_maquina") -> int:
    """Elimina espacios al inicio/fin en cod_maquina y devuelve cuántos registros cambiaron."""
    original = df[col].astype(str)
    cleaned = original.str.strip().str.upper()
    changed = int((original != cleaned).sum())
    df[col] = cleaned
    return changed


def create_clean_schema(conn: sqlite3.Connection) -> None:
    """Crea el esquema relacional de la Capa 2 (clean_*) con claves y restricciones."""
    ddl = """
    PRAGMA foreign_keys = OFF;

    DROP VIEW IF EXISTS mart_oee_diario_maquina;
    DROP VIEW IF EXISTS mart_gmao_fiabilidad_maquina;
    DROP VIEW IF EXISTS mart_calidad_vision_producto;

    DROP TABLE IF EXISTS clean_incidencias_calidad;
    DROP TABLE IF EXISTS clean_ordenes_fabricacion;
    DROP TABLE IF EXISTS clean_ordenes_trabajo_gmao;
    DROP TABLE IF EXISTS clean_maestros_productos;
    DROP TABLE IF EXISTS clean_maestros_maquinas;

    CREATE TABLE clean_maestros_maquinas (
        cod_maquina            TEXT PRIMARY KEY,
        nombre_maquina         TEXT NOT NULL,
        seccion                TEXT NOT NULL,
        velocidad_nominal_hora REAL NOT NULL CHECK (velocidad_nominal_hora > 0),
        coste_horario_eur      REAL NOT NULL CHECK (coste_horario_eur >= 0),
        criticidad             TEXT NOT NULL
    );

    CREATE TABLE clean_maestros_productos (
        cod_producto           TEXT PRIMARY KEY,
        nombre_producto        TEXT NOT NULL,
        familia                TEXT NOT NULL,
        gramaje_gsm            INTEGER NOT NULL CHECK (gramaje_gsm > 0),
        pct_fibra_reciclada    REAL NOT NULL CHECK (pct_fibra_reciclada BETWEEN 0 AND 100),
        coste_estandar_eur     REAL NOT NULL CHECK (coste_estandar_eur >= 0)
    );

    CREATE TABLE clean_ordenes_fabricacion (
        id_of                  TEXT PRIMARY KEY,
        fecha                  TEXT NOT NULL,
        turno                  TEXT NOT NULL CHECK (turno IN ('M', 'T', 'N')),
        cod_maquina            TEXT NOT NULL,
        cod_producto           TEXT NOT NULL,
        tiempo_planificado_h   REAL NOT NULL CHECK (tiempo_planificado_h >= 0),
        tiempo_operativo_h     REAL NOT NULL CHECK (tiempo_operativo_h >= 0),
        cantidad_buena         REAL NOT NULL CHECK (cantidad_buena >= 0),
        merma_scrap            REAL NOT NULL CHECK (merma_scrap >= 0),
        causa_merma            TEXT NOT NULL,
        entrega_a_tiempo       INTEGER NOT NULL CHECK (entrega_a_tiempo IN (0, 1)),
        FOREIGN KEY (cod_maquina) REFERENCES clean_maestros_maquinas(cod_maquina),
        FOREIGN KEY (cod_producto) REFERENCES clean_maestros_productos(cod_producto)
    );

    CREATE TABLE clean_incidencias_calidad (
        id_incidencia          TEXT PRIMARY KEY,
        id_of                  TEXT NOT NULL,
        fecha_deteccion        TEXT NOT NULL,
        cod_maquina            TEXT NOT NULL,
        cod_producto           TEXT NOT NULL,
        origen_deteccion       TEXT NOT NULL,
        tipo_defecto           TEXT NOT NULL,
        severidad              TEXT NOT NULL CHECK (severidad IN ('Menor', 'Mayor', 'Crítica')),
        unidades_afectadas     REAL NOT NULL CHECK (unidades_afectadas >= 0),
        accion_tomada          TEXT NOT NULL,
        FOREIGN KEY (id_of) REFERENCES clean_ordenes_fabricacion(id_of),
        FOREIGN KEY (cod_maquina) REFERENCES clean_maestros_maquinas(cod_maquina),
        FOREIGN KEY (cod_producto) REFERENCES clean_maestros_productos(cod_producto)
    );

    CREATE TABLE clean_ordenes_trabajo_gmao (
        id_ot                  TEXT PRIMARY KEY,
        cod_maquina            TEXT NOT NULL,
        tipo_mantenimiento     TEXT NOT NULL CHECK (tipo_mantenimiento IN ('Preventivo', 'Correctivo')),
        fecha_inicio           TEXT NOT NULL,
        fecha_fin              TEXT NOT NULL,
        horas_reparacion       REAL NOT NULL CHECK (horas_reparacion >= 0),
        causa_raiz             TEXT NOT NULL,
        coste_repuestos_eur    REAL NOT NULL CHECK (coste_repuestos_eur >= 0),
        FOREIGN KEY (cod_maquina) REFERENCES clean_maestros_maquinas(cod_maquina)
    );

    CREATE INDEX idx_clean_of_fecha_maq ON clean_ordenes_fabricacion(fecha, cod_maquina);
    CREATE INDEX idx_clean_of_producto ON clean_ordenes_fabricacion(cod_producto);
    CREATE INDEX idx_clean_inc_of ON clean_incidencias_calidad(id_of);
    CREATE INDEX idx_clean_inc_origen ON clean_incidencias_calidad(origen_deteccion);
    CREATE INDEX idx_clean_gmao_maq_tipo ON clean_ordenes_trabajo_gmao(cod_maquina, tipo_mantenimiento);

    PRAGMA foreign_keys = ON;
    """
    conn.executescript(ddl)


def create_gold_views(conn: sqlite3.Connection) -> None:
    """Crea la Capa 3 (Gold / mart_*) con vistas analíticas para BI."""
    sql_views = """
    CREATE VIEW mart_oee_diario_maquina AS
    SELECT
        f.fecha,
        f.cod_maquina,
        m.nombre_maquina,
        m.criticidad,
        COUNT(*) AS num_ofs,
        ROUND(SUM(f.tiempo_planificado_h), 2) AS horas_planificadas,
        ROUND(SUM(f.tiempo_operativo_h), 2) AS horas_operativas,
        ROUND(SUM(f.cantidad_buena), 2) AS cantidad_buena_m2,
        ROUND(SUM(f.merma_scrap), 2) AS merma_scrap_m2,
        ROUND(
            CASE WHEN SUM(f.tiempo_planificado_h) > 0
                 THEN SUM(f.tiempo_operativo_h) / SUM(f.tiempo_planificado_h)
                 ELSE 0 END, 4
        ) AS disponibilidad,
        ROUND(
            CASE WHEN SUM(f.tiempo_operativo_h) * m.velocidad_nominal_hora > 0
                 THEN (SUM(f.cantidad_buena) + SUM(f.merma_scrap))
                      / (SUM(f.tiempo_operativo_h) * m.velocidad_nominal_hora)
                 ELSE 0 END, 4
        ) AS rendimiento,
        ROUND(
            CASE WHEN (SUM(f.cantidad_buena) + SUM(f.merma_scrap)) > 0
                 THEN SUM(f.cantidad_buena) / (SUM(f.cantidad_buena) + SUM(f.merma_scrap))
                 ELSE 0 END, 4
        ) AS calidad,
        ROUND(
            CASE WHEN SUM(f.tiempo_planificado_h) * m.velocidad_nominal_hora > 0
                 THEN SUM(f.cantidad_buena) / (SUM(f.tiempo_planificado_h) * m.velocidad_nominal_hora)
                 ELSE 0 END, 4
        ) AS oee,
        ROUND(AVG(f.entrega_a_tiempo), 4) AS pct_otif
    FROM clean_ordenes_fabricacion f
    JOIN clean_maestros_maquinas m ON f.cod_maquina = m.cod_maquina
    GROUP BY f.fecha, f.cod_maquina, m.nombre_maquina, m.criticidad;

    CREATE VIEW mart_gmao_fiabilidad_maquina AS
    SELECT
        g.cod_maquina,
        m.nombre_maquina,
        m.criticidad,
        COUNT(*) AS total_ots,
        SUM(CASE WHEN g.tipo_mantenimiento = 'Correctivo' THEN 1 ELSE 0 END) AS ots_correctivas,
        SUM(CASE WHEN g.tipo_mantenimiento = 'Preventivo' THEN 1 ELSE 0 END) AS ots_preventivas,
        ROUND(SUM(g.horas_reparacion), 2) AS horas_parada_total,
        ROUND(
            SUM(CASE WHEN g.tipo_mantenimiento = 'Correctivo' THEN g.horas_reparacion ELSE 0 END), 2
        ) AS horas_parada_correctiva,
        ROUND(
            AVG(CASE WHEN g.tipo_mantenimiento = 'Correctivo' THEN g.horas_reparacion END), 2
        ) AS mttr_horas,
        ROUND(SUM(g.coste_repuestos_eur), 2) AS coste_repuestos_eur,
        ROUND(SUM(g.horas_reparacion * m.coste_horario_eur), 2) AS coste_parada_estimado_eur
    FROM clean_ordenes_trabajo_gmao g
    JOIN clean_maestros_maquinas m ON g.cod_maquina = m.cod_maquina
    GROUP BY g.cod_maquina, m.nombre_maquina, m.criticidad;

    CREATE VIEW mart_calidad_vision_producto AS
    SELECT
        i.cod_producto,
        p.familia,
        p.pct_fibra_reciclada,
        i.origen_deteccion,
        i.severidad,
        COUNT(*) AS num_incidencias,
        COUNT(DISTINCT i.id_of) AS ofs_afectadas,
        ROUND(SUM(i.unidades_afectadas), 2) AS total_unidades_afectadas
    FROM clean_incidencias_calidad i
    JOIN clean_maestros_productos p ON i.cod_producto = p.cod_producto
    GROUP BY i.cod_producto, p.familia, p.pct_fibra_reciclada, i.origen_deteccion, i.severidad;
    """
    conn.executescript(sql_views)


def write_audit_log(audit: dict[str, Any]) -> None:
    """Genera el documento de auditoría en docs/log_limpieza_datos.md."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    neg_rows_md = "\n".join(
        f"| `{r['id_of']}` | `{r['cod_maquina']}` | `{r['fecha']}` | `{r['valor_original']}` | `{r['valor_corregido']}` | {r['regla']} |"
        for r in audit["detalle_merma_negativa"]
    )

    null_hr_rows_md = "\n".join(
        f"| `{r['id_ot']}` | `{r['cod_maquina']}` | `{r['fecha_inicio']}` | `{r['fecha_fin']}` | `NULL` | `{r['valor_imputado']}` | {r['regla']} |"
        for r in audit["detalle_horas_nulas"]
    )

    content = f"""# Log de Auditoría y Limpieza de Datos — `nonwoven-ops-bi-gmao`

- **Fecha de ejecución (UTC):** `{audit['executed_at_utc']}`
- **Base de datos destino:** `db/nonwoven_ops.db`
- **Fuentes ingeridas:**
  - `data/raw_excel/export_erp_produccion.xlsx` (4 hojas)
  - `data/raw_excel/export_gmao_mantenimiento.xlsx` (1 hoja)
- **Integridad referencial (`PRAGMA foreign_key_check`):** `{audit['fk_violations']} violaciones`

---

## 1. Resumen de Volúmenes por Capa (Bronze `raw_*` vs Silver `clean_*`)

| Tabla | Registros `raw_*` | Registros `clean_*` | Diferencia | Motivo |
| :--- | ---: | ---: | ---: | :--- |
| `maestros_maquinas` | {audit['counts']['maquinas_raw']} | {audit['counts']['maquinas_clean']} | 0 | Catálogo maestro íntegro |
| `maestros_productos` | {audit['counts']['productos_raw']} | {audit['counts']['productos_clean']} | 0 | Catálogo maestro íntegro |
| `ordenes_fabricacion` | {audit['counts']['of_raw']} | {audit['counts']['of_clean']} | -{audit['anomalies']['duplicados_id_of']} | Eliminación de duplicados exactos de `id_of` |
| `incidencias_calidad` | {audit['counts']['inc_raw']} | {audit['counts']['inc_clean']} | 0 | Normalización en sitio (fechas y claves) |
| `ordenes_trabajo_gmao` | {audit['counts']['gmao_raw']} | {audit['counts']['gmao_clean']} | 0 | Normalización en sitio e imputación de nulos |

---

## 2. Resumen de Anomalías Detectadas y Corregidas

| # | Tipo de Anomalía | Tabla(s) Afectada(s) | Registros Corregidos / Limpiados | Regla de Saneamiento Aplicada |
| :-: | :--- | :--- | ---: | :--- |
| 1 | **Duplicados exactos de `id_of`** | `ordenes_fabricacion` | **{audit['anomalies']['duplicados_id_of']}** | Deduplicación por clave primaria `id_of` conservando la primera ocurrencia (`keep='first'`). |
| 2 | **Formatos de fecha mixtos** | `ordenes_fabricacion` ({audit['anomalies']['fechas_mixtas_of']}), `incidencias_calidad` ({audit['anomalies']['fechas_mixtas_inc']}), `ordenes_trabajo_gmao` ({audit['anomalies']['fechas_mixtas_gmao']} filas / {audit['anomalies']['fechas_mixtas_gmao_campos']} campos) | **{audit['anomalies']['fechas_mixtas_total_registros']}** | Normalización estricta a estándar ISO-8601 (`YYYY-MM-DD` y `YYYY-MM-DD HH:MM:SS`). |
| 3 | **Espacios en blanco en `cod_maquina`** | `ordenes_fabricacion` ({audit['anomalies']['espacios_of']}), `incidencias_calidad` ({audit['anomalies']['espacios_inc']}), `ordenes_trabajo_gmao` ({audit['anomalies']['espacios_gmao']}) | **{audit['anomalies']['espacios_total']}** | Limpieza con `TRIM` (`str.strip().str.upper()`) para garantizar joins e integridad referencial con `clean_maestros_maquinas`. |
| 4 | **Merma negativa (`merma_scrap < 0`)** | `ordenes_fabricacion` | **{audit['anomalies']['merma_negativa']}** | Anulación de valores negativos inválidos a `0.0` (conservando registro original en `raw_ordenes_fabricacion` para auditoría). |
| 5 | **Horas de reparación nulas (`horas_reparacion IS NULL`)** | `ordenes_trabajo_gmao` | **{audit['anomalies']['horas_reparacion_nulas']}** | Imputación determinista mediante diferencia `(fecha_fin - fecha_inicio)` en horas redondeada a 2 decimales. |

---

## 3. Detalle de Correcciones Críticas de Negocio

### 3.1 Registros con `merma_scrap` negativa corregidos

| `id_of` | `cod_maquina` | `fecha` | Valor Original (`raw`) | Valor Corregido (`clean`) | Regla Aplicada |
| :--- | :--- | :--- | ---: | ---: | :--- |
{neg_rows_md}

### 3.2 Registros con `horas_reparacion` nula imputados

| `id_ot` | `cod_maquina` | `fecha_inicio` | `fecha_fin` | Valor Original (`raw`) | Valor Imputado (`clean`) | Regla Aplicada |
| :--- | :--- | :--- | :--- | ---: | ---: | :--- |
{null_hr_rows_md}

---

## 4. Arquitectura de 3 Capas Generada en `db/nonwoven_ops.db`

1. **Capa Bronze (`raw_*`)**: `raw_maestros_maquinas`, `raw_maestros_productos`, `raw_ordenes_fabricacion`, `raw_incidencias_calidad`, `raw_ordenes_trabajo_gmao` — copia fiel sin alterar para auditoría y reprocesamiento.
2. **Capa Silver (`clean_*`)**: `clean_maestros_maquinas`, `clean_maestros_productos`, `clean_ordenes_fabricacion`, `clean_incidencias_calidad`, `clean_ordenes_trabajo_gmao` — esquema tipado con `PRIMARY KEY`, `FOREIGN KEY`, `CHECK` constraints e índices analíticos.
3. **Capa Gold (`mart_*`)**: Vistas `mart_oee_diario_maquina`, `mart_gmao_fiabilidad_maquina`, `mart_calidad_vision_producto` listas para consumo en SQL y Power BI.
"""
    AUDIT_LOG_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    erp_path = RAW_EXCEL_DIR / "export_erp_produccion.xlsx"
    gmao_path = RAW_EXCEL_DIR / "export_gmao_mantenimiento.xlsx"

    if not erp_path.exists() or not gmao_path.exists():
        raise FileNotFoundError(
            "No se encontraron los ficheros Excel en data/raw_excel/. "
            "Ejecuta primero src/generate_synthetic_data.py."
        )

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLEAN_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Lectura preservando cadenas originales para auditoría raw_*
    raw_maquinas = pd.read_excel(erp_path, sheet_name="Maestros_Maquinas", dtype={"cod_maquina": str})
    raw_productos = pd.read_excel(erp_path, sheet_name="Maestros_Productos", dtype={"cod_producto": str})
    raw_of = pd.read_excel(
        erp_path,
        sheet_name="Ordenes_Fabricacion",
        dtype={"fecha": str, "turno": str, "id_of": str, "cod_maquina": str, "cod_producto": str},
    )
    raw_inc = pd.read_excel(
        erp_path,
        sheet_name="Incidencias_Calidad",
        dtype={
            "id_incidencia": str,
            "id_of": str,
            "fecha_deteccion": str,
            "cod_maquina": str,
            "cod_producto": str,
        },
    )
    raw_gmao = pd.read_excel(
        gmao_path,
        sheet_name="Ordenes_Trabajo_GMAO",
        dtype={"id_ot": str, "cod_maquina": str, "fecha_inicio": str, "fecha_fin": str},
    )

    with sqlite3.connect(DB_PATH) as conn:
        # =====================================================================
        # CAPA 1 (BRONZE): Ingesta intacta raw_* para auditoría
        # =====================================================================
        raw_maquinas.to_sql("raw_maestros_maquinas", conn, if_exists="replace", index=False)
        raw_productos.to_sql("raw_maestros_productos", conn, if_exists="replace", index=False)
        raw_of.to_sql("raw_ordenes_fabricacion", conn, if_exists="replace", index=False)
        raw_inc.to_sql("raw_incidencias_calidad", conn, if_exists="replace", index=False)
        raw_gmao.to_sql("raw_ordenes_trabajo_gmao", conn, if_exists="replace", index=False)

        # =====================================================================
        # CAPA 2 (SILVER): Limpieza y normalización con métricas de auditoría
        # =====================================================================
        clean_maquinas = raw_maquinas.copy()
        clean_maquinas["cod_maquina"] = clean_maquinas["cod_maquina"].str.strip().str.upper()

        clean_productos = raw_productos.copy()
        clean_productos["cod_producto"] = clean_productos["cod_producto"].str.strip().str.upper()

        # --- Ordenes_Fabricacion ---
        clean_of = raw_of.copy()
        clean_of["id_of"] = clean_of["id_of"].str.strip().str.upper()
        dup_of_count = int(clean_of.duplicated(subset=["id_of"], keep="first").sum())
        clean_of = clean_of.drop_duplicates(subset=["id_of"], keep="first").reset_index(drop=True)

        ws_of_count = trim_machine_code(clean_of, "cod_maquina")
        clean_of["cod_producto"] = clean_of["cod_producto"].str.strip().str.upper()
        clean_of["turno"] = clean_of["turno"].str.strip().str.upper()

        fechas_of_norm = []
        fechas_mixtas_of = 0
        for val in clean_of["fecha"]:
            iso, corrected = parse_date_to_iso(val)
            fechas_of_norm.append(iso)
            if corrected:
                fechas_mixtas_of += 1
        clean_of["fecha"] = fechas_of_norm

        neg_mask = clean_of["merma_scrap"] < 0
        detalle_merma_negativa = []
        for row in clean_of.loc[neg_mask].itertuples(index=False):
            detalle_merma_negativa.append(
                {
                    "id_of": row.id_of,
                    "cod_maquina": row.cod_maquina,
                    "fecha": row.fecha,
                    "valor_original": round(float(row.merma_scrap), 2),
                    "valor_corregido": 0.0,
                    "regla": "Clamp a 0.0 por merma negativa inválida",
                }
            )
        merma_neg_count = int(neg_mask.sum())
        clean_of.loc[neg_mask, "merma_scrap"] = 0.0

        clean_of["entrega_a_tiempo"] = clean_of["entrega_a_tiempo"].astype(int)

        # --- Incidencias_Calidad ---
        clean_inc = raw_inc.copy()
        clean_inc["id_incidencia"] = clean_inc["id_incidencia"].str.strip().str.upper()
        clean_inc["id_of"] = clean_inc["id_of"].str.strip().str.upper()
        ws_inc_count = trim_machine_code(clean_inc, "cod_maquina")
        clean_inc["cod_producto"] = clean_inc["cod_producto"].str.strip().str.upper()

        fechas_inc_norm = []
        fechas_mixtas_inc = 0
        for val in clean_inc["fecha_deteccion"]:
            iso, corrected = parse_date_to_iso(val)
            fechas_inc_norm.append(iso)
            if corrected:
                fechas_mixtas_inc += 1
        clean_inc["fecha_deteccion"] = fechas_inc_norm

        # --- Ordenes_Trabajo_GMAO ---
        clean_gmao = raw_gmao.copy()
        clean_gmao["id_ot"] = clean_gmao["id_ot"].str.strip().str.upper()
        ws_gmao_count = trim_machine_code(clean_gmao, "cod_maquina")

        ini_norm, fin_norm = [], []
        fechas_mixtas_gmao_filas = 0
        fechas_mixtas_gmao_campos = 0
        for v_ini, v_fin in zip(clean_gmao["fecha_inicio"], clean_gmao["fecha_fin"]):
            iso_ini, c_ini = parse_datetime_to_iso(v_ini)
            iso_fin, c_fin = parse_datetime_to_iso(v_fin)
            ini_norm.append(iso_ini)
            fin_norm.append(iso_fin)
            if c_ini:
                fechas_mixtas_gmao_campos += 1
            if c_fin:
                fechas_mixtas_gmao_campos += 1
            if c_ini or c_fin:
                fechas_mixtas_gmao_filas += 1

        clean_gmao["fecha_inicio"] = ini_norm
        clean_gmao["fecha_fin"] = fin_norm

        null_hr_mask = clean_gmao["horas_reparacion"].isna()
        detalle_horas_nulas = []
        for idx in clean_gmao.index[null_hr_mask]:
            dt_ini = datetime.strptime(clean_gmao.at[idx, "fecha_inicio"], "%Y-%m-%d %H:%M:%S")
            dt_fin = datetime.strptime(clean_gmao.at[idx, "fecha_fin"], "%Y-%m-%d %H:%M:%S")
            imputado = round(max(0.0, (dt_fin - dt_ini).total_seconds() / 3600.0), 2)
            clean_gmao.at[idx, "horas_reparacion"] = imputado
            detalle_horas_nulas.append(
                {
                    "id_ot": clean_gmao.at[idx, "id_ot"],
                    "cod_maquina": clean_gmao.at[idx, "cod_maquina"],
                    "fecha_inicio": clean_gmao.at[idx, "fecha_inicio"],
                    "fecha_fin": clean_gmao.at[idx, "fecha_fin"],
                    "valor_imputado": imputado,
                    "regla": "Imputación determinista (fecha_fin - fecha_inicio)",
                }
            )
        horas_nulas_count = int(null_hr_mask.sum())

        # Reordenar columnas de clean_of para coincidir con el DDL
        clean_of = clean_of[
            [
                "id_of",
                "fecha",
                "turno",
                "cod_maquina",
                "cod_producto",
                "tiempo_planificado_h",
                "tiempo_operativo_h",
                "cantidad_buena",
                "merma_scrap",
                "causa_merma",
                "entrega_a_tiempo",
            ]
        ]

        # Crear esquema relacional y cargar en orden de dependencias FK
        create_clean_schema(conn)
        clean_maquinas.to_sql("clean_maestros_maquinas", conn, if_exists="append", index=False)
        clean_productos.to_sql("clean_maestros_productos", conn, if_exists="append", index=False)
        clean_of.to_sql("clean_ordenes_fabricacion", conn, if_exists="append", index=False)
        clean_inc.to_sql("clean_incidencias_calidad", conn, if_exists="append", index=False)
        clean_gmao.to_sql("clean_ordenes_trabajo_gmao", conn, if_exists="append", index=False)

        # =====================================================================
        # CAPA 3 (GOLD): Vistas analíticas mart_*
        # =====================================================================
        create_gold_views(conn)

        # Verificación estricta de integridad referencial
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_violations:
            raise RuntimeError(f"Se detectaron violaciones de integridad referencial: {fk_violations}")

        conn.commit()

    # Exportar CSVs limpios para consumo rápido o Power BI
    clean_maquinas.to_csv(CLEAN_EXPORTS_DIR / "clean_maestros_maquinas.csv", index=False, encoding="utf-8-sig")
    clean_productos.to_csv(CLEAN_EXPORTS_DIR / "clean_maestros_productos.csv", index=False, encoding="utf-8-sig")
    clean_of.to_csv(CLEAN_EXPORTS_DIR / "clean_ordenes_fabricacion.csv", index=False, encoding="utf-8-sig")
    clean_inc.to_csv(CLEAN_EXPORTS_DIR / "clean_incidencias_calidad.csv", index=False, encoding="utf-8-sig")
    clean_gmao.to_csv(CLEAN_EXPORTS_DIR / "clean_ordenes_trabajo_gmao.csv", index=False, encoding="utf-8-sig")

    audit = {
        "executed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "fk_violations": len(fk_violations),
        "counts": {
            "maquinas_raw": len(raw_maquinas),
            "maquinas_clean": len(clean_maquinas),
            "productos_raw": len(raw_productos),
            "productos_clean": len(clean_productos),
            "of_raw": len(raw_of),
            "of_clean": len(clean_of),
            "inc_raw": len(raw_inc),
            "inc_clean": len(clean_inc),
            "gmao_raw": len(raw_gmao),
            "gmao_clean": len(clean_gmao),
        },
        "anomalies": {
            "duplicados_id_of": dup_of_count,
            "fechas_mixtas_of": fechas_mixtas_of,
            "fechas_mixtas_inc": fechas_mixtas_inc,
            "fechas_mixtas_gmao": fechas_mixtas_gmao_filas,
            "fechas_mixtas_gmao_campos": fechas_mixtas_gmao_campos,
            "fechas_mixtas_total_registros": fechas_mixtas_of + fechas_mixtas_inc + fechas_mixtas_gmao_filas,
            "espacios_of": ws_of_count,
            "espacios_inc": ws_inc_count,
            "espacios_gmao": ws_gmao_count,
            "espacios_total": ws_of_count + ws_inc_count + ws_gmao_count,
            "merma_negativa": merma_neg_count,
            "horas_reparacion_nulas": horas_nulas_count,
        },
        "detalle_merma_negativa": detalle_merma_negativa,
        "detalle_horas_nulas": detalle_horas_nulas,
    }
    write_audit_log(audit)

    print("ETL completado con éxito:")
    print(f"  - Base de datos SQLite: {DB_PATH}")
    print(f"  - Exports CSV limpios:  {CLEAN_EXPORTS_DIR}")
    print(f"  - Log de auditoría:     {AUDIT_LOG_PATH}")
    print("Resumen de anomalías limpiadas:", audit["anomalies"])


if __name__ == "__main__":
    main()
