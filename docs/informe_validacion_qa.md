# Informe de Validación de Calidad de Datos (QA) — `nonwoven-ops-bi-gmao`

- **Fecha de ejecución:** `2026-12-04`
- **Entorno:** Windows (`Python 3.13.7`, `pytest 8.4.2`)
- **Base de datos evaluada:** `db/nonwoven_ops.db`
- **Suite ejecutada:** `tests/test_data_quality.py`
- **Resultado global:** **9 / 9 pruebas superadas (`100% PASSED`, 0.13 s)**

---

## 1. Resumen de Reglas Verificadas

| # | Test `pytest` | Regla de Integridad / Negocio | Resultado |
| :-: | :--- | :--- | :---: |
| 1 | `test_01_tiempo_operativo_no_supera_planificado` | Ninguna OF tiene `tiempo_operativo_h > tiempo_planificado_h` ni valores negativos. | **PASSED** |
| 2 | `test_02_merma_no_negativa_ni_superior_a_produccion_total` | Ninguna merma (`merma_scrap`) es negativa ni supera `cantidad_buena + merma_scrap`. | **PASSED** |
| 3 | `test_03_gmao_referencia_maquinas_existentes` | 100% de las OTs de GMAO referencian una máquina válida en `clean_maestros_maquinas` sin espacios residuales. | **PASSED** |
| 4 | `test_04_gmao_fechas_coherentes_y_horas_no_nulas` | Ninguna OT tiene `fecha_fin < fecha_inicio` ni `horas_reparacion` nulas o negativas. | **PASSED** |
| 5 | `test_05_cero_doble_conteo_en_vw_calidad` | `COUNT`, `SUM(cantidad_buena)`, `SUM(merma_scrap)` y total de defectos en `vw_calidad_sin_doble_conteo` coinciden exactamente con `clean_ordenes_fabricacion` y `clean_incidencias_calidad`. | **PASSED** |
| 6 | `test_06_sin_duplicados_id_of_en_capa_clean` | 0 duplicados de `id_of` en `clean_ordenes_fabricacion` manteniendo trazabilidad original en `raw_ordenes_fabricacion`. | **PASSED** |
| 7 | `test_07_fibra_reciclada_construccion_minimo_80_pct` | 100% de las referencias de familia `Construcción` cumplen `pct_fibra_reciclada` en `[80%, 85%]`. | **PASSED** |
| 8 | `test_08_integridad_referencial_y_fechas_iso` | 0 violaciones en `PRAGMA foreign_key_check` y 100% de fechas normalizadas a ISO-8601 (`YYYY-MM-DD` / `YYYY-MM-DD HH:MM:SS`). | **PASSED** |
| 9 | `test_09_kpis_oee_en_rango_valido_y_vision_artificial` | Disponibilidad, Rendimiento, Calidad y OEE en rangos válidos y 100% de alertas `Vision_Artificial_Linea` (`248`) reconciliadas. | **PASSED** |

---

## 2. Salida Literal de `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.13.7, pytest-8.4.2, pluggy-1.7.0 -- cachedir: .pytest_cache
rootdir: C:\Proyectos\nonwoven-ops-bi-gmao
plugins: anyio-4.6.2.post1
collecting ... collected 9 items

tests/test_data_quality.py::test_01_tiempo_operativo_no_supera_planificado PASSED [ 11%]
tests/test_data_quality.py::test_02_merma_no_negativa_ni_superior_a_produccion_total PASSED [ 22%]
tests/test_data_quality.py::test_03_gmao_referencia_maquinas_existentes PASSED [ 33%]
tests/test_data_quality.py::test_04_gmao_fechas_coherentes_y_horas_no_nulas PASSED [ 44%]
tests/test_data_quality.py::test_05_cero_doble_conteo_en_vw_calidad PASSED [ 55%]
tests/test_data_quality.py::test_06_sin_duplicados_id_of_en_capa_clean PASSED [ 66%]
tests/test_data_quality.py::test_07_fibra_reciclada_construccion_minimo_80_pct PASSED [ 77%]
tests/test_data_quality.py::test_08_integridad_referencial_y_fechas_iso PASSED [ 88%]
tests/test_data_quality.py::test_09_kpis_oee_en_rango_valido_y_vision_artificial PASSED [100%]

============================== 9 passed in 0.13s ==============================
```
