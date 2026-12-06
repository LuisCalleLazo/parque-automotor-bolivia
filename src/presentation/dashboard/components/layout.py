"""Estructura de la interfaz: navegación lateral, barra superior, filtros, tarjetas y directorio."""

from __future__ import annotations

import html
import math
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src.application.dto import KpiSummary
from src.domain.entities.department import EJE_TRONCAL
from src.presentation.dashboard.components.html import render_cards_grid, render_html
from src.presentation.dashboard.components.icons import icon
from src.presentation.dashboard.styles import DEPT_AVATAR

PRESET_ALL = "Todo el país (9)"
PRESET_EJE = "Eje Troncal (3)"
PRESET_REST = "Resto del país (6)"
PRESET_FREE = "Selección libre"
PRESETS = [PRESET_ALL, PRESET_EJE, PRESET_REST, PRESET_FREE]


@dataclass(frozen=True)
class Page:
    key: str
    title: str
    icon: str  # ícono Material de Streamlit
    subtitle: str


PAGES: list[Page] = [
    Page("overview", "Panorama", ":material/monitoring:", "Evolución del parque, crecimiento anual y concentración regional."),
    Page("departments", "Departamentos", ":material/map:", "Comparación entre departamentos: ritmo, motorización, ingreso y correlaciones."),
    Page("models", "Modelos", ":material/model_training:", "Precisión de los modelos, matriz de confusión y simulador del año siguiente."),
    Page("gallery", "Galería", ":material/photo_library:", "Figuras del estudio en alta resolución, con su lectura."),
    Page("data", "Datos", ":material/database:", "Panel limpio, diccionario de variables, fuentes e historial de sincronización."),
]
PAGES_BY_KEY = {p.key: p for p in PAGES}


@dataclass(frozen=True)
class DashboardFilters:
    departments: list[str]
    start_year: int
    end_year: int
    show_breaks: bool


# ---------------------------------------------------------------- Barra lateral
def render_sidebar_nav(df: pd.DataFrame) -> Page:
    """Marca, proyecto y lista de vistas. Devuelve la vista elegida."""
    y0, y1 = int(df["anio"].min()), int(df["anio"].max())
    render_html(
        f"""
        <div class="brand">{icon("car", size=20)}<span>Observatorio vehicular</span></div>
        <div class="project">
            <span class="avatar sm" style="background:#107C10">PA</span>
            <div>
                <div class="project-name">parque-automotor-bolivia</div>
                <div class="project-meta">{len(df)} registros, {y0}–{y1}</div>
            </div>
        </div>
        """,
        container=st.sidebar,
    )
    with st.sidebar.container(key="nav"):
        key = st.radio(
            "Vista",
            options=[p.key for p in PAGES],
            format_func=lambda k: f"{PAGES_BY_KEY[k].icon} {PAGES_BY_KEY[k].title}",
            key="page",
            label_visibility="collapsed",
        )
    return PAGES_BY_KEY[key]


def render_sidebar_reference() -> None:
    render_html(
        """
        <div class="sidebar-section">
            <h4>Referencia</h4>
            <strong>Fuentes:</strong> INE Bolivia (RUAT y población) y CEPALSTAT (PIB).<br>
            <strong>Eje Troncal:</strong> Santa Cruz, La Paz y Cochabamba.
        </div>
        """,
        container=st.sidebar,
    )


# ---------------------------------------------------------------- Encabezado de página
def render_topbar(page: Page, df: pd.DataFrame) -> None:
    y1 = int(df["anio"].max())
    render_html(
        f"""
        <div class="topbar">
            <div class="crumbs">
                <span>Bolivia</span><span class="sep">/</span>
                <span>Parque automotor</span><span class="sep">/</span>
                <span class="current">{html.escape(page.title)}</span>
            </div>
            <div class="topbar-meta">{icon("clock", size=15)}<span>Datos hasta {y1}, INE y CEPALSTAT</span></div>
        </div>
        <div class="page-title">{html.escape(page.title)}</div>
        <div class="page-sub">{html.escape(page.subtitle)}</div>
        """
    )


# ---------------------------------------------------------------- Filtros
# Streamlit descarta el estado de un widget que una ejecución no dibuja. Para que los
# filtros sobrevivan al cambiar de vista (o de territorio), sus widgets se dibujan
# siempre y se ocultan con CSS cuando no aplican (contenedores con clave "*_hidden").
_DEFAULTS_KEY = "_filter_defaults"


def reset_filters() -> None:
    """Vuelve a los valores iniciales asignándolos (borrar la clave no actualiza el navegador)."""
    for key, value in st.session_state.get(_DEFAULTS_KEY, {}).items():
        st.session_state[key] = value


