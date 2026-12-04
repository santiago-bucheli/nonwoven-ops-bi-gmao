-- ============================================================================
-- Capa Analytics (Gold) — nonwoven-ops-bi-gmao
-- Vistas SQL reutilizables sobre la capa Silver (clean_*) de db/nonwoven_ops.db
-- ============================================================================

DROP VIEW IF EXISTS vw_oee_diario_maquina;
DROP VIEW IF EXISTS vw_gmao_fiabilidad_activos;
DROP VIEW IF EXISTS vw_calidad_sin_doble_conteo;

-- ============================================================================
-- 1. vw_oee_diario_maquina
-- Calcula Disponibilidad, Rendimiento, Calidad, OEE, Tasa de Merma (% Scrap)
-- y Coste de Merma (EUR) por fecha, turno, máquina y producto.
-- ============================================================================
CREATE VIEW vw_oee_diario_maquina AS
WITH base AS (
    SELECT
        f.fecha,
        f.turno,
        f.cod_maquina,
        m.nombre_maquina,
        m.seccion,
        m.criticidad,
        f.cod_producto,
        p.nombre_producto,
        p.familia,
        p.pct_fibra_reciclada,
        COUNT(*) AS num_ofs,
        SUM(f.tiempo_planificado_h) AS tiempo_planificado_h,
        SUM(f.tiempo_operativo_h) AS tiempo_operativo_h,
        SUM(f.cantidad_buena) AS cantidad_buena,
        SUM(f.merma_scrap) AS merma_scrap,
        SUM(f.cantidad_buena + f.merma_scrap) AS cantidad_total,
        SUM(f.tiempo_operativo_h * m.velocidad_nominal_hora) AS produccion_teorica_operativa,
        SUM(f.tiempo_planificado_h * m.velocidad_nominal_hora) AS produccion_teorica_planificada,
        SUM(f.merma_scrap * p.coste_estandar_eur) AS coste_merma_eur,
        AVG(f.entrega_a_tiempo) AS otif_ratio
    FROM clean_ordenes_fabricacion f
    INNER JOIN clean_maestros_maquinas m
        ON f.cod_maquina = m.cod_maquina
    INNER JOIN clean_maestros_productos p
        ON f.cod_producto = p.cod_producto
    GROUP BY
        f.fecha,
        f.turno,
        f.cod_maquina,
        m.nombre_maquina,
        m.seccion,
        m.criticidad,
        f.cod_producto,
        p.nombre_producto,
        p.familia,
        p.pct_fibra_reciclada
)
SELECT
    fecha,
    turno,
    cod_maquina,
    nombre_maquina,
    seccion,
    criticidad,
    cod_producto,
    nombre_producto,
    familia,
    pct_fibra_reciclada,
    num_ofs,
    ROUND(tiempo_planificado_h, 2) AS tiempo_planificado_h,
    ROUND(tiempo_operativo_h, 2) AS tiempo_operativo_h,
    ROUND(cantidad_buena, 2) AS cantidad_buena,
    ROUND(merma_scrap, 2) AS merma_scrap,
    ROUND(cantidad_total, 2) AS cantidad_total,
    ROUND(
        COALESCE(tiempo_operativo_h / NULLIF(tiempo_planificado_h, 0), 0.0),
        4
    ) AS disponibilidad,
    ROUND(
        COALESCE(cantidad_total / NULLIF(produccion_teorica_operativa, 0), 0.0),
        4
    ) AS rendimiento,
    ROUND(
        COALESCE(cantidad_buena / NULLIF(cantidad_total, 0), 0.0),
        4
    ) AS calidad,
    ROUND(
        COALESCE(cantidad_buena / NULLIF(produccion_teorica_planificada, 0), 0.0),
        4
    ) AS oee,
    ROUND(
        COALESCE(100.0 * merma_scrap / NULLIF(cantidad_total, 0), 0.0),
        2
    ) AS tasa_merma_pct,
    ROUND(coste_merma_eur, 2) AS coste_merma_eur,
    ROUND(100.0 * otif_ratio, 2) AS entrega_a_tiempo_pct
FROM base;

