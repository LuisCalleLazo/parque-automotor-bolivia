"""Dashboard interactivo en Streamlit: Parque Automotor de Bolivia (2003–2024).

Ejecutar desde la raíz del proyecto con:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import html
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import (  # noqa: E402
    DEPT_PALETTE,
    EJE_TRONCAL,
    FigureSpec,
    compute_cagr_table,
    compute_national_series,
    format_feature_name,
    format_model_name,
    get_available_figures,
    load_modeling_benchmarks,
    load_panel_data,
)
from src.modeling import evaluate_by_department, extract_linear_coefficients  # noqa: E402

st.set_page_config(
    page_title="Parque Automotor de Bolivia (2003–2024)",
    layout="wide",
    initial_sidebar_state="expanded",
)

PLOTLY_CONFIG: dict[str, object] = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d",
        "autoScale2d",
        "hoverClosestCartesian",
        "hoverCompareCartesian",
        "toggleSpikelines",
    ],
}

COLOR_PRIMARY = "#114B47"
COLOR_SECONDARY = "#2B5B84"
COLOR_ACCENT = "#C2572D"
COLOR_GOLD = "#B88628"
COLOR_INK = "#1A2428"
COLOR_MUTED = "#5A676E"
COLOR_BORDER = "#E4DFD3"
COLOR_GRID = "#EFECE4"


def render_html(raw_html: str, *, container: Any = st) -> None:
    """Renderiza HTML eliminando sangrías y líneas vacías para evitar bloques <pre><code>."""
    compact = "\n".join(line.strip() for line in raw_html.splitlines() if line.strip())
    container.markdown(compact, unsafe_allow_html=True)


def render_chart_guide(rules: list[tuple[str, str]], *, container: Any = st) -> None:
    """Muestra una guía breve y cotidiana debajo de cada gráfico ('Si observas X -> significa Y')."""
    items_html = "".join(
        f"<li><strong>{html.escape(cond)}:</strong> {html.escape(meaning)}</li>"
        for cond, meaning in rules
    )
    render_html(
        f"""
        <div class="chart-guide">
            <div class="chart-guide-title">Cómo leer este gráfico</div>
            <ul class="chart-guide-list">{items_html}</ul>
        </div>
        """,
        container=container,
    )


def render_cards_grid(
    cards: list[tuple[str, str, str, str, str]],
    *,
    columns: int = 5,
    container: Any = st,
) -> None:
    """Renderiza una fila de tarjetas métricas sin truncar títulos ni desbordar HTML."""
    grid_cls = "kpi-grid-4" if columns == 4 else "kpi-grid"
    html_cards = []
    for label, value, delta, card_cls, delta_cls in cards:
        delta_block = (
            f'<div class="kpi-delta {delta_cls}">{html.escape(delta)}</div>'
            if delta
            else ""
        )
        html_cards.append(
            f'<div class="kpi-card {card_cls}">'
            f'<div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{html.escape(value)}</div>'
            f"{delta_block}"
            f"</div>"
        )
    render_html(f'<div class="{grid_cls}">{"".join(html_cards)}</div>', container=container)


def inject_editorial_css() -> None:
    """Inyecta el sistema visual editorial y oculta controles técnicos ajenos al estudio."""
    render_html(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        :root {
            --bg-canvas: #F5F2EB;
            --bg-surface: #FFFFFF;
            --bg-sidebar: #ECE8DE;
            --ink-primary: #1A2428;
            --ink-secondary: #5A676E;
            --brand-primary: #114B47;
            --brand-primary-soft: #E5F0EE;
            --brand-accent: #C2572D;
            --brand-accent-soft: #F9EAE3;
            --brand-gold: #B88628;
            --border-subtle: #E4DFD3;
        }

        /* Ocultar botón Deploy, menú técnico, franja superior y pie genérico */
        .stDeployButton,
        [data-testid="stAppDeployButton"],
        [data-testid="stToolbarActions"],
        [data-testid="stMainMenu"],
        #MainMenu,
        footer,
        [data-testid="stFooter"],
        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"] {
            display: none !important;
            visibility: hidden !important;
        }

        header[data-testid="stHeader"] {
            background: transparent !important;
            height: 2.6rem !important;
        }

        /* Mantener claramente visible el botón de abrir/cerrar panel lateral */
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="stSidebarCollapseButton"] button {
            color: var(--brand-primary) !important;
            background-color: rgba(255, 255, 255, 0.85) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 8px !important;
        }

        /* Tipografía base y lienzo */
        html, body, [class*="css"], .stApp {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            color: var(--ink-primary);
            background-color: var(--bg-canvas);
        }

        .block-container {
            padding-top: 1.1rem !important;
            padding-bottom: 3rem !important;
            max-width: 1380px;
        }

        /* Barra lateral arquitectónica */
        section[data-testid="stSidebar"] {
            background-color: var(--bg-sidebar) !important;
            border-right: 1px solid #DDD7C9 !important;
        }
        section[data-testid="stSidebar"] > div {
            padding-top: 1.3rem;
        }
        /* Evitar que el selector múltiple recorte la última fila de departamentos */
        section[data-testid="stSidebar"] [data-baseweb="select"] > div:first-child {
            max-height: none !important;
        }
        .sidebar-kicker {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: var(--brand-primary);
            margin-bottom: 0.25rem;
        }
        .sidebar-title {
            font-family: 'DM Serif Display', Georgia, serif;
            font-size: 1.38rem;
            color: var(--ink-primary);
            margin: 0 0 0.35rem 0;
            line-height: 1.2;
        }
        .sidebar-note {
            font-size: 0.82rem;
            color: var(--ink-secondary);
            line-height: 1.45;
            margin-bottom: 1rem;
        }
        .sidebar-card {
            background: rgba(255, 255, 255, 0.78);
            border: 1px solid #DDD7C9;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            margin-top: 0.85rem;
            font-size: 0.82rem;
            color: var(--ink-secondary);
            line-height: 1.55;
        }
        .sidebar-card strong {
            color: var(--ink-primary);
        }

        /* Cabecera editorial principal */
        .editorial-hero {
            background:
                radial-gradient(circle at 88% 18%, rgba(194, 87, 45, 0.22) 0%, rgba(194, 87, 45, 0) 42%),
                radial-gradient(circle at 12% 95%, rgba(59, 130, 123, 0.28) 0%, rgba(17, 75, 71, 0) 48%),
                linear-gradient(135deg, #0D3835 0%, #114B47 58%, #165D57 100%);
            color: #F8F6F0;
            padding: 1.8rem 2.15rem 1.5rem 2.15rem;
            border-radius: 16px;
            border-bottom: 3px solid var(--brand-accent);
            box-shadow: 0 10px 28px rgba(17, 75, 71, 0.13);
            margin-bottom: 1.35rem;
        }
        .hero-kicker {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: #E5B9A6;
            margin-bottom: 0.45rem;
        }
        .editorial-hero h1 {
            font-family: 'DM Serif Display', Georgia, serif !important;
            color: #FFFFFF !important;
            font-size: 2.2rem !important;
            font-weight: 400 !important;
            line-height: 1.15 !important;
            margin: 0 0 0.55rem 0 !important;
            letter-spacing: -0.01em;
        }
        .hero-subtitle {
            color: #DCE8E6;
            font-size: 0.95rem;
            line-height: 1.55;
            max-width: 900px;
            margin: 0;
        }
        .hero-meta-bar {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem 1.5rem;
            margin-top: 1.1rem;
            padding-top: 0.85rem;
            border-top: 1px solid rgba(255, 255, 255, 0.15);
            font-size: 0.8rem;
            color: #CDE0DD;
        }
        .hero-meta-bar span strong {
            color: #FFFFFF;
            font-weight: 600;
        }

        /* Cuadrículas de tarjetas KPI */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.85rem;
            margin-bottom: 1.35rem;
        }
        .kpi-grid-4 {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.85rem;
            margin: 0.55rem 0 1.2rem 0;
        }
        @media (max-width: 1180px) {
            .kpi-grid, .kpi-grid-4 {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
        @media (max-width: 640px) {
            .kpi-grid, .kpi-grid-4 {
                grid-template-columns: 1fr;
            }
        }
        .kpi-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-top: 3px solid var(--brand-primary);
            border-radius: 12px;
            padding: 0.95rem 1.05rem 0.9rem 1.05rem;
            box-shadow: 0 2px 10px rgba(26, 36, 40, 0.035);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .kpi-card.accent {
            border-top-color: var(--brand-accent);
        }
        .kpi-label {
            font-size: 0.71rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.055em;
            color: var(--ink-secondary);
            margin-bottom: 0.4rem;
            line-height: 1.35;
        }
        .kpi-value {
            font-size: 1.42rem;
            font-weight: 700;
            color: var(--ink-primary);
            font-variant-numeric: tabular-nums;
            line-height: 1.2;
            margin-bottom: 0.45rem;
            word-break: break-word;
        }
        .kpi-delta {
            align-self: flex-start;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            background: var(--brand-primary-soft);
            color: var(--brand-primary);
            font-variant-numeric: tabular-nums;
        }
        .kpi-delta.warm {
            background: var(--brand-accent-soft);
            color: var(--brand-accent);
        }

        /* Pestañas tipo navegación editorial */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
            background-color: transparent;
            border-bottom: 1px solid var(--border-subtle);
            padding-bottom: 0;
            margin-bottom: 1.2rem;
            flex-wrap: wrap;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: transparent !important;
            border: none !important;
            border-bottom: 2.5px solid transparent !important;
            color: var(--ink-secondary) !important;
            font-weight: 600 !important;
            font-size: 0.9rem !important;
            padding: 0.65rem 1.05rem !important;
            border-radius: 8px 8px 0 0 !important;
        }
        .stTabs [data-baseweb="tab"]:hover {
            color: var(--ink-primary) !important;
            background-color: rgba(17, 75, 71, 0.05) !important;
        }
        .stTabs [aria-selected="true"] {
            color: var(--brand-primary) !important;
            border-bottom: 2.5px solid var(--brand-primary) !important;
            background-color: rgba(255, 255, 255, 0.72) !important;
        }
        .stTabs [data-baseweb="tab-highlight"] {
            background-color: var(--brand-primary) !important;
        }

        /* Encabezados, resúmenes y guías de lectura de gráficos */
        .section-heading {
            font-family: 'DM Serif Display', Georgia, serif;
            font-size: 1.38rem;
            color: var(--ink-primary);
            margin: 0.2rem 0 0.25rem 0;
            font-weight: 400;
        }
        .section-sub {
            font-size: 0.88rem;
            color: var(--ink-secondary);
            margin: 0 0 1rem 0;
            line-height: 1.45;
        }
        .editorial-callout {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-left: 4px solid var(--brand-primary);
            border-radius: 10px;
            padding: 0.95rem 1.2rem;
            margin: 0.5rem 0 1.15rem 0;
            font-size: 0.9rem;
            line-height: 1.55;
            color: var(--ink-primary);
            box-shadow: 0 2px 8px rgba(26, 36, 40, 0.03);
        }
        .editorial-callout.accent {
            border-left-color: var(--brand-accent);
        }
        .chart-guide {
            background: #FAF8F3;
            border: 1px solid var(--border-subtle);
            border-left: 3px solid var(--brand-gold);
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin: -0.35rem 0 1.15rem 0;
        }
        .chart-guide-title {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #8C641B;
            margin-bottom: 0.35rem;
        }
        .chart-guide-list {
            margin: 0;
            padding-left: 1.1rem;
            font-size: 0.84rem;
            color: var(--ink-primary);
            line-height: 1.5;
        }
        .chart-guide-list li {
            margin-bottom: 0.2rem;
        }
        .chart-guide-list li:last-child {
            margin-bottom: 0;
        }

        /* Tarjetas de galería */
        .gallery-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 1.1rem 1.2rem 0.95rem 1.2rem;
            margin-bottom: 0.5rem;
            box-shadow: 0 2px 10px rgba(26, 36, 40, 0.03);
        }
        .phase-badge {
            display: inline-block;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            margin-bottom: 0.5rem;
        }
        .phase-badge.eda {
            background: var(--brand-primary-soft);
            color: var(--brand-primary);
        }
        .phase-badge.mod {
            background: var(--brand-accent-soft);
            color: var(--brand-accent);
        }
        .gallery-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: var(--ink-primary);
            margin: 0 0 0.35rem 0;
            line-height: 1.3;
        }
        .gallery-desc {
            font-size: 0.85rem;
            color: var(--ink-secondary);
            margin: 0 0 0.5rem 0;
            line-height: 1.45;
        }
        .gallery-how {
            font-size: 0.83rem;
            color: var(--ink-primary);
            background: #FAF8F3;
            border-left: 3px solid var(--brand-gold);
            padding: 0.48rem 0.72rem;
            border-radius: 6px;
            margin: 0 0 0.45rem 0;
            line-height: 1.45;
        }
        .gallery-highlight {
            font-size: 0.83rem;
            color: var(--ink-primary);
            background: #F1F7F6;
            border-left: 3px solid var(--brand-primary);
            padding: 0.48rem 0.72rem;
            border-radius: 6px;
            margin: 0;
            line-height: 1.45;
        }

        /* Contenedores de gráficos, tablas e imágenes */
        div[data-testid="stPlotlyChart"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 0.5rem 0.6rem 0.3rem 0.6rem;
            box-shadow: 0 2px 10px rgba(26, 36, 40, 0.03);
            margin-bottom: 0.65rem;
        }
        div[data-testid="stDataFrame"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 2px 8px rgba(26, 36, 40, 0.025);
        }
        div[data-testid="stImage"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 0.55rem;
            box-shadow: 0 2px 8px rgba(26, 36, 40, 0.025);
        }
        .stDownloadButton > button {
            background-color: var(--bg-surface) !important;
            color: var(--brand-primary) !important;
            border: 1px solid #C9D9D6 !important;
            border-radius: 9px !important;
            font-weight: 600 !important;
            font-size: 0.82rem !important;
            padding: 0.42rem 0.95rem !important;
            transition: all 0.15s ease !important;
        }
        .stDownloadButton > button:hover {
            background-color: var(--brand-primary) !important;
            color: #FFFFFF !important;
            border-color: var(--brand-primary) !important;
        }
        </style>
        """
    )


