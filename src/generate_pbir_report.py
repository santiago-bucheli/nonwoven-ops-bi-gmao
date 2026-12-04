"""
Generador ejecutivo de páginas y visuales PBIR para powerbi/tablero.Report/definition/.

Construye 3 páginas en formato PBIR (1280x720, sin solapamientos) bajo criterios
de diseño ejecutivo industrial:
  - Sin siglas técnicas aisladas en títulos, subtítulos ni encabezados (excepto GMAO y OEE entre paréntesis donde se solicita).
  - Título y Subtítulo activados en todas las tarjetas, filtros, gráficos y tablas.
  - Paleta industrial sobria: azul marino (#1E3A5F) / gris pizarra (#334155) para
    operación general y naranja/rojo (#C2410C / #DC2626) solo para mermas,
    averías correctivas y alertas.

Páginas:
  1. 1. Resumen Ejecutivo
  2. 2. Línea de Carda y Mermas
  3. 3. Mantenimiento GMAO
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_DEF_DIR = PROJECT_ROOT / "powerbi" / "tablero.Report" / "definition"
PAGES_DIR = REPORT_DEF_DIR / "pages"

SCHEMA_PAGES_META = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"

PAGE_WIDTH = 1280
PAGE_HEIGHT = 720

# Paleta industrial sobria
COLOR_NAVY_DARK = "#0F172A"
COLOR_NAVY = "#1E3A5F"
COLOR_SLATE = "#334155"
COLOR_STEEL = "#475569"
COLOR_MUTED = "#64748B"
COLOR_BORDER = "#CBD5E1"
COLOR_CANVAS = "#F1F5F9"
COLOR_WHITE = "#FFFFFF"
COLOR_ALERT_ORANGE = "#C2410C"
COLOR_ALERT_RED = "#DC2626"


def expr_literal(val: str) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": val}}}


def field_measure(entity: str, prop: str, display_name: str | None = None) -> dict[str, Any]:
    proj: dict[str, Any] = {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display_name:
        proj["displayName"] = display_name
    return proj


def field_column(entity: str, prop: str, display_name: str | None = None) -> dict[str, Any]:
    proj: dict[str, Any] = {
        "field": {
            "Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display_name:
        proj["displayName"] = display_name
    return proj


def field_sum(entity: str, prop: str, display_name: str) -> dict[str, Any]:
    return {
        "field": {
            "Aggregation": {
                "Expression": {
                    "Column": {
                        "Expression": {"SourceRef": {"Entity": entity}},
                        "Property": prop,
                    }
                },
                "Function": 0,  # Sum
            }
        },
        "queryRef": f"Sum({entity}.{prop})",
        "nativeQueryRef": display_name,
        "displayName": display_name,
    }


def container_style(
    title: str,
    subtitle: str,
    accent_border: str = COLOR_BORDER,
    title_color: str = COLOR_NAVY_DARK,
) -> dict[str, Any]:
    return {
        "background": [
            {
                "properties": {
                    "show": expr_literal("true"),
                    "color": {"solid": {"color": expr_literal(f"'{COLOR_WHITE}'")}},
                    "transparency": expr_literal("0D"),
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": expr_literal("true"),
                    "color": {"solid": {"color": expr_literal(f"'{accent_border}'")}},
                    "radius": expr_literal("8D"),
                }
            }
        ],
        "title": [
            {
                "properties": {
                    "show": expr_literal("true"),
                    "text": expr_literal(f"'{title}'"),
                    "fontColor": {"solid": {"color": expr_literal(f"'{title_color}'")}},
                    "fontSize": expr_literal("11D"),
                    "bold": expr_literal("true"),
                }
            }
        ],
        "subTitle": [
            {
                "properties": {
                    "show": expr_literal("true"),
                    "text": expr_literal(f"'{subtitle}'"),
                    "fontColor": {"solid": {"color": expr_literal(f"'{COLOR_MUTED}'")}},
                    "fontSize": expr_literal("9D"),
                }
            }
        ],
    }


def make_header_visual(name: str, title: str, subtitle: str) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": 20,
            "y": 14,
            "z": 0,
            "width": 1240,
            "height": 48,
            "tabOrder": 0,
        },
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": title,
                                            "textStyle": {
                                                "fontWeight": "bold",
                                                "fontSize": "15pt",
                                                "color": COLOR_WHITE,
                                            },
                                        },
                                        {
                                            "value": f"   |   {subtitle}",
                                            "textStyle": {
                                                "fontSize": "10pt",
                                                "color": "#CBD5E1",
                                            },
                                        },
                                    ]
                                }
                            ]
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [
                    {
                        "properties": {
                            "show": expr_literal("true"),
                            "color": {"solid": {"color": expr_literal(f"'{COLOR_NAVY_DARK}'")}},
                            "transparency": expr_literal("0D"),
                        }
                    }
                ],
                "border": [
                    {
                        "properties": {
                            "show": expr_literal("true"),
                            "color": {"solid": {"color": expr_literal(f"'{COLOR_NAVY}'")}},
                            "radius": expr_literal("8D"),
                        }
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def make_kpi_card(
    name: str,
    x: int,
    width: int,
    measure_name: str,
    title: str,
    subtitle: str,
    value_color: str,
    is_alert: bool,
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 76,
            "z": tab_order * 100,
            "width": width,
            "height": 124,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [field_measure("_Medidas_KPI", measure_name, display_name=title)]
                    }
                }
            },
            "objects": {
                "labels": [
                    {
                        "properties": {
                            "color": {"solid": {"color": expr_literal(f"'{value_color}'")}},
                            "fontSize": expr_literal("26D"),
                            "labelDisplayUnits": expr_literal("1D"),
                        }
                    }
                ],
                "categoryLabels": [
                    {
                        "properties": {
                            "show": expr_literal("false"),
                        }
                    }
                ],
            },
            "visualContainerObjects": container_style(
                title=title,
                subtitle=subtitle,
                accent_border=COLOR_ALERT_ORANGE if is_alert else COLOR_BORDER,
                title_color=COLOR_ALERT_RED if is_alert else COLOR_NAVY_DARK,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def make_slicer(
    name: str,
    x: int,
    width: int,
    entity: str,
    col: str,
    title: str,
    subtitle: str,
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 76,
            "z": tab_order * 100,
            "width": width,
            "height": 124,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [field_column(entity, col, display_name=title)]
                    }
                }
            },
            "objects": {
                "data": [
                    {
                        "properties": {
                            "mode": expr_literal("'Dropdown'"),
                        }
                    }
                ],
                "header": [
                    {
                        "properties": {
                            "show": expr_literal("false"),
                        }
                    }
                ],
                "items": [
                    {
                        "properties": {
                            "fontColor": {"solid": {"color": expr_literal(f"'{COLOR_NAVY_DARK}'")}},
                            "textSize": expr_literal("10D"),
                        }
                    }
                ],
            },
            "visualContainerObjects": container_style(
                title=title,
                subtitle=subtitle,
                accent_border=COLOR_BORDER,
                title_color=COLOR_NAVY_DARK,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def make_line_chart_series(
    name: str,
    x: int,
    title: str,
    subtitle: str,
    cat_entity: str,
    cat_col: str,
    cat_label: str,
    series_entity: str,
    series_col: str,
    series_label: str,
    y_proj: dict[str, Any],
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 216,
            "z": tab_order * 100,
            "width": 612,
            "height": 484,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": "lineChart",
            "query": {
                "queryState": {
                    "Category": {"projections": [field_column(cat_entity, cat_col, display_name=cat_label)]},
                    "Series": {"projections": [field_column(series_entity, series_col, display_name=series_label)]},
                    "Y": {"projections": [y_proj]},
                }
            },
            "objects": {
                "legend": [{"properties": {"show": expr_literal("true")}}],
                "labels": [{"properties": {"show": expr_literal("true")}}],
            },
            "visualContainerObjects": container_style(title=title, subtitle=subtitle),
            "drillFilterOtherVisuals": True,
        },
    }


def make_bar_or_column_chart(
    name: str,
    visual_type: str,
    x: int,
    title: str,
    subtitle: str,
    cat_entity: str,
    cat_col: str,
    cat_label: str,
    y_proj: dict[str, Any],
    fill_color: str,
    is_alert: bool,
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 216,
            "z": tab_order * 100,
            "width": 612,
            "height": 484,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": visual_type,
            "query": {
                "queryState": {
                    "Category": {"projections": [field_column(cat_entity, cat_col, display_name=cat_label)]},
                    "Y": {"projections": [y_proj]},
                }
            },
            "objects": {
                "dataPoint": [
                    {
                        "properties": {
                            "fill": {"solid": {"color": expr_literal(f"'{fill_color}'")}}
                        }
                    }
                ],
                "labels": [{"properties": {"show": expr_literal("true")}}],
            },
            "visualContainerObjects": container_style(
                title=title,
                subtitle=subtitle,
                accent_border=COLOR_ALERT_ORANGE if is_alert else COLOR_BORDER,
                title_color=COLOR_ALERT_RED if is_alert else COLOR_NAVY_DARK,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def make_combo_chart(
    name: str,
    x: int,
    title: str,
    subtitle: str,
    cat_entity: str,
    cat_col: str,
    cat_label: str,
    col_proj: dict[str, Any],
    line_proj: dict[str, Any],
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 216,
            "z": tab_order * 100,
            "width": 612,
            "height": 484,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": "lineClusteredColumnComboChart",
            "query": {
                "queryState": {
                    "Category": {"projections": [field_column(cat_entity, cat_col, display_name=cat_label)]},
                    "Y": {"projections": [col_proj]},
                    "Y2": {"projections": [line_proj]},
                }
            },
            "objects": {
                "dataPoint": [
                    {
                        "properties": {
                            "fill": {"solid": {"color": expr_literal(f"'{COLOR_ALERT_ORANGE}'")}}
                        }
                    }
                ],
                "legend": [{"properties": {"show": expr_literal("true")}}],
                "labels": [{"properties": {"show": expr_literal("true")}}],
            },
            "visualContainerObjects": container_style(
                title=title,
                subtitle=subtitle,
                accent_border=COLOR_ALERT_ORANGE,
                title_color=COLOR_ALERT_RED,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def make_table_visual(
    name: str,
    x: int,
    title: str,
    subtitle: str,
    projections: list[dict[str, Any]],
    is_alert: bool,
    tab_order: int,
) -> dict[str, Any]:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": 216,
            "z": tab_order * 100,
            "width": 612,
            "height": 484,
            "tabOrder": tab_order * 100,
        },
        "visual": {
            "visualType": "tableEx",
            "query": {
                "queryState": {
                    "Values": {"projections": projections}
                }
            },
            "visualContainerObjects": container_style(
                title=title,
                subtitle=subtitle,
                accent_border=COLOR_ALERT_ORANGE if is_alert else COLOR_BORDER,
                title_color=COLOR_NAVY_DARK,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def build_pages_spec() -> list[dict[str, Any]]:
    # 4 tarjetas arriba: 298px cada una con canal de 16px
    xs_4 = [20, 334, 648, 962]
    # 3 elementos arriba (filtros o tarjetas): 402 / 404 / 402 con canal de 16px
    xs_3 = [(20, 402), (438, 404), (858, 402)]

    # =========================================================================
    # PÁGINA 1: 1. Resumen Ejecutivo
    # =========================================================================
    p1_visuals = [
        make_header_visual(
            "p1_header",
            "1. Resumen Ejecutivo de Operaciones",
            "Visión consolidada de eficiencia de planta, disponibilidad, coste de merma y cumplimiento de entregas",
        ),
        make_kpi_card(
            name="p1_card_eficiencia",
            x=xs_4[0],
            width=298,
            measure_name="OEE %",
            title="Eficiencia Global de Planta (OEE)",
            subtitle="Disponibilidad × Rendimiento × Calidad",
            value_color=COLOR_NAVY,
            is_alert=False,
            tab_order=1,
        ),
        make_kpi_card(
            name="p1_card_disponibilidad",
            x=xs_4[1],
            width=298,
            measure_name="Disponibilidad %",
            title="Disponibilidad de Máquina",
            subtitle="Tiempo operativo real frente al planificado",
            value_color=COLOR_SLATE,
            is_alert=False,
            tab_order=2,
        ),
        make_kpi_card(
            name="p1_card_merma_eur",
            x=xs_4[2],
            width=298,
            measure_name="Coste Merma €",
            title="Impacto Económico de Merma (€)",
            subtitle="Valor económico del material rechazado",
            value_color=COLOR_ALERT_RED,
            is_alert=True,
            tab_order=3,
        ),
        make_kpi_card(
            name="p1_card_entregas",
            x=xs_4[3],
            width=298,
            measure_name="OTD Entregas a Tiempo %",
            title="Entregas a Tiempo",
            subtitle="Porcentaje de pedidos completados en plazo",
            value_color=COLOR_NAVY,
            is_alert=False,
            tab_order=4,
        ),
        make_line_chart_series(
            name="p1_chart_eficiencia_turno",
            x=20,
            title="Evolución de Eficiencia Global por Turno",
            subtitle="Comparativa mensual de rendimiento entre los turnos de mañana, tarde y noche",
            cat_entity="Dim_Calendario",
            cat_col="Año_Mes",
            cat_label="Año y Mes",
            series_entity="clean_ordenes_fabricacion",
            series_col="turno",
            series_label="Turno",
            y_proj=field_measure("_Medidas_KPI", "OEE %", display_name="Eficiencia Global (%)"),
            tab_order=5,
        ),
        make_bar_or_column_chart(
            name="p1_chart_produccion_familia",
            visual_type="clusteredBarChart",
            x=648,
            title="Producción Conforme por Familia de Producto",
            subtitle="Metros cuadrados válidos fabricados por línea de negocio",
            cat_entity="clean_maestros_productos",
            cat_col="familia",
            cat_label="Familia de Producto",
            y_proj=field_sum(
                "clean_ordenes_fabricacion",
                "cantidad_buena",
                "Producción Conforme (m²)",
            ),
            fill_color=COLOR_NAVY,
            is_alert=False,
            tab_order=6,
        ),
    ]

    # =========================================================================
    # PÁGINA 2: 2. Línea de Carda y Mermas
    # =========================================================================
    p2_visuals = [
        make_header_visual(
            "p2_header",
            "2. Línea de Carda y Control de Mermas",
            "Análisis de material rechazado por referencia y trazabilidad de alertas de visión artificial",
        ),
        make_slicer(
            name="p2_slicer_maquina",
            x=xs_3[0][0],
            width=xs_3[0][1],
            entity="clean_maestros_maquinas",
            col="nombre_maquina",
            title="Máquina / Línea",
            subtitle="Filtre por línea productiva (Carda, Punzonadora, Horno...)",
            tab_order=1,
        ),
        make_slicer(
            name="p2_slicer_producto",
            x=xs_3[1][0],
            width=xs_3[1][1],
            entity="clean_maestros_productos",
            col="cod_producto",
            title="Referencia de Producto",
            subtitle="Seleccione panel aislante, geotextil o fieltro técnico",
            tab_order=2,
        ),
        make_slicer(
            name="p2_slicer_turno",
            x=xs_3[2][0],
            width=xs_3[2][1],
            entity="clean_ordenes_fabricacion",
            col="turno",
            title="Turno",
            subtitle="Segmentación por turno Mañana (M), Tarde (T) o Noche (N)",
            tab_order=3,
        ),
        make_combo_chart(
            name="p2_chart_merma_referencia",
            x=20,
            title="Tasa e Impacto de Merma por Referencia",
            subtitle="Columnas: coste económico de merma (€) · Línea: porcentaje de merma sobre producción",
            cat_entity="clean_maestros_productos",
            cat_col="cod_producto",
            cat_label="Referencia de Producto",
            col_proj=field_measure("_Medidas_KPI", "Coste Merma €", display_name="Impacto de Merma (€)"),
            line_proj=field_measure("_Medidas_KPI", "Merma %", display_name="Tasa de Merma (%)"),
            tab_order=4,
        ),
        make_table_visual(
            name="p2_table_ordenes_vision",
            x=648,
            title="Detalle de Órdenes de Fabricación y Alertas de Visión Artificial en Línea",
            subtitle="Producción conforme, merma y avisos automáticos consolidados sin doble conteo",
            projections=[
                field_column("vw_calidad_sin_doble_conteo", "fecha", "Fecha"),
                field_column("vw_calidad_sin_doble_conteo", "id_of", "Orden de Fabricación"),
                field_column("clean_maestros_maquinas", "nombre_maquina", "Máquina / Línea"),
                field_column("clean_maestros_productos", "cod_producto", "Referencia"),
                field_sum("vw_calidad_sin_doble_conteo", "cantidad_buena", "Producción Conforme (m²)"),
                field_sum("vw_calidad_sin_doble_conteo", "merma_scrap", "Merma (m²)"),
                field_measure("_Medidas_KPI", "Alertas Vision Artificial", "Alertas Visión Artificial"),
            ],
            is_alert=True,
            tab_order=5,
        ),
    ]

    # =========================================================================
    # PÁGINA 3: 3. Mantenimiento GMAO
    # =========================================================================
    p3_visuals = [
        make_header_visual(
            "p3_header",
            "3. Mantenimiento GMAO y Fiabilidad de Activos",
            "Control de averías correctivas, tiempos de recuperación y balance de mantenimiento preventivo",
        ),
        make_kpi_card(
            name="p3_card_tiempo_entre_averias",
            x=xs_3[0][0],
            width=xs_3[0][1],
            measure_name="MTBF Horas",
            title="Tiempo Medio Entre Averías (Horas)",
            subtitle="Horas operativas medias antes de una parada no planificada",
            value_color=COLOR_NAVY,
            is_alert=False,
            tab_order=1,
        ),
        make_kpi_card(
            name="p3_card_tiempo_reparacion",
            x=xs_3[1][0],
            width=xs_3[1][1],
            measure_name="MTTR Horas",
            title="Tiempo Medio de Reparación (Horas)",
            subtitle="Duración media de intervención en averías correctivas",
            value_color=COLOR_ALERT_RED,
            is_alert=True,
            tab_order=2,
        ),
        make_kpi_card(
            name="p3_card_preventivo_pct",
            x=xs_3[2][0],
            width=xs_3[2][1],
            measure_name="Ratio Preventivo %",
            title="% Mantenimiento Preventivo",
            subtitle="Proporción de trabajos planificados sobre el total GMAO",
            value_color=COLOR_SLATE,
            is_alert=False,
            tab_order=3,
        ),
        make_bar_or_column_chart(
            name="p3_chart_parada_causa",
            visual_type="clusteredColumnChart",
            x=20,
            title="Horas de Parada por Causa Raíz",
            subtitle="Tiempo total de inactividad de máquina clasificado por motivo técnico en GMAO",
            cat_entity="clean_ordenes_trabajo_gmao",
            cat_col="causa_raiz",
            cat_label="Causa Raíz",
            y_proj=field_sum(
                "clean_ordenes_trabajo_gmao",
                "horas_reparacion",
                "Horas de Parada",
            ),
            fill_color=COLOR_ALERT_ORANGE,
            is_alert=True,
            tab_order=4,
        ),
        make_table_visual(
            name="p3_table_registro_gmao",
            x=648,
            title="Registro de Órdenes de Trabajo GMAO (Preventivo vs. Correctivo)",
            subtitle="Detalle de intervenciones técnicas, duración de parada y coste de repuestos",
            projections=[
                field_column("clean_ordenes_trabajo_gmao", "id_ot", "Orden de Trabajo"),
                field_column("clean_maestros_maquinas", "nombre_maquina", "Máquina / Línea"),
                field_column("clean_ordenes_trabajo_gmao", "tipo_mantenimiento", "Tipo de Mantenimiento"),
                field_column("clean_ordenes_trabajo_gmao", "causa_raiz", "Causa Raíz"),
                field_sum("clean_ordenes_trabajo_gmao", "horas_reparacion", "Horas de Parada"),
                field_sum("clean_ordenes_trabajo_gmao", "coste_repuestos_eur", "Coste Repuestos (€)"),
            ],
            is_alert=False,
            tab_order=5,
        ),
    ]

    return [
        {
            "name": "p1_resumen_ejecutivo",
            "displayName": "1. Resumen Ejecutivo",
            "visuals": p1_visuals,
        },
        {
            "name": "p2_linea_carda_mermas",
            "displayName": "2. Línea de Carda y Mermas",
            "visuals": p2_visuals,
        },
        {
            "name": "p3_mantenimiento_gmao",
            "displayName": "3. Mantenimiento GMAO",
            "visuals": p3_visuals,
        },
    ]


def validate_no_overlaps(page_name: str, visuals: list[dict[str, Any]]) -> None:
    """Verifica que ningún visual se solape ni exceda el lienzo 1280x720."""
    boxes = []
    for v in visuals:
        pos = v["position"]
        x1, y1 = pos["x"], pos["y"]
        x2, y2 = x1 + pos["width"], y1 + pos["height"]
        assert 0 <= x1 < x2 <= PAGE_WIDTH, f"{page_name}/{v['name']} excede ancho 1280"
        assert 0 <= y1 < y2 <= PAGE_HEIGHT, f"{page_name}/{v['name']} excede alto 720"
        boxes.append((v["name"], x1, y1, x2, y2))

    for i in range(len(boxes)):
        n1, ax1, ay1, ax2, ay2 = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, bx1, by1, bx2, by2 = boxes[j]
            overlap_x = ax1 < bx2 and ax2 > bx1
            overlap_y = ay1 < by2 and ay2 > by1
            assert not (overlap_x and overlap_y), (
                f"Solapamiento detectado en {page_name}: {n1} y {n2}"
            )


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    if not PAGES_DIR.exists():
        raise FileNotFoundError(f"No se encontró el directorio PBIR: {PAGES_DIR}")

    for child in list(PAGES_DIR.iterdir()):
        if child.is_dir():
            shutil.rmtree(child)

    pages = build_pages_spec()
    page_order = []

    for page in pages:
        page_id = page["name"]
        page_order.append(page_id)
        validate_no_overlaps(page["displayName"], page["visuals"])

        page_dir = PAGES_DIR / page_id
        page_json = {
            "$schema": SCHEMA_PAGE,
            "name": page_id,
            "displayName": page["displayName"],
            "displayOption": "FitToPage",
            "height": PAGE_HEIGHT,
            "width": PAGE_WIDTH,
            "objects": {
                "background": [
                    {
                        "properties": {
                            "color": {"solid": {"color": expr_literal(f"'{COLOR_CANVAS}'")}},
                            "transparency": expr_literal("0D"),
                        }
                    }
                ]
            },
        }
        write_json(page_dir / "page.json", page_json)

        for visual in page["visuals"]:
            vis_dir = page_dir / "visuals" / visual["name"]
            write_json(vis_dir / "visual.json", visual)

    pages_meta = {
        "$schema": SCHEMA_PAGES_META,
        "pageOrder": page_order,
        "activePageName": page_order[0],
    }
    write_json(PAGES_DIR / "pages.json", pages_meta)

    print("Generación PBIR ejecutiva completada con éxito (0 solapamientos, 1280x720):")
    for p in pages:
        print(f"  - {p['displayName']} ({p['name']}): {len(p['visuals'])} visuales")


if __name__ == "__main__":
    main()