-- ============================================================================
-- 2. vw_gmao_fiabilidad_activos
-- Calcula MTBF (horas operativas / nº averías correctivas), MTTR (horas
-- reparación / nº averías correctivas), ratio Preventivo vs. Correctivo,
-- horas de parada no planificada y coste de repuestos por máquina y causa raíz.
-- ============================================================================
CREATE VIEW vw_gmao_fiabilidad_activos AS
WITH horas_operativas_maquina AS (
    SELECT
        cod_maquina,
        ROUND(SUM(tiempo_operativo_h), 2) AS horas_operativas_totales
    FROM clean_ordenes_fabricacion
    GROUP BY cod_maquina
),
resumen_maquina AS (
    SELECT
        cod_maquina,
        COUNT(*) AS total_ots_maquina,
        SUM(CASE WHEN tipo_mantenimiento = 'Preventivo' THEN 1 ELSE 0 END) AS ots_preventivas_maquina,
        SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN 1 ELSE 0 END) AS ots_correctivas_maquina,
        SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN horas_reparacion ELSE 0.0 END) AS horas_correctivas_maquina
    FROM clean_ordenes_trabajo_gmao
    GROUP BY cod_maquina
),
por_maquina_causa AS (
    SELECT
        g.cod_maquina,
        g.causa_raiz,
        COUNT(*) AS total_ots,
        SUM(CASE WHEN g.tipo_mantenimiento = 'Preventivo' THEN 1 ELSE 0 END) AS num_ots_preventivas,
        SUM(CASE WHEN g.tipo_mantenimiento = 'Correctivo' THEN 1 ELSE 0 END) AS num_averias_correctivas,
        ROUND(
            SUM(CASE WHEN g.tipo_mantenimiento = 'Correctivo' THEN g.horas_reparacion ELSE 0.0 END),
            2
        ) AS horas_parada_no_planificada,
        ROUND(
            SUM(CASE WHEN g.tipo_mantenimiento = 'Preventivo' THEN g.horas_reparacion ELSE 0.0 END),
            2
        ) AS horas_parada_preventiva,
        ROUND(SUM(g.horas_reparacion), 2) AS horas_reparacion_total,
        ROUND(SUM(g.coste_repuestos_eur), 2) AS coste_repuestos_eur
    FROM clean_ordenes_trabajo_gmao g
    GROUP BY g.cod_maquina, g.causa_raiz
)
SELECT
    c.cod_maquina,
    m.nombre_maquina,
    m.seccion,
    m.criticidad,
    c.causa_raiz,
    CASE
        WHEN c.num_averias_correctivas > 0 AND c.num_ots_preventivas = 0 THEN 'Correctivo'
        WHEN c.num_ots_preventivas > 0 AND c.num_averias_correctivas = 0 THEN 'Preventivo'
        ELSE 'Mixto'
    END AS tipo_mantenimiento_predominante,
    c.total_ots,
    c.num_ots_preventivas,
    c.num_averias_correctivas,
    COALESCE(op.horas_operativas_totales, 0.0) AS horas_operativas_maquina,
    c.horas_parada_no_planificada,
    c.horas_parada_preventiva,
    c.horas_reparacion_total,
    ROUND(
        COALESCE(op.horas_operativas_totales, 0.0) / NULLIF(c.num_averias_correctivas, 0),
        2
    ) AS mtbf_causa_h,
    ROUND(
        c.horas_parada_no_planificada / NULLIF(c.num_averias_correctivas, 0),
        2
    ) AS mttr_causa_h,
    ROUND(
        COALESCE(op.horas_operativas_totales, 0.0) / NULLIF(rm.ots_correctivas_maquina, 0),
        2
    ) AS mtbf_maquina_h,
    ROUND(
        rm.horas_correctivas_maquina / NULLIF(rm.ots_correctivas_maquina, 0),
        2
    ) AS mttr_maquina_h,
    ROUND(
        1.0 * rm.ots_preventivas_maquina / NULLIF(rm.ots_correctivas_maquina, 0),
        2
    ) AS ratio_preventivo_vs_correctivo,
    ROUND(
        100.0 * rm.ots_preventivas_maquina / NULLIF(rm.total_ots_maquina, 0),
        2
    ) AS pct_preventivo_maquina,
    c.coste_repuestos_eur,
    ROUND(c.horas_parada_no_planificada * m.coste_horario_eur, 2) AS coste_parada_no_planificada_eur
FROM por_maquina_causa c
INNER JOIN clean_maestros_maquinas m
    ON c.cod_maquina = m.cod_maquina
LEFT JOIN horas_operativas_maquina op
    ON c.cod_maquina = op.cod_maquina
LEFT JOIN resumen_maquina rm
    ON c.cod_maquina = rm.cod_maquina;

-- ============================================================================
-- 3. vw_calidad_sin_doble_conteo
-- Agrega primero clean_incidencias_calidad por id_of en una CTE antes del JOIN
-- con clean_ordenes_fabricacion para garantizar 0% de doble conteo en
-- cantidad_buena y merma_scrap.
-- ============================================================================
CREATE VIEW vw_calidad_sin_doble_conteo AS
WITH incidencias_agregadas_of AS (
    SELECT
        id_of,
        COUNT(*) AS conteo_defectos,
        MAX(CASE WHEN origen_deteccion = 'Vision_Artificial_Linea' THEN 1 ELSE 0 END) AS flag_alerta_vision_artificial,
        SUM(CASE WHEN origen_deteccion = 'Vision_Artificial_Linea' THEN 1 ELSE 0 END) AS conteo_alertas_vision_artificial,
        MAX(CASE WHEN severidad = 'Crítica' THEN 1 ELSE 0 END) AS flag_defecto_critico,
        ROUND(SUM(unidades_afectadas), 2) AS unidades_afectadas_calidad
    FROM clean_incidencias_calidad
    GROUP BY id_of
)
SELECT
    f.id_of,
    f.fecha,
    f.turno,
    f.cod_maquina,
    m.nombre_maquina,
    f.cod_producto,
    p.nombre_producto,
    p.familia,
    p.pct_fibra_reciclada,
    f.tiempo_planificado_h,
    f.tiempo_operativo_h,
    f.cantidad_buena,
    f.merma_scrap,
    ROUND(f.merma_scrap * p.coste_estandar_eur, 2) AS coste_merma_eur,
    f.causa_merma,
    f.entrega_a_tiempo,
    COALESCE(i.conteo_defectos, 0) AS conteo_defectos,
    CASE WHEN COALESCE(i.conteo_defectos, 0) > 0 THEN 1 ELSE 0 END AS flag_con_incidencia,
    COALESCE(i.flag_alerta_vision_artificial, 0) AS flag_alerta_vision_artificial,
    COALESCE(i.conteo_alertas_vision_artificial, 0) AS conteo_alertas_vision_artificial,
    COALESCE(i.flag_defecto_critico, 0) AS flag_defecto_critico,
    COALESCE(i.unidades_afectadas_calidad, 0.0) AS unidades_afectadas_calidad
FROM clean_ordenes_fabricacion f
INNER JOIN clean_maestros_maquinas m
    ON f.cod_maquina = m.cod_maquina
INNER JOIN clean_maestros_productos p
    ON f.cod_producto = p.cod_producto
LEFT JOIN incidencias_agregadas_of i
    ON f.id_of = i.id_of;