def style_editorial_figure(fig: go.Figure, height: int = 420, *, has_legend: bool = True) -> go.Figure:
    """Aplica estilo editorial unificado y ubica la leyenda abajo para evitar solapamientos."""
    bottom_margin = 88 if has_legend else 42
    fig.update_layout(
        font=dict(
            family="Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, sans-serif",
            color=COLOR_INK,
            size=12,
        ),
        title=dict(
            font=dict(size=15, color=COLOR_INK, family="Plus Jakarta Sans, sans-serif"),
            x=0.01,
            xanchor="left",
            pad=dict(b=12),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        height=height,
        margin=dict(l=32, r=28, t=56, b=bottom_margin),
        hoverlabel=dict(
            bgcolor="#1A2428",
            bordercolor="#1A2428",
            font=dict(color="#FFFFFF", size=12, family="Plus Jakarta Sans, sans-serif"),
        ),
        showlegend=has_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.2,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=11, color=COLOR_MUTED),
            title_text="",
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        linecolor=COLOR_BORDER,
        tickfont=dict(color=COLOR_MUTED, size=11),
        title_font=dict(color=COLOR_MUTED, size=12),
    )
    fig.update_yaxes(
        showgrid=True,
        automargin=True,
        gridcolor=COLOR_GRID,
        gridwidth=1,
        zeroline=False,
        linecolor=COLOR_BORDER,
        tickfont=dict(color=COLOR_MUTED, size=11),
        title_font=dict(color=COLOR_MUTED, size=12),
    )
    return fig


