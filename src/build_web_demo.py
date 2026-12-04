"""
Generador de la demo web interactiva (docs/index.html) para GitHub Pages.

Lee los CSV limpios de data/clean_exports/, incrusta el dataset compacto en JSON
directamente en docs/index.html (HTML + Tailwind CSS + Chart.js, sin backend)
replicando exactamente las 3 pestañas, KPIs, paleta industrial sobria y lógica
anti doble conteo del modelo Power BI (.pbip).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean_exports"
OUTPUT_HTML = PROJECT_ROOT / "docs" / "index.html"


def build_embedded_payload() -> dict:
    df_maq = pd.read_csv(CLEAN_DIR / "clean_maestros_maquinas.csv")
    df_prod = pd.read_csv(CLEAN_DIR / "clean_maestros_productos.csv")
    df_cal = pd.read_csv(CLEAN_DIR / "vw_calidad_sin_doble_conteo.csv")
    df_gmao = pd.read_csv(CLEAN_DIR / "clean_ordenes_trabajo_gmao.csv")

    maquinas = {
        r["cod_maquina"]: {
            "nombre": r["nombre_maquina"],
            "seccion": r["seccion"],
            "vel": float(r["velocidad_nominal_hora"]),
            "coste_h": float(r["coste_horario_eur"]),
            "criticidad": r["criticidad"],
        }
        for _, r in df_maq.iterrows()
    }

    productos = {
        r["cod_producto"]: {
            "nombre": r["nombre_producto"],
            "familia": r["familia"],
            "gramaje": int(r["gramaje_gsm"]),
            "reciclada": float(r["pct_fibra_reciclada"]),
            "coste": float(r["coste_estandar_eur"]),
        }
        for _, r in df_prod.iterrows()
    }

    # Registros compactos de vw_calidad_sin_doble_conteo (1 fila por Orden de Fabricación, 0% doble conteo)
    # [fecha, turno, cod_maquina, cod_producto, t_plan, t_oper, buena, merma, coste_merma, entrega, id_of, alertas_va]
    ordenes = [
        [
            str(r["fecha"]),
            str(r["turno"]),
            str(r["cod_maquina"]),
            str(r["cod_producto"]),
            round(float(r["tiempo_planificado_h"]), 2),
            round(float(r["tiempo_operativo_h"]), 2),
            round(float(r["cantidad_buena"]), 2),
            round(float(r["merma_scrap"]), 2),
            round(float(r["coste_merma_eur"]), 2),
            int(r["entrega_a_tiempo"]),
            str(r["id_of"]),
            int(r["conteo_alertas_vision_artificial"]),
        ]
        for _, r in df_cal.iterrows()
    ]

    # Registros compactos de GMAO
    # [id_ot, cod_maquina, tipo_mantenimiento, fecha_inicio, horas_reparacion, causa_raiz, coste_repuestos_eur]
    gmao = [
        [
            str(r["id_ot"]),
            str(r["cod_maquina"]),
            str(r["tipo_mantenimiento"]),
            str(r["fecha_inicio"])[:10],
            round(float(r["horas_reparacion"]), 2),
            str(r["causa_raiz"]),
            round(float(r["coste_repuestos_eur"]), 2),
        ]
        for _, r in df_gmao.iterrows()
    ]

    return {
        "maquinas": maquinas,
        "productos": productos,
        "ordenes": ordenes,
        "gmao": gmao,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cuadro de Mando Operativo ERP + GMAO — Planta de Textiles No Tejidos</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <script>
    tailwind.config = {
      theme: {
        extend: {
          colors: {
            navy: { 900: '#0F172A', 800: '#1E3A5F', 700: '#2B4C7E' },
            slateind: { 700: '#334155', 500: '#64748B', 200: '#CBD5E1', 100: '#F1F5F9' },
            alert: { orange: '#C2410C', red: '#DC2626', soft: '#FFF7ED' }
          }
        }
      }
    };
  </script>
  <style>
    body { background-color: #F1F5F9; color: #0F172A; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
    .tab-btn.active { background-color: #1E3A5F; color: #FFFFFF; border-color: #1E3A5F; }
    .tab-btn { transition: all 0.15s ease; }
    .kpi-card { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 10px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }
    .kpi-card.alert-card { border-color: #FDBA74; border-left: 4px solid #C2410C; }
    .panel-box { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 10px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }
    .panel-box.alert-box { border-top: 3px solid #C2410C; }
    .table-scroll { max-height: 360px; overflow-y: auto; }
    .table-scroll thead th { position: sticky; top: 0; background: #F8FAFC; z-index: 10; }
  </style>
</head>
<body class="min-h-screen">

  <!-- Banner discreto de versión web interactiva del modelo Power BI -->
  <div class="bg-slate-800 text-slate-200 text-xs py-2 px-4 border-b border-slate-700">
    <div class="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <span class="inline-block w-2 h-2 rounded-full bg-emerald-400"></span>
        <span>
          <strong>Demo Web Interactiva</strong> — Réplica fiel del modelo semántico <strong>Power BI (.pbip)</strong> del repositorio
          <code class="bg-slate-700 px-1.5 py-0.5 rounded text-slate-100">nonwoven-ops-bi-gmao</code>
          (datos limpios de 6 meses · 3 turnos · 0% doble conteo validado con pytest).
        </span>
      </div>
      <div class="flex items-center gap-3 text-slate-300">
        <span>Fuente: <code class="text-slate-100">data/clean_exports/</code></span>
        <span class="text-slate-500">|</span>
        <span>Modelo: <code class="text-slate-100">powerbi/tablero.pbip</code></span>
      </div>
    </div>
  </div>

  <!-- Contenedor principal -->
  <div class="max-w-7xl mx-auto px-4 py-4 space-y-4">

    <!-- Cabecera ejecutiva + Navegación por pestañas -->
    <header class="bg-navy-900 text-white rounded-xl px-5 py-3.5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
      <div>
        <h1 class="text-lg font-bold tracking-tight">Cuadro de Mando Operativo ERP + GMAO</h1>
        <p class="text-xs text-slate-300">Planta de Textiles No Tejidos · Paneles Termoacústicos Reciclados, Geotextiles y Fieltros Técnicos</p>
      </div>
      <nav class="flex flex-wrap items-center gap-2" role="tablist">
        <button id="tab-btn-1" onclick="switchTab(1)" class="tab-btn active text-xs font-semibold px-3.5 py-2 rounded-lg border border-slate-600 bg-slate-800 text-slate-200 hover:bg-navy-800">
          1. Resumen Ejecutivo
        </button>
        <button id="tab-btn-2" onclick="switchTab(2)" class="tab-btn text-xs font-semibold px-3.5 py-2 rounded-lg border border-slate-600 bg-slate-800 text-slate-200 hover:bg-navy-800">
          2. Línea de Carda y Mermas
        </button>
        <button id="tab-btn-3" onclick="switchTab(3)" class="tab-btn text-xs font-semibold px-3.5 py-2 rounded-lg border border-slate-600 bg-slate-800 text-slate-200 hover:bg-navy-800">
          3. Mantenimiento GMAO
        </button>
      </nav>
    </header>

    <!-- Indicador discreto de filtros activos (visible solo cuando hay algún filtro aplicado) -->
    <div id="active-filters-bar" class="hidden bg-amber-50 border border-amber-300 text-amber-900 rounded-lg px-4 py-2 text-xs flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <span class="font-semibold">Filtros activos aplicados a todo el cuadro de mando:</span>
        <span id="active-filters-text" class="text-amber-800"></span>
      </div>
      <button onclick="resetFilters()" class="text-xs font-semibold text-alert-orange hover:underline">
        Restablecer filtros
      </button>
    </div>

    <!-- =================================================================== -->
    <!-- PESTAÑA 1: 1. Resumen Ejecutivo                                     -->
    <!-- =================================================================== -->
    <section id="tab-1" class="space-y-4">
      <!-- 4 Tarjetas KPI superiores -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="kpi-card p-4">
          <div class="text-xs font-bold text-navy-900">Eficiencia Global de Planta (OEE)</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Disponibilidad × Rendimiento × Calidad</div>
          <div id="kpi-oee" class="text-3xl font-bold text-navy-800 mt-3">--</div>
        </div>
        <div class="kpi-card p-4">
          <div class="text-xs font-bold text-navy-900">Disponibilidad de Máquina</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Tiempo operativo real frente al planificado</div>
          <div id="kpi-disp" class="text-3xl font-bold text-slateind-700 mt-3">--</div>
        </div>
        <div class="kpi-card alert-card p-4">
          <div class="text-xs font-bold text-alert-red">Impacto Económico de Merma (€)</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Valor económico del material rechazado</div>
          <div id="kpi-merma-eur" class="text-3xl font-bold text-alert-red mt-3">--</div>
        </div>
        <div class="kpi-card p-4">
          <div class="text-xs font-bold text-navy-900">Entregas a Tiempo</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Porcentaje de pedidos completados en plazo</div>
          <div id="kpi-entregas" class="text-3xl font-bold text-navy-800 mt-3">--</div>
        </div>
      </div>

      <!-- 2 Gráficos inferiores -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="panel-box p-4">
          <div class="mb-3">
            <h2 class="text-sm font-bold text-navy-900">Evolución de Eficiencia Global por Turno</h2>
            <p class="text-xs text-slateind-500">Comparativa mensual de rendimiento entre los turnos de mañana, tarde y noche</p>
          </div>
          <div class="h-80">
            <canvas id="chart-eficiencia-turno"></canvas>
          </div>
        </div>

        <div class="panel-box p-4">
          <div class="mb-3">
            <h2 class="text-sm font-bold text-navy-900">Producción Conforme por Familia de Producto</h2>
            <p class="text-xs text-slateind-500">Metros cuadrados válidos fabricados por línea de negocio</p>
          </div>
          <div class="h-80">
            <canvas id="chart-produccion-familia"></canvas>
          </div>
        </div>
      </div>
    </section>

    <!-- =================================================================== -->
    <!-- PESTAÑA 2: 2. Línea de Carda y Mermas                               -->
    <!-- =================================================================== -->
    <section id="tab-2" class="hidden space-y-4">
      <!-- 3 Filtros superiores -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="kpi-card p-4">
          <label for="filter-maquina" class="block text-xs font-bold text-navy-900">Máquina / Línea</label>
          <p class="text-[11px] text-slateind-500 mt-0.5 mb-2">Filtre por línea productiva (Carda, Punzonadora, Horno...)</p>
          <select id="filter-maquina" onchange="onFilterChange()" class="w-full text-xs border border-slate-300 rounded-lg px-2.5 py-2 bg-slate-50 text-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-800">
            <option value="ALL">Todas las máquinas / líneas</option>
          </select>
        </div>

        <div class="kpi-card p-4">
          <label for="filter-producto" class="block text-xs font-bold text-navy-900">Referencia de Producto</label>
          <p class="text-[11px] text-slateind-500 mt-0.5 mb-2">Seleccione panel aislante, geotextil o fieltro técnico</p>
          <select id="filter-producto" onchange="onFilterChange()" class="w-full text-xs border border-slate-300 rounded-lg px-2.5 py-2 bg-slate-50 text-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-800">
            <option value="ALL">Todas las referencias</option>
          </select>
        </div>

        <div class="kpi-card p-4">
          <label for="filter-turno" class="block text-xs font-bold text-navy-900">Turno</label>
          <p class="text-[11px] text-slateind-500 mt-0.5 mb-2">Segmentación por turno Mañana (M), Tarde (T) o Noche (N)</p>
          <select id="filter-turno" onchange="onFilterChange()" class="w-full text-xs border border-slate-300 rounded-lg px-2.5 py-2 bg-slate-50 text-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-800">
            <option value="ALL">Todos los turnos</option>
            <option value="M">Mañana (M)</option>
            <option value="T">Tarde (T)</option>
            <option value="N">Noche (N)</option>
          </select>
        </div>
      </div>

      <!-- 2 Visuales inferiores -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="panel-box alert-box p-4">
          <div class="mb-3">
            <h2 class="text-sm font-bold text-alert-red">Tasa e Impacto de Merma por Referencia</h2>
            <p class="text-xs text-slateind-500">Columnas: coste económico de merma (€) · Línea: porcentaje de merma sobre producción</p>
          </div>
          <div class="h-80">
            <canvas id="chart-merma-referencia"></canvas>
          </div>
        </div>

        <div class="panel-box alert-box p-4 flex flex-col">
          <div class="mb-2 flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 class="text-sm font-bold text-navy-900">Detalle de Órdenes de Fabricación y Alertas de Visión Artificial en Línea</h2>
              <p class="text-xs text-slateind-500">Producción conforme, merma y avisos automáticos consolidados sin doble conteo</p>
            </div>
            <label class="inline-flex items-center gap-1.5 text-[11px] text-slateind-700 cursor-pointer select-none mt-0.5">
              <input id="only-va-alerts" type="checkbox" onchange="renderTab2Table()" class="rounded border-slate-300 text-alert-orange focus:ring-alert-orange" />
              Solo con alertas de Visión Artificial
            </label>
          </div>

          <div class="table-scroll border border-slate-200 rounded-lg flex-1">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-slate-200 text-[11px] text-slateind-700">
                  <th class="py-2 px-2.5 font-semibold">Fecha</th>
                  <th class="py-2 px-2.5 font-semibold">Orden de Fabricación</th>
                  <th class="py-2 px-2.5 font-semibold">Máquina / Línea</th>
                  <th class="py-2 px-2.5 font-semibold">Referencia</th>
                  <th class="py-2 px-2.5 font-semibold text-right">Producción Conforme (m²)</th>
                  <th class="py-2 px-2.5 font-semibold text-right">Merma (m²)</th>
                  <th class="py-2 px-2.5 font-semibold text-center">Alertas Visión Artificial</th>
                </tr>
              </thead>
              <tbody id="tbody-ordenes" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
          <div id="footer-ordenes" class="mt-2 pt-2 border-t border-slate-200 flex flex-wrap justify-between text-[11px] text-slateind-700 font-medium"></div>
        </div>
      </div>
    </section>

    <!-- =================================================================== -->
    <!-- PESTAÑA 3: 3. Mantenimiento GMAO                                    -->
    <!-- =================================================================== -->
    <section id="tab-3" class="hidden space-y-4">
      <!-- 3 Tarjetas KPI superiores -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="kpi-card p-4">
          <div class="text-xs font-bold text-navy-900">Tiempo Medio Entre Averías (Horas)</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Horas operativas medias antes de una parada no planificada</div>
          <div id="kpi-tiempo-averias" class="text-3xl font-bold text-navy-800 mt-3">--</div>
        </div>
        <div class="kpi-card alert-card p-4">
          <div class="text-xs font-bold text-alert-red">Tiempo Medio de Reparación (Horas)</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Duración media de intervención en averías correctivas</div>
          <div id="kpi-tiempo-reparacion" class="text-3xl font-bold text-alert-red mt-3">--</div>
        </div>
        <div class="kpi-card p-4">
          <div class="text-xs font-bold text-navy-900">% Mantenimiento Preventivo</div>
          <div class="text-[11px] text-slateind-500 mt-0.5">Proporción de trabajos planificados sobre el total GMAO</div>
          <div id="kpi-preventivo-pct" class="text-3xl font-bold text-slateind-700 mt-3">--</div>
        </div>
      </div>

      <!-- 2 Visuales inferiores -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="panel-box alert-box p-4">
          <div class="mb-3">
            <h2 class="text-sm font-bold text-alert-red">Horas de Parada por Causa Raíz</h2>
            <p class="text-xs text-slateind-500">Tiempo total de inactividad de máquina clasificado por motivo técnico en GMAO</p>
          </div>
          <div class="h-80">
            <canvas id="chart-parada-causa"></canvas>
          </div>
        </div>

        <div class="panel-box p-4 flex flex-col">
          <div class="mb-2">
            <h2 class="text-sm font-bold text-navy-900">Registro de Órdenes de Trabajo GMAO (Preventivo vs. Correctivo)</h2>
            <p class="text-xs text-slateind-500">Detalle de intervenciones técnicas, duración de parada y coste de repuestos</p>
          </div>
          <div class="table-scroll border border-slate-200 rounded-lg flex-1">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-slate-200 text-[11px] text-slateind-700">
                  <th class="py-2 px-2.5 font-semibold">Orden de Trabajo</th>
                  <th class="py-2 px-2.5 font-semibold">Máquina / Línea</th>
                  <th class="py-2 px-2.5 font-semibold">Tipo de Mantenimiento</th>
                  <th class="py-2 px-2.5 font-semibold">Causa Raíz</th>
                  <th class="py-2 px-2.5 font-semibold text-right">Horas de Parada</th>
                  <th class="py-2 px-2.5 font-semibold text-right">Coste Repuestos (€)</th>
                </tr>
              </thead>
              <tbody id="tbody-gmao" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
          <div id="footer-gmao" class="mt-2 pt-2 border-t border-slate-200 flex flex-wrap justify-between text-[11px] text-slateind-700 font-medium"></div>
        </div>
      </div>
    </section>

  </div>

  <!-- Datos embebidos desde data/clean_exports/ (0% doble conteo) -->
  <script>
    const DATA = __EMBEDDED_JSON__;

    const fmtPct = (v, dec = 2) => (v * 100).toLocaleString('es-ES', { minimumFractionDigits: dec, maximumFractionDigits: dec }) + '%';
    const fmtNum = (v, dec = 2) => v.toLocaleString('es-ES', { minimumFractionDigits: dec, maximumFractionDigits: dec });
    const fmtEur = (v) => v.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' €';

    let charts = {};
    let currentFilteredOrdenes = [];
    let currentFilteredGmao = [];

    function initFilters() {
      const selMaq = document.getElementById('filter-maquina');
      Object.entries(DATA.maquinas).forEach(([cod, info]) => {
        const opt = document.createElement('option');
        opt.value = cod;
        opt.textContent = `${info.nombre} (${cod})`;
        selMaq.appendChild(opt);
      });

      const selProd = document.getElementById('filter-producto');
      Object.entries(DATA.productos).forEach(([cod, info]) => {
        const opt = document.createElement('option');
        opt.value = cod;
        opt.textContent = `${cod} — ${info.familia}`;
        selProd.appendChild(opt);
      });
    }

    function getFilters() {
      return {
        maquina: document.getElementById('filter-maquina').value,
        producto: document.getElementById('filter-producto').value,
        turno: document.getElementById('filter-turno').value
      };
    }

    function resetFilters() {
      document.getElementById('filter-maquina').value = 'ALL';
      document.getElementById('filter-producto').value = 'ALL';
      document.getElementById('filter-turno').value = 'ALL';
      document.getElementById('only-va-alerts').checked = false;
      onFilterChange();
    }

    function switchTab(tabNum) {
      [1, 2, 3].forEach(n => {
        document.getElementById(`tab-${n}`).classList.toggle('hidden', n !== tabNum);
        document.getElementById(`tab-btn-${n}`).classList.toggle('active', n === tabNum);
      });
      // Forzar redimensionado limpio de Chart.js al cambiar de pestaña
      Object.values(charts).forEach(ch => ch && ch.resize());
    }

    function computeOeeMetrics(rows) {
      let tPlan = 0, tOper = 0, buena = 0, merma = 0, teorica = 0, costeMerma = 0, entregas = 0, alertasVa = 0;
      for (const r of rows) {
        const vel = DATA.maquinas[r[2]].vel;
        tPlan += r[4];
        tOper += r[5];
        buena += r[6];
        merma += r[7];
        teorica += r[5] * vel;
        costeMerma += r[8];
        entregas += r[9];
        alertasVa += r[11];
      }
      const totalProd = buena + merma;
      const disp = tPlan > 0 ? tOper / tPlan : 0;
      const rend = teorica > 0 ? totalProd / teorica : 0;
      const cal = totalProd > 0 ? buena / totalProd : 0;
      const oee = disp * rend * cal;
      const otd = rows.length > 0 ? entregas / rows.length : 0;
      const mermaPct = totalProd > 0 ? merma / totalProd : 0;
      return { tPlan, tOper, buena, merma, totalProd, costeMerma, disp, rend, cal, oee, otd, mermaPct, alertasVa };
    }

    function onFilterChange() {
      const f = getFilters();

      // Banner de filtros activos
      const activeParts = [];
      if (f.maquina !== 'ALL') activeParts.push(`Máquina: ${DATA.maquinas[f.maquina].nombre}`);
      if (f.producto !== 'ALL') activeParts.push(`Referencia: ${f.producto}`);
      if (f.turno !== 'ALL') activeParts.push(`Turno: ${f.turno}`);
      const bar = document.getElementById('active-filters-bar');
      if (activeParts.length > 0) {
        document.getElementById('active-filters-text').textContent = activeParts.join(' · ');
        bar.classList.remove('hidden');
      } else {
        bar.classList.add('hidden');
      }

      currentFilteredOrdenes = DATA.ordenes.filter(r =>
        (f.maquina === 'ALL' || r[2] === f.maquina) &&
        (f.producto === 'ALL' || r[3] === f.producto) &&
        (f.turno === 'ALL' || r[1] === f.turno)
      );

      // GMAO se filtra por Máquina / Línea (igual que el esquema en estrella de Power BI)
      currentFilteredGmao = DATA.gmao.filter(g =>
        (f.maquina === 'ALL' || g[1] === f.maquina)
      );

      renderTab1();
      renderTab2();
      renderTab3();
    }

    function destroyChart(key) {
      if (charts[key]) {
        charts[key].destroy();
        charts[key] = null;
      }
    }

    function renderTab1() {
      const m = computeOeeMetrics(currentFilteredOrdenes);
      document.getElementById('kpi-oee').textContent = fmtPct(m.oee);
      document.getElementById('kpi-disp').textContent = fmtPct(m.disp);
      document.getElementById('kpi-merma-eur').textContent = fmtEur(m.costeMerma);
      document.getElementById('kpi-entregas').textContent = fmtPct(m.otd);

      // 1) Gráfico de líneas: Evolución de Eficiencia Global por Turno
      const monthsSet = new Set(currentFilteredOrdenes.map(r => r[0].slice(0, 7)));
      const months = Array.from(monthsSet).sort();
      const turnos = [
        { code: 'M', label: 'Turno Mañana', color: '#1E3A5F' },
        { code: 'T', label: 'Turno Tarde', color: '#475569' },
        { code: 'N', label: 'Turno Noche', color: '#C2410C' }
      ];

      const datasets = turnos.map(t => ({
        label: t.label,
        data: months.map(ym => {
          const subset = currentFilteredOrdenes.filter(r => r[0].startsWith(ym) && r[1] === t.code);
          return subset.length > 0 ? +(computeOeeMetrics(subset).oee * 100).toFixed(2) : null;
        }),
        borderColor: t.color,
        backgroundColor: t.color,
        borderWidth: 2.5,
        tension: 0.25,
        pointRadius: 3.5
      }));

      destroyChart('eficienciaTurno');
      charts.eficienciaTurno = new Chart(document.getElementById('chart-eficiencia-turno'), {
        type: 'line',
        data: { labels: months, datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } },
            tooltip: { callbacks: { label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(2)}%` } }
          },
          scales: {
            y: {
              suggestedMin: 70,
              suggestedMax: 90,
              ticks: { callback: v => v + '%', font: { size: 11 } },
              grid: { color: '#E2E8F0' }
            },
            x: { grid: { display: false }, ticks: { font: { size: 11 } } }
          }
        }
      });

      // 2) Gráfico de barras horizontales: Producción Conforme por Familia de Producto
      const famMap = {};
      for (const r of currentFilteredOrdenes) {
        const fam = DATA.productos[r[3]].familia;
        famMap[fam] = (famMap[fam] || 0) + r[6];
      }
      const famEntries = Object.entries(famMap).sort((a, b) => b[1] - a[1]);

      destroyChart('prodFamilia');
      charts.prodFamilia = new Chart(document.getElementById('chart-produccion-familia'), {
        type: 'bar',
        data: {
          labels: famEntries.map(e => e[0]),
          datasets: [{
            label: 'Producción Conforme (m²)',
            data: famEntries.map(e => +e[1].toFixed(2)),
            backgroundColor: ['#1E3A5F', '#334155', '#64748B'],
            borderRadius: 6,
            barThickness: 40
          }]
        },
        options: {
          indexAxis: 'y',
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: ctx => `${fmtNum(ctx.parsed.x, 0)} m²` } }
          },
          scales: {
            x: {
              ticks: { callback: v => (v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : (v / 1e3).toFixed(0) + 'k'), font: { size: 11 } },
              grid: { color: '#E2E8F0' }
            },
            y: { grid: { display: false }, ticks: { font: { size: 12, weight: '600' } } }
          }
        }
      });
    }

    function renderTab2() {
      // 1) Gráfico combinado: Tasa e Impacto de Merma por Referencia
      const prodAgg = {};
      for (const r of currentFilteredOrdenes) {
        const p = r[3];
        if (!prodAgg[p]) prodAgg[p] = { buena: 0, merma: 0, coste: 0 };
        prodAgg[p].buena += r[6];
        prodAgg[p].merma += r[7];
        prodAgg[p].coste += r[8];
      }
      const entries = Object.entries(prodAgg).sort((a, b) => b[1].coste - a[1].coste);

      destroyChart('mermaRef');
      charts.mermaRef = new Chart(document.getElementById('chart-merma-referencia'), {
        type: 'bar',
        data: {
          labels: entries.map(e => e[0]),
          datasets: [
            {
              type: 'bar',
              label: 'Impacto de Merma (€)',
              data: entries.map(e => +e[1].coste.toFixed(2)),
              backgroundColor: '#C2410C',
              borderRadius: 5,
              yAxisID: 'y'
            },
            {
              type: 'line',
              label: 'Tasa de Merma (%)',
              data: entries.map(e => {
                const tot = e[1].buena + e[1].merma;
                return tot > 0 ? +((e[1].merma / tot) * 100).toFixed(2) : 0;
              }),
              borderColor: '#DC2626',
              backgroundColor: '#DC2626',
              borderWidth: 2.5,
              pointRadius: 4,
              tension: 0.2,
              yAxisID: 'y1'
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } },
            tooltip: {
              callbacks: {
                label: ctx => ctx.dataset.yAxisID === 'y'
                  ? `Impacto: ${fmtEur(ctx.parsed.y)}`
                  : `Tasa de Merma: ${ctx.parsed.y.toFixed(2)}%`
              }
            }
          },
          scales: {
            y: {
              position: 'left',
              ticks: { callback: v => (v / 1000).toFixed(0) + 'k €', font: { size: 11 } },
              grid: { color: '#E2E8F0' }
            },
            y1: {
              position: 'right',
              suggestedMin: 0,
              suggestedMax: 6,
              ticks: { callback: v => v + '%', font: { size: 11 }, color: '#DC2626' },
              grid: { drawOnChartArea: false }
            },
            x: { grid: { display: false }, ticks: { font: { size: 10 }, maxRotation: 30, minRotation: 20 } }
          }
        }
      });

      renderTab2Table();
    }

    function renderTab2Table() {
      const onlyVa = document.getElementById('only-va-alerts').checked;
      let rows = currentFilteredOrdenes;
      if (onlyVa) rows = rows.filter(r => r[11] > 0);

      // Ordenar por fecha descendente y mostrar hasta 150 filas para rendimiento fluido, con totales exactos al pie
      const sorted = [...rows].sort((a, b) => b[0].localeCompare(a[0]));
      const visible = sorted.slice(0, 150);

      const tbody = document.getElementById('tbody-ordenes');
      tbody.innerHTML = visible.map(r => {
        const badge = r[11] > 0
          ? `<span class="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold bg-red-100 text-alert-red">${r[11]} alerta${r[11] > 1 ? 's' : ''}</span>`
          : `<span class="text-slate-400">0</span>`;
        return `
          <tr class="hover:bg-slate-50">
            <td class="py-1.5 px-2.5 whitespace-nowrap text-slateind-700">${r[0]}</td>
            <td class="py-1.5 px-2.5 whitespace-nowrap font-mono text-[11px] text-navy-900">${r[10]}</td>
            <td class="py-1.5 px-2.5 whitespace-nowrap text-slateind-700">${DATA.maquinas[r[2]].nombre}</td>
            <td class="py-1.5 px-2.5 whitespace-nowrap font-medium text-navy-800">${r[3]}</td>
            <td class="py-1.5 px-2.5 text-right tabular-nums">${fmtNum(r[6], 1)}</td>
            <td class="py-1.5 px-2.5 text-right tabular-nums text-alert-orange font-medium">${fmtNum(r[7], 1)}</td>
            <td class="py-1.5 px-2.5 text-center">${badge}</td>
          </tr>
        `;
      }).join('');

      const m = computeOeeMetrics(rows);
      document.getElementById('footer-ordenes').innerHTML = `
        <span>Mostrando ${visible.length} de ${rows.length.toLocaleString('es-ES')} órdenes (0% doble conteo)</span>
        <span>Conforme: <strong>${fmtNum(m.buena, 0)} m²</strong> · Merma: <strong class="text-alert-orange">${fmtNum(m.merma, 0)} m²</strong> · Alertas Visión: <strong class="text-alert-red">${m.alertasVa}</strong></span>
      `;
    }

    function renderTab3() {
      // KPIs GMAO (horas operativas de órdenes filtradas por máquina)
      const f = getFilters();
      const ordenesMaq = DATA.ordenes.filter(r => f.maquina === 'ALL' || r[2] === f.maquina);
      const horasOper = ordenesMaq.reduce((acc, r) => acc + r[5], 0);

      const corr = currentFilteredGmao.filter(g => g[2] === 'Correctivo');
      const prev = currentFilteredGmao.filter(g => g[2] === 'Preventivo');
      const horasCorr = corr.reduce((acc, g) => acc + g[4], 0);

      const mtbf = corr.length > 0 ? horasOper / corr.length : 0;
      const mttr = corr.length > 0 ? horasCorr / corr.length : 0;
      const prevPct = currentFilteredGmao.length > 0 ? prev.length / currentFilteredGmao.length : 0;

      document.getElementById('kpi-tiempo-averias').textContent = corr.length > 0 ? `${fmtNum(mtbf, 2)} h` : 'Sin averías';
      document.getElementById('kpi-tiempo-reparacion').textContent = corr.length > 0 ? `${fmtNum(mttr, 2)} h` : '0,00 h';
      document.getElementById('kpi-preventivo-pct').textContent = fmtPct(prevPct, 1);

      // Gráfico de columnas: Horas de Parada por Causa Raíz (Top 10)
      const causaMap = {};
      for (const g of currentFilteredGmao) {
        causaMap[g[5]] = (causaMap[g[5]] || 0) + g[4];
      }
      const causaEntries = Object.entries(causaMap).sort((a, b) => b[1] - a[1]).slice(0, 10);

      destroyChart('paradaCausa');
      charts.paradaCausa = new Chart(document.getElementById('chart-parada-causa'), {
        type: 'bar',
        data: {
          labels: causaEntries.map(e => e[0].length > 28 ? e[0].slice(0, 26) + '…' : e[0]),
          datasets: [{
            label: 'Horas de Parada',
            data: causaEntries.map(e => +e[1].toFixed(2)),
            backgroundColor: '#C2410C',
            borderRadius: 5
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title: items => causaEntries[items[0].dataIndex][0],
                label: ctx => `Horas de Parada: ${fmtNum(ctx.parsed.y, 2)} h`
              }
            }
          },
          scales: {
            y: { ticks: { callback: v => v + ' h', font: { size: 11 } }, grid: { color: '#E2E8F0' } },
            x: { grid: { display: false }, ticks: { font: { size: 10 }, maxRotation: 35, minRotation: 25 } }
          }
        }
      });

      // Tabla Registro de Órdenes de Trabajo GMAO
      const sortedGmao = [...currentFilteredGmao].sort((a, b) => b[3].localeCompare(a[3]));
      const tbody = document.getElementById('tbody-gmao');
      tbody.innerHTML = sortedGmao.map(g => {
        const isCorr = g[2] === 'Correctivo';
        const pill = isCorr
          ? `<span class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-orange-100 text-alert-orange">Correctivo</span>`
          : `<span class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-200 text-navy-800">Preventivo</span>`;
        return `
          <tr class="hover:bg-slate-50">
            <td class="py-1.5 px-2.5 whitespace-nowrap font-mono text-[11px] text-navy-900">${g[0]}</td>
            <td class="py-1.5 px-2.5 whitespace-nowrap text-slateind-700">${DATA.maquinas[g[1]].nombre}</td>
            <td class="py-1.5 px-2.5 whitespace-nowrap">${pill}</td>
            <td class="py-1.5 px-2.5 text-slateind-700">${g[5]}</td>
            <td class="py-1.5 px-2.5 text-right tabular-nums font-medium">${fmtNum(g[4], 2)}</td>
            <td class="py-1.5 px-2.5 text-right tabular-nums">${fmtEur(g[6])}</td>
          </tr>
        `;
      }).join('');

      const totHoras = currentFilteredGmao.reduce((a, g) => a + g[4], 0);
      const totRep = currentFilteredGmao.reduce((a, g) => a + g[6], 0);
      document.getElementById('footer-gmao').innerHTML = `
        <span>Total intervenciones: <strong>${currentFilteredGmao.length}</strong> (${prev.length} preventivas · ${corr.length} correctivas)</span>
        <span>Parada total: <strong class="text-alert-orange">${fmtNum(totHoras, 2)} h</strong> · Repuestos: <strong>${fmtEur(totRep)}</strong></span>
      `;
    }

    // Inicialización
    initFilters();
    onFilterChange();
  </script>
</body>
</html>
"""


def main() -> None:
    payload = build_embedded_payload()
    compact_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__EMBEDDED_JSON__", compact_json)

    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(html, encoding="utf-8")

    size_kb = OUTPUT_HTML.stat().st_size / 1024.0
    print(f"Demo web generada con éxito: {OUTPUT_HTML} ({size_kb:.1f} KB)")
    print(
        f"  - Órdenes embebidas: {len(payload['ordenes'])} | "
        f"Órdenes GMAO: {len(payload['gmao'])} | "
        f"Máquinas: {len(payload['maquinas'])} | Productos: {len(payload['productos'])}"
    )


if __name__ == "__main__":
    main()
