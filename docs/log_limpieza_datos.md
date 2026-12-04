# Log de Auditoría y Limpieza de Datos — `nonwoven-ops-bi-gmao`

- **Fecha de ejecución (UTC):** `2026-12-04 11:16:06 UTC`
- **Base de datos destino:** `db/nonwoven_ops.db`
- **Fuentes ingeridas:**
  - `data/raw_excel/export_erp_produccion.xlsx` (4 hojas)
  - `data/raw_excel/export_gmao_mantenimiento.xlsx` (1 hoja)
- **Integridad referencial (`PRAGMA foreign_key_check`):** `0 violaciones`

---

## 1. Resumen de Volúmenes por Capa (Bronze `raw_*` vs Silver `clean_*`)

| Tabla | Registros `raw_*` | Registros `clean_*` | Diferencia | Motivo |
| :--- | ---: | ---: | ---: | :--- |
| `maestros_maquinas` | 5 | 5 | 0 | Catálogo maestro íntegro |
| `maestros_productos` | 8 | 8 | 0 | Catálogo maestro íntegro |
| `ordenes_fabricacion` | 2151 | 2143 | -8 | Eliminación de duplicados exactos de `id_of` |
| `incidencias_calidad` | 546 | 546 | 0 | Normalización en sitio (fechas y claves) |
| `ordenes_trabajo_gmao` | 113 | 113 | 0 | Normalización en sitio e imputación de nulos |

---

## 2. Resumen de Anomalías Detectadas y Corregidas

| # | Tipo de Anomalía | Tabla(s) Afectada(s) | Registros Corregidos / Limpiados | Regla de Saneamiento Aplicada |
| :-: | :--- | :--- | ---: | :--- |
| 1 | **Duplicados exactos de `id_of`** | `ordenes_fabricacion` | **8** | Deduplicación por clave primaria `id_of` conservando la primera ocurrencia (`keep='first'`). |
| 2 | **Formatos de fecha mixtos** | `ordenes_fabricacion` (24), `incidencias_calidad` (12), `ordenes_trabajo_gmao` (10 filas / 20 campos) | **46** | Normalización estricta a estándar ISO-8601 (`YYYY-MM-DD` y `YYYY-MM-DD HH:MM:SS`). |
| 3 | **Espacios en blanco en `cod_maquina`** | `ordenes_fabricacion` (18), `incidencias_calidad` (10), `ordenes_trabajo_gmao` (9) | **37** | Limpieza con `TRIM` (`str.strip().str.upper()`) para garantizar joins e integridad referencial con `clean_maestros_maquinas`. |
| 4 | **Merma negativa (`merma_scrap < 0`)** | `ordenes_fabricacion` | **3** | Anulación de valores negativos inválidos a `0.0` (conservando registro original en `raw_ordenes_fabricacion` para auditoría). |
| 5 | **Horas de reparación nulas (`horas_reparacion IS NULL`)** | `ordenes_trabajo_gmao` | **2** | Imputación determinista mediante diferencia `(fecha_fin - fecha_inicio)` en horas redondeada a 2 decimales. |

---

## 3. Detalle de Correcciones Críticas de Negocio

### 3.1 Registros con `merma_scrap` negativa corregidos

| `id_of` | `cod_maquina` | `fecha` | Valor Original (`raw`) | Valor Corregido (`clean`) | Regla Aplicada |
| :--- | :--- | :--- | ---: | ---: | :--- |
| `OF-2026-00595` | `LIN-CORT-01` | `2026-02-19` | `-151.88` | `0.0` | Clamp a 0.0 por merma negativa inválida |
| `OF-2026-01076` | `LIN-PUNZ-01` | `2026-04-01` | `-121.29` | `0.0` | Clamp a 0.0 por merma negativa inválida |
| `OF-2026-01944` | `LIN-PUNZ-01` | `2026-06-13` | `-113.24` | `0.0` | Clamp a 0.0 por merma negativa inválida |

### 3.2 Registros con `horas_reparacion` nula imputados

| `id_ot` | `cod_maquina` | `fecha_inicio` | `fecha_fin` | Valor Original (`raw`) | Valor Imputado (`clean`) | Regla Aplicada |
| :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| `OT-2026-0070` | `LIN-CORT-01` | `2026-04-19 06:00:00` | `2026-04-19 09:05:24` | `NULL` | `3.09` | Imputación determinista (fecha_fin - fecha_inicio) |
| `OT-2026-0099` | `LIN-CARDA-01` | `2026-06-05 06:00:00` | `2026-06-05 07:42:00` | `NULL` | `1.7` | Imputación determinista (fecha_fin - fecha_inicio) |

---

## 4. Arquitectura de 3 Capas Generada en `db/nonwoven_ops.db`

1. **Capa Bronze (`raw_*`)**: `raw_maestros_maquinas`, `raw_maestros_productos`, `raw_ordenes_fabricacion`, `raw_incidencias_calidad`, `raw_ordenes_trabajo_gmao` — copia fiel sin alterar para auditoría y reprocesamiento.
2. **Capa Silver (`clean_*`)**: `clean_maestros_maquinas`, `clean_maestros_productos`, `clean_ordenes_fabricacion`, `clean_incidencias_calidad`, `clean_ordenes_trabajo_gmao` — esquema tipado con `PRIMARY KEY`, `FOREIGN KEY`, `CHECK` constraints e índices analíticos.
3. **Capa Gold (`mart_*`)**: Vistas `mart_oee_diario_maquina`, `mart_gmao_fiabilidad_maquina`, `mart_calidad_vision_producto` listas para consumo en SQL y Power BI.