def render_hero() -> None:
    """Renderiza la cabecera editorial del observatorio."""
    render_html(
        """
        <div class="editorial-hero">
            <div class="hero-kicker">Observatorio Estadístico · Bolivia 2003–2024</div>
            <h1>Parque Automotor de Bolivia</h1>
            <p class="hero-subtitle">
                Estudio econométrico y predictivo sobre los nueve departamentos del país, integrando registros
                oficiales del <strong>INE / RUAT</strong> y <strong>CEPALSTAT</strong>. Cada sección incluye
                guías prácticas para que cualquier persona pueda interpretar de forma directa qué significan las
                tendencias, los quiebres históricos y las proyecciones de los modelos.
            </p>
            <div class="hero-meta-bar">
                <span><strong>Cobertura:</strong> 2003–2024 (198 observaciones)</span>
                <span><strong>Ámbito:</strong> 9 departamentos oficiales</span>
                <span><strong>Auditoría:</strong> Conciliación nacional exacta (0.0 veh.)</span>
                <span><strong>Archivo visual:</strong> 14 figuras oficiales en 300 DPI</span>
            </div>
        </div>
        """
    )


def render_sidebar(df: pd.DataFrame) -> tuple[list[str], tuple[int, int], bool]:
    """Construye la barra lateral sobria con los controles esenciales de filtrado."""
    render_html(
        """
        <div class="sidebar-kicker">Panel de Control</div>
        <div class="sidebar-title">Filtros de exploración</div>
        <div class="sidebar-note">
            Ajusta qué departamentos y qué rango de años quieres analizar. Todos los indicadores
            superiores y gráficos interactivos responderán al instante.
        </div>
        """,
        container=st.sidebar,
    )

    all_depts = sorted(df["departamento"].unique().tolist())
    preset = st.sidebar.radio(
        "Bloque territorial",
        options=["Todo el país (9)", "Eje Troncal (3)", "Resto del país (6)", "Selección libre"],
        index=0,
    )

    if preset == "Todo el país (9)":
        selected_depts = all_depts
        st.sidebar.caption("Incluye los 9 departamentos oficiales.")
    elif preset == "Eje Troncal (3)":
        selected_depts = [d for d in all_depts if d in EJE_TRONCAL]
        st.sidebar.caption("Incluye: Santa Cruz, La Paz y Cochabamba.")
    elif preset == "Resto del país (6)":
        selected_depts = [d for d in all_depts if d not in EJE_TRONCAL]
        st.sidebar.caption("Incluye: Beni, Chuquisaca, Oruro, Pando, Potosí y Tarija.")
    else:
        selected_depts = st.sidebar.multiselect(
            "Departamentos incluidos",
            options=all_depts,
            default=all_depts,
            placeholder="Elige uno o más departamentos",
        )

    min_year = int(df["anio"].min())
    max_year = int(df["anio"].max())
    year_range = st.sidebar.slider(
        "Horizonte de análisis",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
        step=1,
    )

    show_breaks = st.sidebar.toggle(
        "Destacar quiebres históricos (2011 y 2020)",
        value=True,
    )

    render_html(
        """
        <div class="sidebar-card">
            <div style="font-size:0.7rem; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; color:#114B47; margin-bottom:0.4rem;">
                Referencia Rápida
            </div>
            <strong>Fuentes:</strong> INE Bolivia (RUAT y Población) y CEPALSTAT (PIB).<br>
            <strong>Eje Troncal:</strong> Santa Cruz, La Paz y Cochabamba.<br>
            <strong>Mejor modelo a 1 año:</strong> Regresión Lasso (error medio de solo 2.51%).
        </div>
        """,
        container=st.sidebar,
    )

    return selected_depts, year_range, show_breaks


def render_kpis(
    df_full: pd.DataFrame,
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
) -> None:
    """Renderiza las 5 tarjetas KPI editoriales del periodo y territorio activos."""
    agg = compute_national_series(df_filtered)
    row_start = agg.loc[agg["anio"] == start_year].iloc[0]
    row_end = agg.loc[agg["anio"] == end_year].iloc[0]

    n_years = end_year - start_year
    v0 = float(row_start["vehiculos"])
    v1 = float(row_end["vehiculos"])
    mult = v1 / v0 if v0 > 0 else np.nan
    cagr = ((v1 / v0) ** (1.0 / n_years) - 1.0) * 100.0 if n_years > 0 and v0 > 0 else np.nan

    mot0 = float(row_start["tasa_motorizacion"])
    mot1 = float(row_end["tasa_motorizacion"])
    mot_diff = mot1 - mot0

    pib_pc0 = float(row_start["pib_per_capita_usd"])
    pib_pc1 = float(row_end["pib_per_capita_usd"])
    pib_pc_pct = ((pib_pc1 / pib_pc0) - 1.0) * 100.0 if pib_pc0 > 0 else 0.0

    nat_end = df_full.loc[df_full["anio"] == end_year]
    eje_share_end = (
        nat_end.loc[nat_end["es_eje_troncal"] == 1, "vehiculos"].sum()
        / nat_end["vehiculos"].sum()
        * 100.0
    )
    nat_start = df_full.loc[df_full["anio"] == start_year]
    eje_share_start = (
        nat_start.loc[nat_start["es_eje_troncal"] == 1, "vehiculos"].sum()
        / nat_start["vehiculos"].sum()
        * 100.0
    )

    cards = [
        (
            f"Parque Automotor ({end_year})",
            f"{int(round(v1)):,}",
            f"{mult:.2f}× respecto a {start_year}" if n_years > 0 else "Corte anual único",
            "",
            "",
        ),
        (
            f"Tasa de Motorización ({end_year})",
            f"{mot1:.1f}",
            f"{mot_diff:+.1f} veh. por 1,000 hab." if n_years > 0 else "veh. por 1,000 hab.",
            "",
            "",
        ),
        (
            f"Crecimiento Anual ({start_year}–{end_year})",
            f"{cagr:.2f}%" if not np.isnan(cagr) else "N/D",
            f"{int(round(v1 - v0)):+,} vehículos nuevos" if n_years > 0 else "Requiere ≥ 2 años",
            "",
            "",
        ),
        (
            f"Concentración Eje Troncal ({end_year})",
            f"{eje_share_end:.2f}%",
            f"{eje_share_end - eje_share_start:+.2f} pts frente a {start_year}" if n_years > 0 else "Sobre total nacional",
            "accent",
            "warm",
        ),
        (
            f"PIB per Cápita ({end_year})",
            f"${pib_pc1:,.0f}",
            f"{pib_pc_pct:+.1f}% USD/hab. vs. {start_year}" if n_years > 0 else "USD por habitante",
            "",
            "",
        ),
    ]
    render_cards_grid(cards, columns=5)


