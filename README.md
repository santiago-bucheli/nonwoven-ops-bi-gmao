# `nonwoven-ops-bi-gmao` — Cuadro de Mando Operativo ERP + GMAO y Pipeline de Calidad de Datos

Proyecto de ingeniería de datos industrial end-to-end para una planta de fabricación de **textiles no tejidos** (paneles aislantes termoacústicos con 80%–85% de fibra reciclada, geotextiles punzonados y fieltros técnicos). Integra cierres diarios de producción y calidad del **ERP** con órdenes de trabajo preventivas y correctivas del **GMAO** bajo una arquitectura de 3 capas (**Bronze / Silver / Gold**), validación funcional automatizada (`pytest`) y modelo semántico en estrella para **Power BI Desktop**.

---

## 1. Problema de Negocio
En plantas industriales de textiles no tejidos que operan en 3 turnos continuos (`M`, `T`, `N`), los datos operativos suelen fragmentarse entre:
- **ERP de Producción y Calidad:** cierres por turno y Orden de Fabricación (`id_of`), mermas (`scrap`), entregas a tiempo (`OTD`) e incidencias detectadas en laboratorio o por cámaras de **Visión Artificial en línea**.
- **GMAO de Mantenimiento:** órdenes de trabajo preventivas y correctivas (`id_ot`), causas raíz, horas de reparación y costes de repuestos.

Sin una capa de gobierno y modelado analítico:
1. Las anomalías en los ficheros fuente (duplicados de `id_of`, fechas mixtas, espacios en códigos de máquina, mermas negativas o duraciones nulas) distorsionan el **OEE**, el **MTBF** y el **MTTR**.
2. Cruzar directamente Órdenes de Fabricación con Incidencias de Calidad (`1:N`) provoca **doble conteo** en metros cuadrados producidos y coste de merma.
3. No es posible correlacionar de forma fiable el impacto de las averías correctivas de líneas críticas (`LIN-CARDA-01`, `LIN-PUNZ-01`) sobre la Disponibilidad, la Merma y el OTD.

---

## 2. Arquitectura de Datos (3 Capas + BI)

```mermaid
flowchart LR
    subgraph SRC["Fuentes Excel (6 meses · 3 turnos)"]
        E1["export_erp_produccion.xlsx\n(4 hojas: Maestros, OF, Calidad)"]
        E2["export_gmao_mantenimiento.xlsx\n(1 hoja: OTs Preventivas/Correctivas)"]
    end

    subgraph ETL["Pipeline Python + SQLite (db/nonwoven_ops.db)"]
        B["Capa Bronze (raw_*)\nIngesta intacta para auditoría"]
        S["Capa Silver (clean_*)\nDeduplicación, ISO-8601, TRIM,\nImputación y FK Constraints"]
        G["Capa Gold (sql/analytics_views.sql)\nvw_oee_diario_maquina\nvw_gmao_fiabilidad_activos\nvw_calidad_sin_doble_conteo"]
    end

    subgraph QA["Gobierno y QA"]
        LOG["docs/log_limpieza_datos.md\nAuditoría automática"]
        PYT["tests/test_data_quality.py\n9/9 Reglas pytest PASSED"]
    end

    subgraph BI["Consumo Analítico"]
        CSV["data/clean_exports/*.csv\nUTF-8-SIG (en-US)"]
        PBI["Power BI Desktop\nEsquema en Estrella + Dim_Calendario\n+ 11 Medidas DAX (_Medidas_KPI)"]
    end

    E1 --> B
    E2 --> B
    B --> S
    S --> G
    S --> LOG
    G --> PYT
    G --> CSV
    CSV --> PBI
```

---

## 3. Stack Técnico
- **Generación y ETL:** Python 3.13, `pandas`, `numpy`, `openpyxl`
- **Almacenamiento y Capa Analítica:** SQLite 3 (`PRAGMA foreign_keys = ON`, DDL tipado, vistas SQL con CTEs)
- **Calidad de Datos (QA):** `pytest` (9 reglas automatizadas de integridad y negocio)
- **Business Intelligence:** Power BI Desktop, Power Query (M con cultura `"en-US"`), Esquema en Estrella y DAX autodocumentado

---

## 4. Estructura del Repositorio

