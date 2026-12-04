"""
Generador de datos sintéticos ERP + GMAO para planta industrial de textiles no tejidos
(paneles aislantes termoacústicos reciclados, geotextiles y fieltros técnicos).

Genera 6 meses de datos diarios (3 turnos: M, T, N) en dos libros Excel dentro de
data/raw_excel/:
  - export_erp_produccion.xlsx (4 hojas)
  - export_gmao_mantenimiento.xlsx (1 hoja)

Incluye 5 anomalías intencionadas y realistas para validar el pipeline ETL de calidad
de datos:
  1. Duplicados exactos de id_of en Ordenes_Fabricacion
  2. Formatos de fecha mixtos (YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, YYYY/MM/DD)
  3. Espacios en blanco (leading/trailing) en cod_maquina
  4. Exactamente 3 registros con merma_scrap negativa
  5. Exactamente 2 registros con horas_reparacion nulas en Ordenes_Trabajo_GMAO
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import random

import numpy as np
import pandas as pd


SEED = 42
START_DATE = datetime(2026, 1, 1)
END_DATE = datetime(2026, 6, 30)

SHIFTS = [
    ("M", 6, 14),   # Mañana: 06:00 - 14:00
    ("T", 14, 22),  # Tarde:  14:00 - 22:00
    ("N", 22, 30),  # Noche:  22:00 - 06:00 (+1 día)
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_EXCEL_DIR = PROJECT_ROOT / "data" / "raw_excel"


def build_maestros_maquinas() -> pd.DataFrame:
    """Tabla maestra de líneas y máquinas críticas de la planta."""
    rows = [
        {
            "cod_maquina": "LIN-CARDA-01",
            "nombre_maquina": "Carda Principal",
            "seccion": "Formación de Napa",
            "velocidad_nominal_hora": 420.0,   # m2/h
            "coste_horario_eur": 185.0,
            "criticidad": "Crítica",
        },
        {
            "cod_maquina": "LIN-PUNZ-01",
            "nombre_maquina": "Punzonadora Geotextil",
            "seccion": "Consolidación Mecánica",
            "velocidad_nominal_hora": 360.0,   # m2/h
            "coste_horario_eur": 160.0,
            "criticidad": "Crítica",
        },
        {
            "cod_maquina": "LIN-TERM-01",
            "nombre_maquina": "Horno Termofijado",
            "seccion": "Consolidación Térmica",
            "velocidad_nominal_hora": 390.0,   # m2/h
            "coste_horario_eur": 210.0,
            "criticidad": "Alta",
        },
        {
            "cod_maquina": "LIN-CORT-01",
            "nombre_maquina": "Cortadora Paneles",
            "seccion": "Conversión y Corte",
            "velocidad_nominal_hora": 480.0,   # m2/h
            "coste_horario_eur": 115.0,
            "criticidad": "Media",
        },
        {
            "cod_maquina": "LIN-LAM-01",
            "nombre_maquina": "Laminadora Aluminio/Velo",
            "seccion": "Acabado Técnico",
            "velocidad_nominal_hora": 310.0,   # m2/h
            "coste_horario_eur": 145.0,
            "criticidad": "Alta",
        },
    ]
    return pd.DataFrame(rows)


def build_maestros_productos() -> pd.DataFrame:
    """Tabla maestra de referencias de textiles no tejidos."""
    rows = [
        {
            "cod_producto": "PANEL-PYL-20",
            "nombre_producto": "Panel Termoacústico Trasdosado 20mm",
            "familia": "Construcción",
            "gramaje_gsm": 1100,
            "pct_fibra_reciclada": 82.0,
            "coste_estandar_eur": 4.85,
        },
        {
            "cod_producto": "PANEL-PYL-AL",
            "nombre_producto": "Panel Termoacústico Barrera Vapor Aluminio",
            "familia": "Construcción",
            "gramaje_gsm": 1250,
            "pct_fibra_reciclada": 80.5,
            "coste_estandar_eur": 6.40,
        },
        {
            "cod_producto": "PANEL-SUPER",
            "nombre_producto": "Panel Aislante Alta Densidad Super",
            "familia": "Construcción",
            "gramaje_gsm": 1600,
            "pct_fibra_reciclada": 84.0,
            "coste_estandar_eur": 7.25,
        },
        {
            "cod_producto": "PANEL-FR2",
            "nombre_producto": "Panel Ignífugo Euroclase B-s1,d0",
            "familia": "Construcción",
            "gramaje_gsm": 1450,
            "pct_fibra_reciclada": 81.0,
            "coste_estandar_eur": 8.10,
        },
        {
            "cod_producto": "PANEL-PASSIV",
            "nombre_producto": "Panel Aislante Estándar Passivhaus",
            "familia": "Construcción",
            "gramaje_gsm": 1800,
            "pct_fibra_reciclada": 85.0,
            "coste_estandar_eur": 9.30,
        },
        {
            "cod_producto": "PLACA-PET-ACUSTIC",
            "nombre_producto": "Placa Fonoabsorbente PET Reciclado",
            "familia": "Construcción",
            "gramaje_gsm": 1350,
            "pct_fibra_reciclada": 83.5,
            "coste_estandar_eur": 7.60,
        },
        {
            "cod_producto": "GEOTEX-PES-PUNZ",
            "nombre_producto": "Geotextil Poliéster Punzonado Drenaje",
            "familia": "Geotextil",
            "gramaje_gsm": 300,
            "pct_fibra_reciclada": 70.0,
            "coste_estandar_eur": 2.35,
        },
        {
            "cod_producto": "FIELTRO-CALZ-VULC",
            "nombre_producto": "Fieltro Técnico Calzado Vulcanizable",
            "familia": "Calzado",
            "gramaje_gsm": 650,
            "pct_fibra_reciclada": 65.0,
            "coste_estandar_eur": 3.90,
        },
    ]
    return pd.DataFrame(rows)


def generate_gmao_work_orders(rng: np.random.Generator, py_rng: random.Random) -> pd.DataFrame:
    """
    Genera órdenes de trabajo preventivas y correctivas en GMAO durante los 6 meses.
    LIN-CARDA-01 y LIN-PUNZ-01 concentran mayor incidencia correctiva realista.
    """
    causes_preventive = {
        "LIN-CARDA-01": [
            "Engrase rodamientos cilindros carda y revisión guarniciones",
            "Calibración tensado de tela y limpieza aspiración fibra",
        ],
        "LIN-PUNZ-01": [
            "Cambio programado de tablas de agujas y verificación excéntricas",
            "Inspección lubricación cabezal punzonado y sensores de carrera",
        ],
        "LIN-TERM-01": [
            "Limpieza quemadores, filtros de recirculación y cintas PTFE",
            "Calibración sondas PT100 y lazos PID de temperatura",
        ],
        "LIN-CORT-01": [
            "Afilado/sustitución cuchillas rotativas y ajuste servomotores",
        ],
        "LIN-LAM-01": [
            "Limpieza rodillos calandra y calibración tensión bobina aluminio",
        ],
    }

    causes_corrective = {
        "LIN-CARDA-01": [
            "Atasco severo de fibra en tambor principal",
            "Fallo rodamiento cilindro doffer por sobretemperatura",
            "Rotura correa transmisión variador alimentación",
            "Desajuste sensor fotocélula entrada napa",
        ],
        "LIN-PUNZ-01": [
            "Rotura múltiple de agujas por cuerpo extraño metálico",
            "Fallo variador de frecuencia motor principal punzonado",
            "Holgura en biela cabezal superior y vibración excesiva",
            "Fallo sensor inductivo de posición de mesa",
        ],
        "LIN-TERM-01": [
            "Disparo térmico ventilador recirculación zona 2",
            "Desalineación cinta transportadora teflonada",
            "Fallo válvula modulante gas quemador zona 1",
        ],
        "LIN-CORT-01": [
            "Fallo encoder longitudinal corte transversal",
            "Bloqueo neumático pisador de salida",
        ],
        "LIN-LAM-01": [
            "Fallo resistencia calentamiento rodillo laminador",
            "Rotura eje expansible portabobinas velo",
        ],
    }

    # Probabilidad diaria de avería correctiva por máquina
    daily_failure_prob = {
        "LIN-CARDA-01": 0.14,
        "LIN-PUNZ-01": 0.12,
        "LIN-TERM-01": 0.055,
        "LIN-CORT-01": 0.045,
        "LIN-LAM-01": 0.05,
    }

    spare_cost_ranges = {
        "LIN-CARDA-01": (180, 1450),
        "LIN-PUNZ-01": (220, 1650),
        "LIN-TERM-01": (150, 1200),
        "LIN-CORT-01": (90, 620),
        "LIN-LAM-01": (120, 880),
    }

    work_orders = []
    ot_counter = 1
    current = START_DATE

    while current <= END_DATE:
        day_of_month = current.day
        weekday = current.weekday()  # 0=Mon .. 6=Sun

        # 1) Mantenimiento preventivo quincenal/mensual en ventana controlada
        for idx, cod_maq in enumerate(
            ["LIN-CARDA-01", "LIN-PUNZ-01", "LIN-TERM-01", "LIN-CORT-01", "LIN-LAM-01"]
        ):
            # Preventivo cada ~15 días para críticas, mensual para resto
            is_pm_day = (
                (cod_maq in ("LIN-CARDA-01", "LIN-PUNZ-01") and day_of_month in (5 + idx, 20 + idx))
                or (cod_maq not in ("LIN-CARDA-01", "LIN-PUNZ-01") and day_of_month == 10 + idx * 3)
            )
            if is_pm_day:
                start_hour = py_rng.choice([6, 14])
                dur_h = round(float(rng.uniform(1.5, 3.5)), 2)
                dt_start = current + timedelta(hours=start_hour)
                dt_end = dt_start + timedelta(hours=dur_h)
                cost = round(float(rng.uniform(85.0, 420.0)), 2)
                work_orders.append(
                    {
                        "id_ot": f"OT-2026-{ot_counter:04d}",
                        "cod_maquina": cod_maq,
                        "tipo_mantenimiento": "Preventivo",
                        "fecha_inicio_dt": dt_start,
                        "fecha_fin_dt": dt_end,
                        "horas_reparacion": dur_h,
                        "causa_raiz": py_rng.choice(causes_preventive[cod_maq]),
                        "coste_repuestos_eur": cost,
                    }
                )
                ot_counter += 1

        # 2) Mantenimiento correctivo estocástico (días laborables y sábados)
        if weekday < 6:
            for cod_maq, prob in daily_failure_prob.items():
                if rng.random() < prob:
                    start_hour = int(rng.integers(6, 29))  # 06:00 a 05:00(+1)
                    start_min = int(py_rng.choice([0, 15, 30, 45]))
                    if cod_maq in ("LIN-CARDA-01", "LIN-PUNZ-01"):
                        dur_h = round(float(rng.uniform(1.25, 5.5)), 2)
                    else:
                        dur_h = round(float(rng.uniform(0.75, 3.75)), 2)
                    dt_start = current + timedelta(hours=start_hour, minutes=start_min)
                    dt_end = dt_start + timedelta(hours=dur_h)
                    c_min, c_max = spare_cost_ranges[cod_maq]
                    cost = round(float(rng.uniform(c_min, c_max)), 2)
                    work_orders.append(
                        {
                            "id_ot": f"OT-2026-{ot_counter:04d}",
                            "cod_maquina": cod_maq,
                            "tipo_mantenimiento": "Correctivo",
                            "fecha_inicio_dt": dt_start,
                            "fecha_fin_dt": dt_end,
                            "horas_reparacion": dur_h,
                            "causa_raiz": py_rng.choice(causes_corrective[cod_maq]),
                            "coste_repuestos_eur": cost,
                        }
                    )
                    ot_counter += 1

        current += timedelta(days=1)

    return pd.DataFrame(work_orders)


def compute_shift_downtime_map(df_gmao: pd.DataFrame) -> dict[tuple[str, str, str], float]:
    """
    Calcula las horas exactas de parada por (fecha_iso, turno, cod_maquina) a partir de
    las órdenes de trabajo GMAO para asegurar coherencia total entre ERP y GMAO.
    """
    downtime: dict[tuple[str, str, str], float] = {}

    for row in df_gmao.itertuples(index=False):
        dt_start: datetime = row.fecha_inicio_dt
        dt_end: datetime = row.fecha_fin_dt
        cod_maq: str = row.cod_maquina

        base_day = datetime(dt_start.year, dt_start.month, dt_start.day) - timedelta(days=1)
        end_day = datetime(dt_end.year, dt_end.month, dt_end.day) + timedelta(days=1)
        day_cursor = base_day

        while day_cursor <= end_day:
            fecha_iso = day_cursor.strftime("%Y-%m-%d")
            for turno, h_ini, h_fin in SHIFTS:
                s_start = day_cursor + timedelta(hours=h_ini)
                s_end = day_cursor + timedelta(hours=h_fin)
                overlap_start = max(dt_start, s_start)
                overlap_end = min(dt_end, s_end)
                if overlap_end > overlap_start:
                    hrs = (overlap_end - overlap_start).total_seconds() / 3600.0
                    key = (fecha_iso, turno, cod_maq)
                    downtime[key] = downtime.get(key, 0.0) + hrs
            day_cursor += timedelta(days=1)

    return {k: round(min(v, 8.0), 2) for k, v in downtime.items()}


def generate_erp_production_and_quality(
    df_maquinas: pd.DataFrame,
    df_productos: pd.DataFrame,
    downtime_map: dict[tuple[str, str, str], float],
    rng: np.random.Generator,
    py_rng: random.Random,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Genera Ordenes_Fabricacion e Incidencias_Calidad coherentes con GMAO."""
    machine_products = {
        "LIN-CARDA-01": [
            "PANEL-PYL-20", "PANEL-PYL-AL", "PANEL-SUPER", "PANEL-FR2",
            "PANEL-PASSIV", "PLACA-PET-ACUSTIC", "GEOTEX-PES-PUNZ", "FIELTRO-CALZ-VULC",
        ],
        "LIN-PUNZ-01": ["GEOTEX-PES-PUNZ", "FIELTRO-CALZ-VULC", "PLACA-PET-ACUSTIC"],
        "LIN-TERM-01": ["PANEL-PYL-20", "PANEL-SUPER", "PANEL-FR2", "PANEL-PASSIV", "PLACA-PET-ACUSTIC"],
        "LIN-CORT-01": [
            "PANEL-PYL-20", "PANEL-PYL-AL", "PANEL-SUPER", "PANEL-FR2",
            "PANEL-PASSIV", "PLACA-PET-ACUSTIC",
        ],
        "LIN-LAM-01": ["PANEL-PYL-AL", "PANEL-FR2", "PANEL-PASSIV"],
    }

    scrap_causes_by_machine = {
        "LIN-CARDA-01": ["Desviación Gramaje", "Rotura Napa", "Arranque / Cambio Formato"],
        "LIN-PUNZ-01": ["Aguja Rota Punzonado", "Desviación Gramaje", "Rotura Napa"],
        "LIN-TERM-01": ["Sobrecalentamiento / Marca Térmica", "Desviación Espesor", "Arranque / Cambio Formato"],
        "LIN-CORT-01": ["Borde Irregular Corte", "Descuadre Dimensional", "Arranque / Cambio Formato"],
        "LIN-LAM-01": ["Fallo Adhesión Lámina", "Arruga Velo/Aluminio", "Arranque / Cambio Formato"],
    }

    defect_types = [
        "Gramaje Fuera de Tolerancia",
        "Agujero / Defecto Superficial",
        "Delaminación Aluminio/Velo",
        "Contaminación Fibra",
        "Descuadre Dimensional",
        "Resistencia Tracción Baja",
    ]
    origins = [
        "Vision_Artificial_Linea",
        "Control_Laboratorio",
        "Inspeccion_Operario",
        "Reclamacion_Cliente",
    ]
    origin_weights = [0.46, 0.24, 0.24, 0.06]
    severities = ["Menor", "Mayor", "Crítica"]
    actions = [
        "Reproceso interno",
        "Bloqueo lote y cuarentena",
        "Ajuste parámetros línea",
        "Reclasificación a segunda calidad",
        "Envío a reciclado interno de fibra",
    ]

    vel_map = df_maquinas.set_index("cod_maquina")["velocidad_nominal_hora"].to_dict()

    of_rows = []
    inc_rows = []
    of_counter = 1
    inc_counter = 1

    current = START_DATE
    while current <= END_DATE:
        fecha_iso = current.strftime("%Y-%m-%d")
        weekday = current.weekday()

        # Lunes a Viernes operan todas las líneas en 3 turnos;
        # Sábados operan las críticas (Carda, Punzonadora, Horno) en M y T;
        # Domingos solo producción puntual en Carda/Horno si hubo retraso (M).
        for turno, _, _ in SHIFTS:
            for cod_maq in vel_map.keys():
                if weekday == 5 and (turno == "N" or cod_maq in ("LIN-CORT-01", "LIN-LAM-01")):
                    continue
                if weekday == 6 and not (turno == "M" and cod_maq in ("LIN-CARDA-01", "LIN-TERM-01")):
                    continue

                id_of = f"OF-2026-{of_counter:05d}"
                of_counter += 1

                cod_prod = py_rng.choice(machine_products[cod_maq])
                t_plan = 8.0

                # Parada GMAO en ese turno + pequeñas microparadas/cambios de formato
                gmao_down = downtime_map.get((fecha_iso, turno, cod_maq), 0.0)
                minor_stops = round(float(rng.uniform(0.15, 0.65)), 2)
                t_oper = round(max(0.0, t_plan - gmao_down - minor_stops), 2)

                # Rendimiento algo menor en turno noche y cuando hubo parada GMAO
                base_perf = rng.uniform(0.84, 0.96)
                if turno == "N":
                    base_perf -= 0.03
                if gmao_down > 0:
                    base_perf -= 0.04
                perf = float(np.clip(base_perf, 0.65, 0.98))

                total_prod = round(t_oper * vel_map[cod_maq] * perf, 2)

                # Tasa de merma realista (1.5% - 5.5%, superior si hubo parada o turno N)
                scrap_rate = float(rng.uniform(0.015, 0.048))
                if turno == "N":
                    scrap_rate += 0.008
                if gmao_down > 1.5:
                    scrap_rate += 0.018
                if cod_maq in ("LIN-CARDA-01", "LIN-PUNZ-01"):
                    scrap_rate += 0.006

                merma = round(total_prod * scrap_rate, 2)
                buena = round(max(0.0, total_prod - merma), 2)

                if merma < 15.0:
                    causa_merma = "Sin Merma Significativa"
                else:
                    causa_merma = py_rng.choice(scrap_causes_by_machine[cod_maq])

                # Entrega a tiempo impactada por paradas GMAO largas
                otif_prob = 0.95 if gmao_down == 0 else (0.78 if gmao_down < 2.5 else 0.55)
                entrega_a_tiempo = 1 if rng.random() < otif_prob else 0

                of_rows.append(
                    {
                        "fecha": fecha_iso,
                        "turno": turno,
                        "id_of": id_of,
                        "cod_maquina": cod_maq,
                        "cod_producto": cod_prod,
                        "tiempo_planificado_h": t_plan,
                        "tiempo_operativo_h": t_oper,
                        "cantidad_buena": buena,
                        "merma_scrap": merma,
                        "causa_merma": causa_merma,
                        "entrega_a_tiempo": entrega_a_tiempo,
                    }
                )

                # Incidencias de calidad: ~22% de las OFs tienen 1 incidencia, ~6% tienen 2-3 incidencias
                p_inc = 0.28 if (scrap_rate > 0.045 or gmao_down > 1.0) else 0.16
                if t_oper > 0 and rng.random() < p_inc:
                    n_defects = 1 if rng.random() < 0.72 else int(py_rng.choice([2, 3]))
                    for _ in range(n_defects):
                        origen = py_rng.choices(origins, weights=origin_weights, k=1)[0]
                        if origen == "Vision_Artificial_Linea":
                            defecto = py_rng.choice(
                                [
                                    "Agujero / Defecto Superficial",
                                    "Gramaje Fuera de Tolerancia",
                                    "Delaminación Aluminio/Velo",
                                    "Contaminación Fibra",
                                ]
                            )
                        else:
                            defecto = py_rng.choice(defect_types)

                        sev = py_rng.choices(severities, weights=[0.52, 0.36, 0.12], k=1)[0]
                        uds_afec = round(float(rng.uniform(4.0, max(12.0, min(95.0, merma * 0.9 + 10.0)))), 2)

                        inc_rows.append(
                            {
                                "id_incidencia": f"INC-2026-{inc_counter:05d}",
                                "id_of": id_of,
                                "fecha_deteccion": fecha_iso,
                                "cod_maquina": cod_maq,
                                "cod_producto": cod_prod,
                                "origen_deteccion": origen,
                                "tipo_defecto": defecto,
                                "severidad": sev,
                                "unidades_afectadas": uds_afec,
                                "accion_tomada": py_rng.choice(actions),
                            }
                        )
                        inc_counter += 1

        current += timedelta(days=1)

    return pd.DataFrame(of_rows), pd.DataFrame(inc_rows)