def render_tab_overview(
    df_full: pd.DataFrame,
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
    show_breaks: bool,
) -> None:
    """Pestaña 1: Panorama histórico, crecimiento interanual y concentración regional."""
    render_html('<div class="section-heading">Trayectoria histórica y dinámica nacional</div>')
    render_html(
        '<div class="section-sub">Observa cómo evolucionó la cantidad de vehículos año por año, cuándo ocurrieron saltos atípicos y cuánto concentra el Eje Troncal.</div>'
    )

    col_ctrl1, col_ctrl2 = st.columns([2.2, 1])
    metric_options = {
        "Vehículos registrados (unidades)": "vehiculos",
        "Tasa de motorización (vehículos por 1,000 habitantes)": "tasa_motorizacion",
        "PIB departamental (millones de USD)": "pib_millones_usd",
        "PIB per cápita (USD por habitante)": "pib_per_capita_usd",
    }
    selected_metric_label = col_ctrl1.selectbox(
        "Indicador de evolución temporal",
        options=list(metric_options.keys()),
        index=0,
    )
    metric_col = metric_options[selected_metric_label]
    use_log = col_ctrl2.toggle("Usar escala logarítmica en el eje vertical", value=False)

    fig_line = px.line(
        df_filtered,
        x="anio",
        y=metric_col,
        color="departamento",
        markers=True,
        color_discrete_map=DEPT_PALETTE,
        labels={
            "anio": "Año",
            metric_col: selected_metric_label,
            "departamento": "Departamento",
        },
        title=f"Evolución por departamento · {selected_metric_label} ({start_year}–{end_year})",
    )
    fig_line.update_traces(line=dict(width=2.3), marker=dict(size=5))
    style_editorial_figure(fig_line, height=450, has_legend=True)
    fig_line.update_layout(hovermode="x unified")
    if use_log:
        fig_line.update_yaxes(type="log")

    if show_breaks:
        if start_year <= 2011 <= end_year:
            fig_line.add_vline(
                x=2011,
                line_dash="dash",
                line_color=COLOR_GOLD,
                line_width=1.6,
                annotation_text="2011 · Ley 133 (Nacionalización)",
                annotation_position="top left",
                annotation_font=dict(size=11, color=COLOR_GOLD),
            )
        if start_year <= 2020 <= end_year:
            fig_line.add_vline(
                x=2020,
                line_dash="dot",
                line_color=COLOR_ACCENT,
                line_width=1.6,
                annotation_text="2020 · Pandemia COVID-19",
                annotation_position="top right",
                annotation_font=dict(size=11, color=COLOR_ACCENT),
            )

    st.plotly_chart(fig_line, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Si la línea de un departamento sube más empinada",
                "significa que ese territorio está sumando vehículos (o ingresos) mucho más rápido que los demás; fíjate cómo Santa Cruz cruza y supera a La Paz a partir de 2013.",
            ),
            (
                "Si activas la escala logarítmica arriba a la derecha",
                "evitas que los departamentos grandes aplasten visualmente a los pequeños: dos líneas con la misma inclinación significan que ambos crecen al mismo porcentaje anual.",
            ),
        ]
    )

    c_left, c_right = st.columns(2, gap="medium")

    agg_sel = compute_national_series(df_filtered).dropna(subset=["crecimiento_interanual_pct"])
    bar_colors = [
        COLOR_GOLD if yr == 2011 else (COLOR_ACCENT if yr == 2020 else COLOR_PRIMARY)
        for yr in agg_sel["anio"]
    ]
    max_yoy = float(agg_sel["crecimiento_interanual_pct"].max()) if not agg_sel.empty else 15.0
    min_yoy = min(0.0, float(agg_sel["crecimiento_interanual_pct"].min()) * 1.15) if not agg_sel.empty else 0.0

    fig_yoy = go.Figure(
        go.Bar(
            x=agg_sel["anio"],
            y=agg_sel["crecimiento_interanual_pct"],
            marker=dict(color=bar_colors, line=dict(width=0)),
            text=agg_sel["crecimiento_interanual_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=10, color=COLOR_MUTED),
            hovertemplate="<b>Año %{x}</b><br>Variación interanual: %{y:.2f}%<extra></extra>",
        )
    )
    fig_yoy.update_layout(
        title="Variación interanual del parque automotor (%)",
        xaxis_title="Año",
        yaxis_title="Crecimiento anual (%)",
    )
    style_editorial_figure(fig_yoy, height=395, has_legend=False)
    fig_yoy.update_yaxes(range=[min_yoy, max_yoy * 1.22])
    c_left.plotly_chart(fig_yoy, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Si una barra es muy alta (como el 12.7% en 2011, en dorado)",
                "significa que ese año hubo un salto extraordinario de registros —en 2011 entraron más de 121 mil autos por la nacionalización—.",
            ),
            (
                "Si una barra es más baja (como el 4.8% en 2020, en terracota)",
                "significa que la entrada de vehículos nuevos se frenó, pero mientras sea mayor a 0% el total de autos en las calles siguió aumentando.",
            ),
        ],
        container=c_left,
    )

    df_range_full = df_full.loc[df_full["anio"].between(start_year, end_year)]
    reg_agg = (
        df_range_full.groupby(["anio", "region"], as_index=False)["vehiculos"]
        .sum()
        .sort_values(["anio", "region"])
    )
    fig_area = px.area(
        reg_agg,
        x="anio",
        y="vehiculos",
        color="region",
        color_discrete_map={"Eje Troncal": COLOR_PRIMARY, "Resto del País": "#C9B99B"},
        labels={"anio": "Año", "vehiculos": "Vehículos registrados", "region": ""},
        title="Participación nacional · Eje Troncal frente al Resto del país",
    )
    style_editorial_figure(fig_area, height=395, has_legend=True)
    fig_area.update_layout(hovermode="x unified")
    c_right.plotly_chart(fig_area, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Si el área verde oscura domina casi todo el gráfico",
                "significa que Santa Cruz, La Paz y Cochabamba concentran juntos cerca de 8 de cada 10 vehículos del país.",
            ),
            (
                "Como la proporción entre ambas franjas apenas cambia en 22 años",
                "significa que aunque el resto de Bolivia creció mucho, el peso estructural del eje central sigue intacto (~79.7%).",
            ),
        ],
        container=c_right,
    )

    render_html(
        """
        <div class="editorial-callout">
            <strong>Conclusión general del panorama (2003–2024):</strong>
            Bolivia pasó de <strong>443,888 a 2,583,283 vehículos</strong> (casi 6 veces más en dos décadas).
            Esto se traduce en mayor presión sobre vías, combustibles y transporte urbano, especialmente en el
            Eje Troncal, donde hoy circula aproximadamente <strong>1 vehículo por cada 4 habitantes</strong> en
            Santa Cruz y Cochabamba.
        </div>
        """
    )


