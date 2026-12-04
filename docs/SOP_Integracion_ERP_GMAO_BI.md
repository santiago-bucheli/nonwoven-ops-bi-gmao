# SOP — Procedimiento Operativo Estándar de Integración ERP + GMAO → BI

| Campo | Valor |
| :--- | :--- |
| **Código SOP** | `SOP-OPS-BI-001` |
| **Ámbito** | Planta de Textiles No Tejidos (Producción ERP, Mantenimiento GMAO, Calidad y Power BI) |
| **Frecuencia** | Diaria (tras cierre de turno Noche `06:00`) o semanal según comité operativo |
| **Responsable** | Ingeniería de Datos Industrial / Control de Producción |

---

## 1. Objetivo
Garantizar la ingesta controlada, saneada, auditable y libre de doble conteo de los extractos **ERP** y **GMAO** hacia la base de datos analítica (`db/nonwoven_ops.db`) y el cuadro de mando operativo en **Power BI Desktop**.

---

## 2. Flujo Operativo Paso a Paso

### Paso 1 — Exportación de Ficheros Origen (ERP y GMAO)
1. Exportar el cierre de producción y calidad del ERP en `data/raw_excel/export_erp_produccion.xlsx` verificando la presencia de las 4 hojas obligatorias:
   - `Maestros_Maquinas`
   - `Maestros_Productos`
   - `Ordenes_Fabricacion`
   - `Incidencias_Calidad`
2. Exportar las órdenes de trabajo preventivas y correctivas del GMAO en `data/raw_excel/export_gmao_mantenimiento.xlsx` (hoja `Ordenes_Trabajo_GMAO`).
3. **Regla de inmutabilidad:** No editar manualmente los ficheros en `data/raw_excel/`. Toda corrección debe quedar trazada en el pipeline ETL.

### Paso 2 — Ejecución del Pipeline ETL y Capa Analytics
Ejecutar desde la raíz del repositorio:

```powershell
python src/etl_to_sqlite.py
python src/export_for_powerbi.py
```

Resultados esperados:
- Carga íntegra de la capa Bronze (`raw_*`) en `db/nonwoven_ops.db` para auditoría.
- Carga saneada de la capa Silver (`clean_*`) con claves primarias, claves foráneas y `0` violaciones en `PRAGMA foreign_key_check`.
- Actualización de las vistas Gold (`vw_oee_diario_maquina`, `vw_gmao_fiabilidad_activos`, `vw_calidad_sin_doble_conteo`) definidas en `sql/analytics_views.sql`.
- Generación automática del log de limpieza en `docs/log_limpieza_datos.md`.
- Exportación de los 8 ficheros CSV UTF-8-SIG en `data/clean_exports/`.

### Paso 3 — Validación Funcional Automatizada (Gate QA con `pytest`)
Antes de publicar o refrescar el informe de Power BI, ejecutar obligatoriamente la batería QA:

```powershell
python -m pytest tests/test_data_quality.py -v
```

- **Criterio de aceptación (Go / No-Go):** **100% de los tests en estado `PASSED` (`9/9`)**.
- Si falla cualquier regla (p. ej., `tiempo_operativo_h > tiempo_planificado_h`, duplicados de `id_of`, merma negativa o discrepancia anti doble conteo), **detener el refresco de Power BI**, revisar `docs/log_limpieza_datos.md` y notificar a Administración ERP/GMAO.

### Paso 4 — Refresco y Verificación en Power BI Desktop
1. Abrir el archivo `.pbix` conectado a `data/clean_exports/`.
2. Pulsar **Actualizar (`Refresh`)** verificando que las consultas Power Query mantienen cultura `"en-US"` en `Table.TransformColumnTypes` (evitando interpretación errónea de decimales en equipos con configuración regional `es-ES`).
3. Comprobar en el cuadro de mando:
   - Que `Dim_Calendario` cubre el último día cargado.
   - Que las tarjetas KPI (`[OEE %]`, `[Merma %]`, `[Coste Merma €]`, `[MTBF Horas]`, `[MTTR Horas]`, `[Alertas Vision Artificial]`) no presentan errores ni valores en blanco inesperados.
4. Guardar (`Ctrl+S`) y publicar al espacio de trabajo corporativo.

---

## 3. Gestión de Incidencias y Trazabilidad
- **Discrepancia en cifras de producción/merma:** Comparar `clean_ordenes_fabricacion` frente a `raw_ordenes_fabricacion` y revisar la sección 3 de `docs/log_limpieza_datos.md`.
- **Nuevos códigos de máquina o producto:** Dar de alta previamente en `Maestros_Maquinas` / `Maestros_Productos` antes de volver a lanzar `src/etl_to_sqlite.py` para evitar rechazos por clave foránea.