def inject_anomalies(
    df_of: pd.DataFrame,
    df_inc: pd.DataFrame,
    df_gmao: pd.DataFrame,
    py_rng: random.Random,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """
    Introduce intencionadamente exactamente 5 tipos de anomalías realistas:
      1. Duplicados exactos de id_of (8 filas duplicadas en Ordenes_Fabricacion)
      2. Formatos de fecha mixtos (en Ordenes_Fabricacion, Incidencias_Calidad y GMAO)
      3. Espacios en blanco en cod_maquina (en las 3 tablas transaccionales)
      4. Exactamente 3 registros con merma_scrap negativa en Ordenes_Fabricacion
      5. Exactamente 2 registros con horas_reparacion nulas en Ordenes_Trabajo_GMAO
    """
    df_of = df_of.copy()
    df_inc = df_inc.copy()
    df_gmao = df_gmao.copy()

    # Formateo base de fechas en GMAO antes de inyectar anomalías
    df_gmao["fecha_inicio"] = df_gmao["fecha_inicio_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df_gmao["fecha_fin"] = df_gmao["fecha_fin_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df_gmao = df_gmao.drop(columns=["fecha_inicio_dt", "fecha_fin_dt"])

    stats: dict[str, int] = {}

    # 1) Exactamente 3 registros con merma_scrap negativa (elegidos con merma > 10)
    neg_candidates = df_of.index[df_of["merma_scrap"] > 10.0].tolist()
    neg_indices = py_rng.sample(neg_candidates, 3)
    for idx in neg_indices:
        df_of.at[idx, "merma_scrap"] = round(-abs(float(df_of.at[idx, "merma_scrap"])), 2)
    stats["merma_negativa_inyectada"] = len(neg_indices)

    # 2) Espacios en blanco en códigos de máquina
    ws_of_idx = py_rng.sample(df_of.index.tolist(), 18)
    for i, idx in enumerate(ws_of_idx):
        code = str(df_of.at[idx, "cod_maquina"])
        df_of.at[idx, "cod_maquina"] = f" {code} " if i % 3 == 0 else (f"{code}  " if i % 3 == 1 else f"  {code}")

    ws_inc_idx = py_rng.sample(df_inc.index.tolist(), 10)
    for i, idx in enumerate(ws_inc_idx):
        code = str(df_inc.at[idx, "cod_maquina"])
        df_inc.at[idx, "cod_maquina"] = f" {code}" if i % 2 == 0 else f"{code} "

    ws_gmao_idx = py_rng.sample(df_gmao.index.tolist(), 9)
    for i, idx in enumerate(ws_gmao_idx):
        code = str(df_gmao.at[idx, "cod_maquina"])
        df_gmao.at[idx, "cod_maquina"] = f"  {code} " if i % 2 == 0 else f"{code}  "

    stats["espacios_cod_maquina_inyectados"] = len(ws_of_idx) + len(ws_inc_idx) + len(ws_gmao_idx)

    # 3) Formatos de fecha mixtos
    date_formats = ["%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"]
    dt_of_idx = py_rng.sample(df_of.index.tolist(), 24)
    for i, idx in enumerate(dt_of_idx):
        dt_val = datetime.strptime(str(df_of.at[idx, "fecha"]), "%Y-%m-%d")
        df_of.at[idx, "fecha"] = dt_val.strftime(date_formats[i % len(date_formats)])

    dt_inc_idx = py_rng.sample(df_inc.index.tolist(), 12)
    for i, idx in enumerate(dt_inc_idx):
        dt_val = datetime.strptime(str(df_inc.at[idx, "fecha_deteccion"]), "%Y-%m-%d")
        df_inc.at[idx, "fecha_deteccion"] = dt_val.strftime(date_formats[i % len(date_formats)])

    gmao_dt_formats = ["%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M:%S"]
    dt_gmao_idx = py_rng.sample(df_gmao.index.tolist(), 10)
    for i, idx in enumerate(dt_gmao_idx):
        fmt = gmao_dt_formats[i % len(gmao_dt_formats)]
        dt_ini = datetime.strptime(str(df_gmao.at[idx, "fecha_inicio"]), "%Y-%m-%d %H:%M:%S")
        dt_fin = datetime.strptime(str(df_gmao.at[idx, "fecha_fin"]), "%Y-%m-%d %H:%M:%S")
        df_gmao.at[idx, "fecha_inicio"] = dt_ini.strftime(fmt)
        df_gmao.at[idx, "fecha_fin"] = dt_fin.strftime(fmt)

    stats["fechas_mixtas_inyectadas"] = len(dt_of_idx) + len(dt_inc_idx) + len(dt_gmao_idx)

    # 4) Exactamente 2 registros con horas_reparacion nulas en Ordenes_Trabajo_GMAO
    null_hr_idx = py_rng.sample(df_gmao.index.tolist(), 2)
    for idx in null_hr_idx:
        df_gmao.at[idx, "horas_reparacion"] = np.nan
    stats["horas_reparacion_nulas_inyectadas"] = len(null_hr_idx)

    # 5) Duplicados exactos de id_of en Ordenes_Fabricacion (excluyendo los de merma negativa
    #    para que haya exactamente 3 filas con merma negativa en todo el Excel)
    clean_dup_pool = [idx for idx in df_of.index.tolist() if idx not in neg_indices]
    dup_indices = py_rng.sample(clean_dup_pool, 8)
    dup_rows = df_of.loc[dup_indices].copy()
    df_of = pd.concat([df_of, dup_rows], ignore_index=True)
    stats["duplicados_id_of_inyectados"] = len(dup_indices)

    return df_of, df_inc, df_gmao, stats


def main() -> None:
    rng = np.random.default_rng(SEED)
    py_rng = random.Random(SEED)

    RAW_EXCEL_DIR.mkdir(parents=True, exist_ok=True)

    df_maquinas = build_maestros_maquinas()
    df_productos = build_maestros_productos()
    df_gmao_clean = generate_gmao_work_orders(rng, py_rng)
    downtime_map = compute_shift_downtime_map(df_gmao_clean)

    df_of_clean, df_inc_clean = generate_erp_production_and_quality(
        df_maquinas=df_maquinas,
        df_productos=df_productos,
        downtime_map=downtime_map,
        rng=rng,
        py_rng=py_rng,
    )

    df_of_raw, df_inc_raw, df_gmao_raw, anomaly_stats = inject_anomalies(
        df_of=df_of_clean,
        df_inc=df_inc_clean,
        df_gmao=df_gmao_clean,
        py_rng=py_rng,
    )

    erp_path = RAW_EXCEL_DIR / "export_erp_produccion.xlsx"
    gmao_path = RAW_EXCEL_DIR / "export_gmao_mantenimiento.xlsx"

    with pd.ExcelWriter(erp_path, engine="openpyxl") as writer:
        df_maquinas.to_excel(writer, sheet_name="Maestros_Maquinas", index=False)
        df_productos.to_excel(writer, sheet_name="Maestros_Productos", index=False)
        df_of_raw.to_excel(writer, sheet_name="Ordenes_Fabricacion", index=False)
        df_inc_raw.to_excel(writer, sheet_name="Incidencias_Calidad", index=False)

    with pd.ExcelWriter(gmao_path, engine="openpyxl") as writer:
        df_gmao_raw.to_excel(writer, sheet_name="Ordenes_Trabajo_GMAO", index=False)

    print("Generación completada con éxito:")
    print(f"  - {erp_path}")
    print(f"      Maestros_Maquinas:   {len(df_maquinas)} filas")
    print(f"      Maestros_Productos:  {len(df_productos)} filas")
    print(f"      Ordenes_Fabricacion: {len(df_of_raw)} filas")
    print(f"      Incidencias_Calidad: {len(df_inc_raw)} filas")
    print(f"  - {gmao_path}")
    print(f"      Ordenes_Trabajo_GMAO:{len(df_gmao_raw)} filas")
    print("Anomalías inyectadas:", anomaly_stats)


if __name__ == "__main__":
    main()