def render_tab_departments(
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
) -> None:
    """Pestaña 2: Crecimiento compuesto, motorización y relación con PIB per cápita."""
    render_html('<div class="section-heading">Contraste territorial y estructura económica</div>')
    render_html(
        '<div class="section-sub">No es lo mismo tener muchos autos por tener mucha población que tener muchos autos por persona. Aquí se separan ambos efectos.</div>'
    )

    cagr_df = compute_cagr_table(df_filtered, start_year, end_year)
    c_left, c_right = st.columns(2, gap="medium")

    if end_year > start_year:
        cagr_sorted = cagr_df.sort_values("CAGR Vehículos (%)", ascending=True)
        fig_cagr = px.bar(
            cagr_sorted,
            x="CAGR Vehículos (%)",
            y="Departamento",
            color="Región",
            orientation="h",
            text=cagr_sorted["CAGR Vehículos (%)"].map(lambda v: f"{v:.2f}%"),
            color_discrete_map={"Eje Troncal": COLOR_PRIMARY, "Resto del País": "#C28B5B"},
            title=f"Velocidad de crecimiento anual — CAGR ({start_year}–{end_year})",
        )
        fig_cagr.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
        style_editorial_figure(fig_cagr, height=430, has_legend=True)
        fig_cagr.update_layout(xaxis_title="Crecimiento anual compuesto (%)", yaxis_title="")
        fig_cagr.update_xaxes(range=[0, float(cagr_sorted["CAGR Vehículos (%)"].max()) * 1.22])
        c_left.plotly_chart(fig_cagr, width="stretch", config=PLOTLY_CONFIG)
        render_chart_guide(
            [
                (
                    "Si ves un porcentaje muy alto como Pando (32.5% anual)",
                    "significa que se multiplicó muy rápido porque empezó casi desde cero (solo 28 autos registrados en 2003), no que hoy tenga más vehículos que Santa Cruz.",
                ),
                (
                    "Dentro de los departamentos grandes",
                    "que Santa Cruz ronde el 10% anual sostenido durante 21 años explica por qué pasó a liderar el parque nacional.",
                ),
            ],
            container=c_left,
        )
    else:
        c_left.info("Selecciona un horizonte de al menos dos años en la barra lateral para calcular la CAGR.")

    mot_sorted = cagr_df.sort_values(f"Motorización ({end_year})", ascending=True)
    fig_mot = px.bar(
        mot_sorted,
        x=f"Motorización ({end_year})",
        y="Departamento",
        color="Región",
        orientation="h",
        text=mot_sorted[f"Motorización ({end_year})"].map(lambda v: f"{v:.1f}"),
        color_discrete_map={"Eje Troncal": COLOR_PRIMARY, "Resto del País": COLOR_ACCENT},
        title=f"Tasa de motorización en {end_year} (vehículos por 1,000 hab.)",
    )
    fig_mot.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
    style_editorial_figure(fig_mot, height=430, has_legend=True)
    fig_mot.update_layout(xaxis_title="Vehículos por cada 1,000 habitantes", yaxis_title="")
    fig_mot.update_xaxes(range=[0, float(mot_sorted[f"Motorización ({end_year})"].max()) * 1.2])
    c_right.plotly_chart(fig_mot, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Si un departamento marca 250 vehículos por 1,000 habitantes",
                "significa en términos sencillos que existe 1 vehículo por cada 4 personas (como ocurre en Santa Cruz y Cochabamba en 2024).",
            ),
            (
                "Si Tarija y Oruro aparecen por encima de La Paz",
                "significa que aunque tienen menos autos en total, en proporción a su población cuentan con mayor densidad vehicular por persona.",
            ),
        ],
        container=c_right,
    )

    render_html('<div class="section-heading" style="margin-top:0.4rem;">Ingreso por habitante frente a motorización</div>')
    snap_year = st.slider(
        "Elige el año que deseas inspeccionar en el mapa de burbujas",
        min_value=start_year,
        max_value=end_year,
        value=end_year,
        key="bubble_year_slider",
    )
    df_snap = df_filtered.loc[df_filtered["anio"] == snap_year].copy()
    x_min, x_max = float(df_snap["pib_per_capita_usd"].min()), float(df_snap["pib_per_capita_usd"].max())
    y_min, y_max = float(df_snap["tasa_motorizacion"].min()), float(df_snap["tasa_motorizacion"].max())
    x_pad = max((x_max - x_min) * 0.14, 200.0)
    y_pad = max((y_max - y_min) * 0.18, 20.0)

    fig_bubble = px.scatter(
        df_snap,
        x="pib_per_capita_usd",
        y="tasa_motorizacion",
        size="vehiculos",
        color="region",
        text="departamento",
        size_max=54,
        color_discrete_map={"Eje Troncal": COLOR_PRIMARY, "Resto del País": COLOR_ACCENT},
        hover_data={
            "vehiculos": ":,",
            "poblacion": ":,",
            "pib_millones_usd": ":.1f",
            "pib_per_capita_usd": ":.0f",
            "tasa_motorizacion": ":.1f",
        },
        labels={
            "pib_per_capita_usd": "PIB per cápita (USD por habitante)",
            "tasa_motorizacion": "Tasa de motorización (vehículos / 1,000 hab.)",
            "region": "",
        },
        title=f"PIB per cápita frente a motorización ({snap_year}) · El tamaño del círculo indica el parque total",
    )
    fig_bubble.update_traces(
        textposition="top center",
        cliponaxis=False,
        textfont=dict(size=11, color=COLOR_INK),
        marker=dict(opacity=0.86, line=dict(width=1.3, color="#FFFFFF")),
    )
    style_editorial_figure(fig_bubble, height=440, has_legend=True)
    fig_bubble.update_xaxes(range=[max(0.0, x_min - x_pad), x_max + x_pad])
    fig_bubble.update_yaxes(range=[max(0.0, y_min - y_pad * 0.6), y_max + y_pad])
    st.plotly_chart(fig_bubble, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Más a la derecha significa mayor ingreso económico por persona",
                "y más arriba significa más vehículos por cada 1,000 habitantes. Ver que los puntos suben en diagonal confirma que a mayor ingreso, mayor motorización.",
            ),
            (
                "El tamaño de la burbuja representa cuántos vehículos totales hay",
                "por eso Tarija aparece muy a la derecha y arriba (alto PIB per cápita y alta motorización) pero con un círculo más pequeño que Santa Cruz o La Paz.",
            ),
        ]
    )

    render_html(
        f'<div class="section-heading" style="margin-top:0.4rem;">Cuadro resumen por departamento ({start_year}–{end_year})</div>'
    )
    st.dataframe(
        cagr_df,
        width="stretch",
        hide_index=True,
        column_config={
            f"Vehículos ({start_year})": st.column_config.NumberColumn(format="%,d"),
            f"Vehículos ({end_year})": st.column_config.NumberColumn(format="%,d"),
            "Multiplicador (×)": st.column_config.NumberColumn(format="%.2f×"),
            "CAGR Vehículos (%)": st.column_config.NumberColumn(format="%.2f%%"),
            "CAGR Motorización (%)": st.column_config.NumberColumn(format="%.2f%%"),
            f"Motorización ({end_year})": st.column_config.NumberColumn(format="%.1f"),
            f"Población ({end_year})": st.column_config.NumberColumn(format="%,d"),
            f"PIB ({end_year}, M USD)": st.column_config.NumberColumn(
                f"PIB ({end_year}, mill. USD)", format="$%,.1f"
            ),
            f"PIB per Cápita ({end_year}, USD)": st.column_config.NumberColumn(format="$%,.0f"),
            "Participación (%)": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )


def render_tab_modeling(df_full: pd.DataFrame) -> None:
    """Pestaña 3: Evaluación de modelos en Experimentos A y B y simulador 2025."""
    render_html('<div class="section-heading">Evaluación de modelos predictivos y explicativos</div>')
    render_html(
        """
        <div class="editorial-callout">
            <strong>¿Cómo se pusieron a prueba los modelos?</strong>
            Se les enseñó únicamente la historia entre <strong>2003 y 2020</strong> y luego se les pidió adivinar
            los años <strong>2021 a 2024</strong> sin haberlos visto nunca. El indicador clave es el
            <strong>MAPE (%)</strong>: indica en qué porcentaje se equivoca el modelo en promedio (mientras más cerca
            de <strong>0%</strong>, más exacto es; y el <strong>R²</strong> mientras más cerca de <strong>1.000</strong>, mejor ajuste tiene).
        </div>
        """
    )

    benchmarks = load_modeling_benchmarks()

    exp_choice = st.radio(
        "Elige qué experimento deseas analizar",
        options=[
            "Experimento B — Predictivo a 1 año (usa cuántos autos había el año anterior)",
            "Experimento A — Explicativo estructural (solo usa población, PIB y año, sin año previo)",
        ],
        horizontal=True,
    )
    exp_key = "exp_b" if exp_choice.startswith("Experimento B") else "exp_a"
    exp_bundle = benchmarks[exp_key]
    res = exp_bundle["result"]
    df_test = exp_bundle["test"]

    metrics_raw = res.metrics_table.copy()
    metrics_view = metrics_raw.copy()
    metrics_view["Modelo_ES"] = metrics_view["Modelo"].map(format_model_name)

    best_row = metrics_raw.iloc[0]
    best_name_es = format_model_name(str(best_row["Modelo"]))

    render_cards_grid(
        [
            (
                "Modelo más preciso (menor MAPE)",
                best_name_es,
                "Ganador en prueba 2021–2024",
                "",
                "",
            ),
            (
                "Error porcentual medio (MAPE)",
                f"{best_row['Test_MAPE_pct']:.2f}%",
                f"En validación previa: {best_row['CV_MAPE_pct']:.2f}%",
                "accent",
                "warm",
            ),
            (
                "Ajuste global (R² en prueba)",
                f"{best_row['Test_R2']:.4f}",
                f"R² ajustado: {best_row['Test_R2_Adj']:.4f}",
                "",
                "",
            ),
            (
                "Error absoluto medio (MAE)",
                f"{best_row['Test_MAE']:,.0f} veh.",
                f"RMSE: {best_row['Test_RMSE']:,.0f} veh.",
                "",
                "",
            ),
        ],
        columns=4,
    )

    render_html('<div class="section-heading" style="margin-top:0.4rem;">Tabla comparativa de los 7 modelos (2021–2024)</div>')
    render_html(
        '<div class="section-sub">Ordenados del más preciso al menos preciso según su error porcentual MAPE (%). Nota cómo los modelos con escala logarítmica fallan al final de la tabla (errores mayores al 90%).</div>'
    )
    display_cols = [
        "Modelo_ES",
        "CV_MAPE_pct",
        "Train_R2",
        "Test_R2",
        "Test_R2_Adj",
        "Test_MAE",
        "Test_RMSE",
        "Test_MAPE_pct",
    ]
    st.dataframe(
        metrics_view[display_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "Modelo_ES": st.column_config.TextColumn("Modelo"),
            "CV_MAPE_pct": st.column_config.NumberColumn("MAPE Validación (%)", format="%.2f%%"),
            "Train_R2": st.column_config.NumberColumn("R² Entrenamiento", format="%.3f"),
            "Test_R2": st.column_config.NumberColumn("R² Prueba", format="%.3f"),
            "Test_R2_Adj": st.column_config.NumberColumn("R² Ajustado", format="%.3f"),
            "Test_MAE": st.column_config.NumberColumn("MAE Prueba (veh.)", format="%,.0f"),
            "Test_RMSE": st.column_config.NumberColumn("RMSE Prueba (veh.)", format="%,.0f"),
            "Test_MAPE_pct": st.column_config.NumberColumn("MAPE Prueba (%)", format="%.2f%%"),
        },
    )

    raw_model_names = metrics_raw["Modelo"].tolist()
    label_to_raw = {format_model_name(m): m for m in raw_model_names}
    selected_label = st.selectbox(
        "Selecciona un modelo para ver sus aciertos y errores en detalle",
        options=list(label_to_raw.keys()),
        index=0,
        key=f"model_select_{exp_key}",
    )
    selected_model = label_to_raw[selected_label]

    y_pred_test = res.test_predictions[selected_model]
    pred_df = df_test[["departamento", "anio", "vehiculos"]].copy()
    pred_df["predicho"] = y_pred_test
    dept_err_df = evaluate_by_department(df_test, y_pred_test)

    c_p1, c_p2 = st.columns(2, gap="medium")
    max_val = float(max(pred_df["vehiculos"].max(), pred_df["predicho"].max())) * 1.08
    fig_rvp = px.scatter(
        pred_df,
        x="vehiculos",
        y="predicho",
        color="departamento",
        hover_data={"anio": True, "vehiculos": ":,", "predicho": ":,.0f"},
        color_discrete_map=DEPT_PALETTE,
        labels={
            "vehiculos": "Vehículos reales (2021–2024)",
            "predicho": "Vehículos estimados",
            "departamento": "Departamento",
            "anio": "Año",
        },
        title=f"Real frente a estimado · {selected_label}",
    )
    fig_rvp.update_traces(marker=dict(size=9, opacity=0.88, line=dict(width=1, color="#FFFFFF")))
    fig_rvp.add_shape(
        type="line",
        x0=0,
        y0=0,
        x1=max_val,
        y1=max_val,
        line=dict(color=COLOR_MUTED, dash="dash", width=1.4),
    )
    style_editorial_figure(fig_rvp, height=465, has_legend=True)
    fig_rvp.update_layout(margin=dict(l=36, r=28, t=56, b=118))
    c_p1.plotly_chart(fig_rvp, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "La línea punteada diagonal es la perfección",
                "si un punto cae justo encima de esa línea, el modelo clavó la cantidad exacta de vehículos reales de ese año.",
            ),
            (
                "Si los puntos caen por debajo de la diagonal",
                "significa que el modelo se quedó corto (subestimó); si quedan por encima, exageró la cifra (sobreestimó).",
            ),
        ],
        container=c_p1,
    )

    err_sorted = dept_err_df.sort_values("MAPE_pct", ascending=True)
    fig_err = px.bar(
        err_sorted,
        x="MAPE_pct",
        y="departamento",
        orientation="h",
        text=err_sorted["MAPE_pct"].map(lambda v: f"{v:.2f}%"),
        color="MAPE_pct",
        color_continuous_scale=[[0.0, "#114B47"], [0.55, "#B88628"], [1.0, "#C2572D"]],
        labels={"MAPE_pct": "Error porcentual medio — MAPE (%)", "departamento": ""},
        title=f"Error MAPE (%) por departamento · {selected_label}",
    )
    fig_err.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
    style_editorial_figure(fig_err, height=430, has_legend=False)
    fig_err.update_layout(coloraxis_showscale=False)
    fig_err.update_xaxes(range=[0, max(float(err_sorted["MAPE_pct"].max()) * 1.24, 1.0)])
    c_p2.plotly_chart(fig_err, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Mientras más corta y verde sea la barra, mejor",
                "por ejemplo, un 0.42% en Santa Cruz significa que el modelo se equivoca por menos de 5 autos por cada 1,000 reales.",
            ),
            (
                "Si una barra pasa del 20% o 30% (en tono terracota)",
                "significa que ese modelo tiene dificultades para ajustarse a la escala particular de ese departamento.",
            ),
        ],
        container=c_p2,
    )

    if selected_model in {"OLS", "Ridge", "Lasso"}:
        with st.expander(f"Ver qué variables pesan más dentro de {selected_label} (coeficientes estandarizados)"):
            coef_df = extract_linear_coefficients(res.fitted_models[selected_model]).copy()
            coef_df["variable_es"] = coef_df["variable"].map(format_feature_name)
            top_coef = coef_df.head(12).sort_values("coeficiente")
            fig_coef = px.bar(
                top_coef,
                x="coeficiente",
                y="variable_es",
                orientation="h",
                color="coeficiente",
                color_continuous_scale=[[0.0, COLOR_ACCENT], [0.5, "#E8E3D9"], [1.0, COLOR_PRIMARY]],
                color_continuous_midpoint=0,
                labels={"coeficiente": "Impacto relativo (coeficiente estandarizado)", "variable_es": ""},
                title=f"Factores con mayor peso en la fórmula · {selected_label}",
            )
            style_editorial_figure(fig_coef, height=370, has_legend=False)
            fig_coef.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig_coef, width="stretch", config=PLOTLY_CONFIG)
            render_chart_guide(
                [
                    (
                        "Si la barra va hacia la derecha (verde, positiva)",
                        "significa que cuando ese factor sube (por ejemplo el PIB o el parque previo), la cantidad de vehículos estimados sube.",
                    ),
                    (
                        "Si la barra va hacia la izquierda (terracota, negativa) o vale 0",
                        "significa que ajusta el nivel base hacia abajo, o bien que el modelo Lasso la puso en 0 por ser innecesaria.",
                    ),
                ]
            )

    st.divider()
    render_html('<div class="section-heading">Simulador práctico de proyección para 2025</div>')
    render_html(
        '<div class="section-sub">Mueve los controles para ensayar qué pasaría con el parque automotor de un departamento en 2025 según cuánto crezcan su economía (PIB) y su población.</div>'
    )

    sim_c1, sim_c2, sim_c3 = st.columns(3, gap="medium")
    all_depts = sorted(df_full["departamento"].unique().tolist())
    sim_dept = sim_c1.selectbox(
        "Departamento a simular",
        options=all_depts,
        index=all_depts.index("Santa Cruz"),
    )
    pib_growth = sim_c2.slider(
        "Cambio supuesto del PIB en 2025 (%)",
        min_value=-10.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
    )
    pop_growth = sim_c3.slider(
        "Cambio supuesto de población en 2025 (%)",
        min_value=0.0,
        max_value=5.0,
        value=1.5,
        step=0.1,
    )

    base_2024 = df_full.loc[(df_full["departamento"] == sim_dept) & (df_full["anio"] == 2024)].iloc[0]
    sim_pob = float(base_2024["poblacion"]) * (1.0 + pop_growth / 100.0)
    sim_pib = float(base_2024["pib_miles_usd"]) * (1.0 + pib_growth / 100.0)
    sim_lag1 = float(base_2024["vehiculos"])

    input_b = pd.DataFrame(
        [
            {
                "vehiculos_lag1": sim_lag1,
                "poblacion": sim_pob,
                "pib_miles_usd": sim_pib,
                "anio": 2025,
                "evento_nacionalizacion_2011": 0,
                "evento_pandemia_2020": 0,
                "departamento": sim_dept,
            }
        ]
    )
    input_a = input_b.drop(columns=["vehiculos_lag1"])

    best_b_name = benchmarks["exp_b"]["result"].best_model_name
    best_a_name = benchmarks["exp_a"]["result"].best_model_name
    pred_2025_b = float(
        np.clip(benchmarks["exp_b"]["result"].fitted_models[best_b_name].predict(input_b)[0], 1.0, None)
    )
    pred_2025_a = float(
        np.clip(benchmarks["exp_a"]["result"].fitted_models[best_a_name].predict(input_a)[0], 1.0, None)
    )

    delta_veh_b = pred_2025_b - sim_lag1
    delta_pct_b = (delta_veh_b / sim_lag1) * 100.0
    sim_mot_2025 = (pred_2025_b / sim_pob) * 1000.0

    render_cards_grid(
        [
            (
                f"Cierre real 2024 · {sim_dept}",
                f"{int(round(sim_lag1)):,} veh.",
                f"Motorización 2024: {float(base_2024['tasa_motorizacion']):.1f} / 1,000 hab.",
                "",
                "",
            ),
            (
                f"Proyección 2025 · {format_model_name(best_b_name)}",
                f"{int(round(pred_2025_b)):,} veh.",
                f"{delta_veh_b:+,.0f} veh. ({delta_pct_b:+.2f}% vs. 2024)",
                "",
                "",
            ),
            (
                "Motorización proyectada 2025",
                f"{sim_mot_2025:.1f}",
                f"{sim_mot_2025 - float(base_2024['tasa_motorizacion']):+.1f} veh. por 1,000 hab.",
                "",
                "",
            ),
            (
                f"Comparación sin año previo · {format_model_name(best_a_name)}",
                f"{int(round(pred_2025_a)):,} veh.",
                "Modelo estructural de árboles (acotado a 2020)",
                "accent",
                "warm",
            ),
        ],
        columns=4,
    )
    render_chart_guide(
        [
            (
                "¿Cuál cifra debo tomar como pronóstico principal para 2025?",
                f"La segunda tarjeta ({format_model_name(best_b_name)}), porque parte del parque real de 2024 y demostró apenas 2.51% de error en prueba.",
            ),
            (
                "¿Por qué la cuarta tarjeta (XGBoost) da un número menor en departamentos grandes?",
                "Porque los modelos basados en árboles no extrapolan tendencias nuevas más allá del máximo que vieron al entrenarse (año 2020); se incluye justamente para ilustrar en vivo ese hallazgo clave del estudio.",
            ),
        ]
    )