def render_filter_bar(df: pd.DataFrame, *, visible: bool = True) -> DashboardFilters:
    """Barra de filtros horizontal: territorio, departamentos, años y quiebres."""
    all_depts = sorted(df["departamento"].unique().tolist())
    min_year, max_year = int(df["anio"].min()), int(df["anio"].max())
    st.session_state[_DEFAULTS_KEY] = {
        "f_preset": PRESET_ALL,
        "f_depts": all_depts,
        "f_years": (min_year, max_year),
        "f_breaks": True,
    }
    # Valores iniciales por Session State (sin default= en los widgets): así el botón
    # "Restablecer filtros" puede reasignarlos sin advertencias de Streamlit.
    for key, value in st.session_state[_DEFAULTS_KEY].items():
        st.session_state.setdefault(key, value)

    with st.container(key="filterbar" if visible else "filterbar_hidden"):
        c_preset, c_depts, c_years, c_breaks = st.columns([1.1, 2.1, 1.6, 1.4], gap="medium", vertical_alignment="bottom")
        preset = c_preset.selectbox("Territorio", options=PRESETS, key="f_preset")

        free = preset == PRESET_FREE
        with c_depts.container(key="depts_free" if free else "depts_free_hidden"):
            chosen = st.multiselect(
                "Departamentos",
                options=all_depts,
                key="f_depts",
                placeholder="Elige uno o más departamentos",
            )
        if free:
            selected = chosen
        else:
            selected = (
                all_depts
                if preset == PRESET_ALL
                else [d for d in all_depts if (d in EJE_TRONCAL) == (preset == PRESET_EJE)]
            )
            c_depts.markdown(
                f'<div class="filter-caption">{icon("filter", size=15)}{html.escape(", ".join(selected))}</div>',
                unsafe_allow_html=True,
            )

        if max_year > min_year:
            start_year, end_year = c_years.slider(
                "Años", min_value=min_year, max_value=max_year, step=1, key="f_years"
            )
        else:
            start_year = end_year = max_year
        show_breaks = c_breaks.toggle("Quiebres 2011 y 2020", key="f_breaks")

    return DashboardFilters(list(selected), int(start_year), int(end_year), bool(show_breaks))


# ---------------------------------------------------------------- Indicadores
def render_kpis(kpi: KpiSummary) -> None:
    """Cinco tarjetas del periodo y territorio activos."""
    has_span = kpi.n_years > 0
    s, e = kpi.start_year, kpi.end_year
    cards = [
        (
            f"Vehículos en {e}",
            f"{int(round(kpi.vehicles_end)):,}",
            f"{kpi.multiplier:.2f}× respecto a {s}" if has_span else "Corte anual único",
            "",
            "",
        ),
        (
            f"Vehículos por 1,000 hab. en {e}",
            f"{kpi.motorization_end:.1f}",
            f"{kpi.motorization_end - kpi.motorization_start:+.1f} frente a {s}" if has_span else "veh. por 1,000 hab.",
            "",
            "",
        ),
        (
            f"Crecimiento anual medio {s}–{e}",
            f"{kpi.cagr_pct:.2f}%" if not math.isnan(kpi.cagr_pct) else "N/D",
            f"{int(round(kpi.vehicles_end - kpi.vehicles_start)):+,} vehículos" if has_span else "Requiere ≥ 2 años",
            "",
            "",
        ),
        (
            f"Peso del Eje Troncal en {e}",
            f"{kpi.eje_share_end_pct:.2f}%",
            f"{kpi.eje_share_end_pct - kpi.eje_share_start_pct:+.2f} pts frente a {s}" if has_span else "Sobre el total nacional",
            "",
            "",
        ),
        (
            f"PIB por habitante en {e}",
            f"${kpi.gdp_pc_end:,.0f}",
            f"{kpi.gdp_pc_change_pct:+.1f}% frente a {s}" if has_span else "USD por habitante",
            "",
            "",
        ),
    ]
    render_cards_grid(cards, columns=5, icons=["car", "people", "trend", "route", "coins"])


# ---------------------------------------------------------------- Directorio de departamentos
def _initials(name: str) -> str:
    words = name.split()
    return (words[0][0] + words[1][0]).upper() if len(words) > 1 else name[:2].upper()


def _avatar(name: str) -> str:
    color = DEPT_AVATAR.get(name, "#605E5C")
    return f'<span class="avatar" style="background:{color}">{html.escape(_initials(name))}</span>'


def render_department_directory(cagr_df: pd.DataFrame, start_year: int, end_year: int) -> None:
    """Los cuatro departamentos con más vehículos como tarjetas y el resto como lista."""
    if cagr_df.empty:
        return
    v_col, m_col = f"Vehículos ({end_year})", f"Motorización ({end_year})"
    data = cagr_df.sort_values(v_col, ascending=False)
    has_span = end_year > start_year

    def stats(row: pd.Series) -> str:
        cagr = f"{row['CAGR Vehículos (%)']:.2f}%" if has_span and not math.isnan(row["CAGR Vehículos (%)"]) else "—"
        return (
            f'<div class="dir-stat"><b>{int(row[v_col]):,}</b>vehículos</div>'
            f'<div class="dir-stat"><b>{row[m_col]:.0f}</b>por mil hab.</div>'
            f'<div class="dir-stat"><b>{cagr}</b>crec. anual</div>'
        )

    def title(row: pd.Series) -> str:
        name = str(row["Departamento"])
        sub = f'{html.escape(str(row["Región"]))}, {row["Participación (%)"]:.1f}% del parque'
        return f'<div class="dir-title">{_avatar(name)}<div>{html.escape(name)}<span class="dir-sub">{sub}</span></div></div>'

    top, rest = data.head(4), data.iloc[4:]
    cards = "".join(f'<div class="dir-card">{title(r)}<div class="dir-stats">{stats(r)}</div></div>' for _, r in top.iterrows())
    rows = "".join(f'<div class="dir-row">{title(r)}{stats(r)}</div>' for _, r in rest.iterrows())
    render_html(f'<div class="dir-cards">{cards}</div>' + (f'<div class="dir-list">{rows}</div>' if rows else ""))