```text
nonwoven-ops-bi-gmao/
├── data/
│   ├── raw_excel/                  # Libros Excel brutos (ERP y GMAO con 5 anomalías controladas)
│   └── clean_exports/              # 8 CSVs saneados (clean_* y vw_*) listos para Power BI
├── db/
│   └── nonwoven_ops.db             # Base de datos SQLite de 3 capas (Bronze, Silver, Gold)
├── sql/
│   └── analytics_views.sql         # Vistas reutilizables de OEE, GMAO y Calidad sin doble conteo
├── src/
│   ├── generate_synthetic_data.py  # Generador sintético coherente ERP + GMAO (6 meses, 3 turnos)
│   ├── etl_to_sqlite.py            # ETL 3 capas + generador de docs/log_limpieza_datos.md
│   └── export_for_powerbi.py       # Exportación masiva CSV UTF-8-SIG para Power BI Desktop
├── tests/
│   └── test_data_quality.py        # Suite pytest con 9 reglas de integridad y negocio
├── docs/
│   ├── log_limpieza_datos.md       # Auditoría detallada de anomalías limpiadas
│   ├── informe_validacion_qa.md    # Reporte de ejecución pytest (9/9 PASSED)
│   ├── SOP_Integracion_ERP_GMAO_BI.md # Procedimiento Operativo Estándar
│   └── Matriz_Pruebas_UAT.md       # Matriz de pruebas funcionales UAT end-to-end
└── powerbi/                        # Archivo .pbix y recursos del cuadro de mando
```

---

## 5. Reproducción Rápida

Requisitos: Python 3.11+ con `pandas`, `numpy`, `openpyxl` y `pytest`.

```powershell
# 1. Generar los libros Excel sintéticos (ERP + GMAO) con las 5 anomalías de prueba
python src/generate_synthetic_data.py

# 2. Ejecutar el ETL de 3 capas hacia SQLite y generar el log de auditoría
python src/etl_to_sqlite.py

# 3. Aplicar las vistas analytics SQL y exportar los 8 CSV limpios para Power BI
python src/export_for_powerbi.py

# 4. Ejecutar la batería automatizada de calidad de datos (QA Gate)
python -m pytest tests/test_data_quality.py -v
```

---

## 6. Resumen de Calidad de Datos (QA) y KPIs Validados

### Anomalías detectadas y saneadas automáticamente (`docs/log_limpieza_datos.md`)
| Anomalía inyectada | Registros corregidos | Regla aplicada |
| :--- | ---: | :--- |
| Duplicados exactos de `id_of` | **8** | Deduplicación en `clean_ordenes_fabricacion` (`2,151` → `2,143`) |
| Formatos de fecha mixtos | **46** | Normalización estricta a ISO-8601 (`YYYY-MM-DD` / `YYYY-MM-DD HH:MM:SS`) |
| Espacios en blanco en `cod_maquina` | **37** | `TRIM` + mayúsculas para garantizar integridad referencial |
| Merma negativa (`merma_scrap < 0`) | **3** | Saneamiento a `0.0` conservando valor original en `raw_*` |
| `horas_reparacion` nulas en GMAO | **2** | Imputación determinista desde `(fecha_fin - fecha_inicio)` |

### Validación QA (`docs/informe_validacion_qa.md`) y Modelo DAX
- **`pytest`:** **9 / 9 pruebas `PASSED`** (`0.13 s`), `0` violaciones en `PRAGMA foreign_key_check`.
- **Control anti doble conteo:** `clean_ordenes_fabricacion` y `vw_calidad_sin_doble_conteo` coinciden al céntimo (`2,143` OFs, `5,379,118.70 m²` buenos, `204,002.74 m²` merma, `546` incidencias, `248` alertas de `Vision_Artificial_Linea`).
- **KPIs globales de planta (6 meses):**
  - **OEE:** `80.01%` (`Disponibilidad 93.36%` · `Rendimiento 88.96%` · `Calidad 96.35%`)
  - **Merma:** `3.65%` (`1,354,845.20 €` a coste estándar) · **OTD:** `94.40%`
  - **Fiabilidad GMAO:** `MTBF 225.43 h` · `MTTR 2.91 h` · `Ratio Preventivo 37.2%`
  - **Cuellos de botella identificados:** `LIN-CARDA-01` (`OEE 78.51%`, `MTBF 110.19 h`) y `LIN-PUNZ-01` (`OEE 79.31%`, `MTTR 3.69 h`).

---

## 7. Vistas del Cuadro de Mando (Power BI)

> Añade las capturas exportadas desde Power BI Desktop en `docs/img/` para visualizar las 3 páginas del informe:

### Página 1 — Dirección Operativa & OEE
![Página 1: Dirección Operativa y OEE](docs/img/01_direccion_oee.png)

### Página 2 — Fiabilidad de Activos & Mantenimiento GMAO
![Página 2: Fiabilidad GMAO, MTBF y MTTR](docs/img/02_gmao_fiabilidad.png)

### Página 3 — Calidad, Mermas & Visión Artificial en Línea
![Página 3: Calidad, Coste de Merma y Visión Artificial](docs/img/03_calidad_mermas_vision.png)