def render_figure_card(fig_spec: FigureSpec) -> None:
    """Renderiza una tarjeta curada de la galería oficial con guía clara y descarga 300 DPI."""
    badge_cls = "eda" if fig_spec.category == "EDA y Diagnóstico" else "mod"
    render_html(
        f"""
        <div class="gallery-card">
            <span class="phase-badge {badge_cls}">{html.escape(fig_spec.phase)} · {html.escape(fig_spec.category)}</span>
            <div class="gallery-title">{html.escape(fig_spec.title)}</div>
            <p class="gallery-desc">{html.escape(fig_spec.description)}</p>
            <p class="gallery-how"><strong>Cómo leerlo:</strong> {html.escape(fig_spec.how_to_read)}</p>
            <p class="gallery-highlight"><strong>Qué significa en Bolivia:</strong> {html.escape(fig_spec.highlight)}</p>
        </div>
        """
    )
    st.image(str(fig_spec.path), width="stretch")

    img_bytes = fig_spec.path.read_bytes()
    st.download_button(
        label="Descargar en alta resolución (PNG · 300 DPI)",
        data=img_bytes,
        file_name=fig_spec.filename,
        mime="image/png",
        key=f"dl_{fig_spec.filename}",
    )
    render_html("<div style='margin-bottom: 1.35rem;'></div>")


