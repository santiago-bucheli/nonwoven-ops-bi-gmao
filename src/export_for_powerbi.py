"""
Exportador de datasets limpios y vistas analíticas para Power BI Desktop.

Asegura que sql/analytics_views.sql esté aplicado sobre db/nonwoven_ops.db y
exporta las tablas Silver (clean_*) y las vistas Analytics (vw_*) como archivos
CSV UTF-8 con BOM (utf-8-sig) en data/clean_exports/.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "db" / "nonwoven_ops.db"
ANALYTICS_SQL_PATH = PROJECT_ROOT / "sql" / "analytics_views.sql"
CLEAN_EXPORTS_DIR = PROJECT_ROOT / "data" / "clean_exports"

CLEAN_TABLES = [
    "clean_maestros_maquinas",
    "clean_maestros_productos",
    "clean_ordenes_fabricacion",
    "clean_incidencias_calidad",
    "clean_ordenes_trabajo_gmao",
]

ANALYTICS_VIEWS = [
    "vw_oee_diario_maquina",
    "vw_gmao_fiabilidad_activos",
    "vw_calidad_sin_doble_conteo",
]


def export_dataset(conn: sqlite3.Connection, object_name: str, output_dir: Path) -> tuple[Path, int, int]:
    """Exporta una tabla o vista de SQLite a CSV UTF-8-SIG listo para Power BI."""
    df = pd.read_sql_query(f"SELECT * FROM {object_name}", conn)
    out_path = output_dir / f"{object_name}.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return out_path, len(df), len(df.columns)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"No se encontró la base de datos {DB_PATH}. "
            "Ejecuta primero src/etl_to_sqlite.py."
        )

    CLEAN_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        if ANALYTICS_SQL_PATH.exists():
            conn.executescript(ANALYTICS_SQL_PATH.read_text(encoding="utf-8"))
            conn.commit()

        print(f"Exportando datasets para Power BI en: {CLEAN_EXPORTS_DIR}")
        print("-" * 76)
        print(f"{'Objeto SQLite':<32} {'Capa':<10} {'Filas':>8} {'Cols':>6}  {'Tamaño KB':>10}")
        print("-" * 76)

        for table in CLEAN_TABLES:
            path, n_rows, n_cols = export_dataset(conn, table, CLEAN_EXPORTS_DIR)
            size_kb = path.stat().st_size / 1024.0
            print(f"{table:<32} {'clean_*':<10} {n_rows:>8} {n_cols:>6}  {size_kb:>10.1f}")

        for view in ANALYTICS_VIEWS:
            path, n_rows, n_cols = export_dataset(conn, view, CLEAN_EXPORTS_DIR)
            size_kb = path.stat().st_size / 1024.0
            print(f"{view:<32} {'analytics':<10} {n_rows:>8} {n_cols:>6}  {size_kb:>10.1f}")

        print("-" * 76)
        print("Exportación completada con éxito (UTF-8-SIG listo para Power BI Desktop).")


if __name__ == "__main__":
    main()