def render_tab_gallery() -> None:
    """Pestaña 4: Galería curada con los 14 gráficos oficiales generados por el proyecto."""
    figures = get_available_figures()
    eda_count = sum(1 for f in figures if f.category == "EDA y Diagnóstico")
    mod_count = sum(1 for f in figures if f.category == "Modelado e Interpretabilidad")

    render_html('<div class="section-heading">Galería oficial de visualizaciones del estudio</div>')
    render_html(
        f"""
        <div class="editorial-callout accent">
            <strong>Colección completa ({len(figures)} gráficos en 300 DPI):</strong>
            Reúne las <strong>{eda_count} figuras de Análisis Exploratorio</strong> y las
            <strong>{mod_count} figuras de Modelado e Interpretabilidad</strong> generadas en los notebooks.
            Cada tarjeta explica en palabras sencillas <strong>cómo leer el gráfico</strong> y <strong>qué significa el hallazgo</strong>.
        </div>
        """
    )

    f_col1, f_col2, f_col3 = st.columns([2.1, 1.9, 1.3], gap="medium")
    cat_filter = f_col1.radio(
        "Filtrar por etapa",
        options=[
            f"Todos ({len(figures)})",
            f"EDA y Diagnóstico ({eda_count})",
            f"Modelado e Interpretabilidad ({mod_count})",
        ],
        horizontal=True,
    )
    search_q = f_col2.text_input(
        "Buscar por tema o palabra clave",
        placeholder="Ej. VIF, SHAP, CAGR, 2011, residuos...",
    )
    layout_mode = f_col3.radio(
        "Tamaño de vista",
        options=["2 columnas", "1 columna (ampliada)"],
        horizontal=True,
    )

    filtered_figs = figures
    if cat_filter.startswith("EDA"):
        filtered_figs = [f for f in filtered_figs if f.category == "EDA y Diagnóstico"]
    elif cat_filter.startswith("Modelado"):
        filtered_figs = [f for f in filtered_figs if f.category == "Modelado e Interpretabilidad"]

    if search_q.strip():
        q = search_q.strip().lower()
        filtered_figs = [
            f
            for f in filtered_figs
            if q in f.title.lower()
            or q in f.description.lower()
            or q in f.how_to_read.lower()
            or q in f.highlight.lower()
            or q in f.filename.lower()
        ]

    if not filtered_figs:
        st.warning("No se encontraron gráficos que coincidan con el criterio de búsqueda.")
        return

    st.caption(f"Mostrando {len(filtered_figs)} de {len(figures)} figuras oficiales.")

    if layout_mode.startswith("1 columna"):
        for fig_spec in filtered_figs:
            render_figure_card(fig_spec)
    else:
        for idx in range(0, len(filtered_figs), 2):
            cols = st.columns(2, gap="large")
            with cols[0]:
                render_figure_card(filtered_figs[idx])
            if idx + 1 < len(filtered_figs):
                with cols[1]:
                    render_figure_card(filtered_figs[idx + 1])


def render_tab_data_explorer(df_full: pd.DataFrame, df_filtered: pd.DataFrame) -> None:
    """Pestaña 5: Explorador del panel procesado, descargas y trazabilidad metodológica."""
    render_html('<div class="section-heading">Base de datos limpia y guía de columnas</div>')
    render_html(
        f'<div class="section-sub">Mostrando {len(df_filtered)} registros activos ({df_filtered["departamento"].nunique()} departamentos, {int(df_filtered["anio"].min())}–{int(df_filtered["anio"].max())}). Puedes ordenar cualquier columna haciendo clic en su encabezado.</div>'
    )

    cols_to_show = [
        "departamento",
        "anio",
        "vehiculos",
        "poblacion",
        "pib_miles_usd",
        "tasa_motorizacion",
        "vehiculos_lag1",
        "pib_per_capita_usd",
        "evento_nacionalizacion_2011",
        "evento_pandemia_2020",
        "es_eje_troncal",
    ]
    st.dataframe(
        df_filtered[cols_to_show],
        width="stretch",
        hide_index=True,
        placeholder="—",
        column_config={
            "departamento": st.column_config.TextColumn("Departamento"),
            "anio": st.column_config.NumberColumn("Año", format="%d"),
            "vehiculos": st.column_config.NumberColumn("Vehículos", format="%,d"),
            "poblacion": st.column_config.NumberColumn("Población", format="%,d"),
            "pib_miles_usd": st.column_config.NumberColumn("PIB (Miles USD)", format="%,.1f"),
            "tasa_motorizacion": st.column_config.NumberColumn("Motorización (/1,000 hab.)", format="%.2f"),
            "vehiculos_lag1": st.column_config.NumberColumn("Vehículos año previo", format="%,.0f"),
            "pib_per_capita_usd": st.column_config.NumberColumn("PIB per cápita (USD)", format="$%,.1f"),
            "evento_nacionalizacion_2011": st.column_config.NumberColumn("Evento 2011", format="%d"),
            "evento_pandemia_2020": st.column_config.NumberColumn("Evento 2020", format="%d"),
            "es_eje_troncal": st.column_config.NumberColumn("Eje Troncal", format="%d"),
        },
    )

    d_col1, d_col2, _ = st.columns([1.8, 1.8, 2.0], gap="medium")
    d_col1.download_button(
        label="Descargar vista filtrada (CSV)",
        data=df_filtered[cols_to_show].to_csv(index=False).encode("utf-8"),
        file_name="panel_parque_automotor_filtrado.csv",
        mime="text/csv",
        width="stretch",
    )
    d_col2.download_button(
        label="Descargar panel completo (CSV)",
        data=df_full[cols_to_show].to_csv(index=False).encode("utf-8"),
        file_name="panel_parque_automotor.csv",
        mime="text/csv",
        width="stretch",
    )

    st.divider()
    render_html('<div class="section-heading">Fuentes oficiales y auditoría</div>')
    st.markdown(
        """
        | Archivo fuente (`data/raw/`) | Institución | Cobertura cruda | Rol en el estudio |
        | :--- | :--- | :---: | :--- |
        | `ine_parque_automotor.xlsx` | INE / RUAT (`PA_dep_serv`) | 2003–2025 | Variable objetivo ($Y$: vehículos totales) |
        | `ine_poblacion_depto.xlsx` | INE Rev. 2014 (`Hoja1`) | 2000–2025 | Predictor demográfico ($X_1$: habitantes) |
        | `cepalstat_pib_depto.xlsx` | CEPALSTAT / INE (`datos`) | 2000–2024 | Predictor económico ($X_2$: miles de USD) |

        * **Intersección exacta:** 2003–2024 (22 años × 9 departamentos = **198 observaciones**).
        * **Conciliación verificada:** Diferencia máxima de **0.0 vehículos** entre la suma de los 9 departamentos y el `TOTAL` nacional del INE en todos los años.
        """
    )

    st.divider()
    render_html('<div class="section-heading">Qué significa cada columna</div>')
    st.markdown(
        """
        * **`vehiculos`**: Total de vehículos registrados en circulación en ese departamento y año.
        * **`poblacion`**: Habitantes proyectados del departamento según el INE.
        * **`pib_miles_usd`**: Valor de todo lo producido por la economía departamental (en miles de dólares corrientes).
        * **`tasa_motorizacion`**: Cuántos vehículos existen por cada 1,000 habitantes.
        * **`pib_per_capita_usd`**: Producción económica anual dividida por habitante (en dólares).
        * **`vehiculos_lag1`**: Cuántos vehículos tenía ese mismo departamento el año anterior (en 2003 aparece como `—` porque es el primer año de la serie).
        * **`evento_nacionalizacion_2011` / `evento_pandemia_2020` / `es_eje_troncal`**: Valen `1` cuando aplica la condición y `0` cuando no aplica.
        """
    )


def main() -> None:
    """Punto de entrada principal de la aplicación Streamlit."""
    inject_editorial_css()
    render_hero()

    df_full = load_panel_data()
    selected_depts, (start_year, end_year), show_breaks = render_sidebar(df_full)

    if not selected_depts:
        st.warning("Selecciona al menos un departamento en el panel lateral para visualizar los resultados.")
        return

    df_filtered = df_full.loc[
        df_full["departamento"].isin(selected_depts)
        & df_full["anio"].between(start_year, end_year)
    ].copy()

    render_kpis(df_full, df_filtered, start_year, end_year)

    tab_overview, tab_depts, tab_models, tab_gallery, tab_data = st.tabs(
        [
            "Panorama y Evolución",
            "Análisis Departamental",
            "Modelado y Simulador",
            "Galería del Proyecto (14)",
            "Datos y Metodología",
        ]
    )

    with tab_overview:
        render_tab_overview(df_full, df_filtered, start_year, end_year, show_breaks)

    with tab_depts:
        render_tab_departments(df_filtered, start_year, end_year)

    with tab_models:
        render_tab_modeling(df_full)

    with tab_gallery:
        render_tab_gallery()

    with tab_data:
        render_tab_data_explorer(df_full, df_filtered)


if __name__ == "__main__":
    main()
