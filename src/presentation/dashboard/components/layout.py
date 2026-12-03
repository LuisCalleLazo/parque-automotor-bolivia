"""Cabecera editorial, barra lateral de filtros y fila de KPIs."""

from __future__ import annotations

import html
import math
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src.application.dto import KpiSummary
from src.application.services.analytics_service import top_departments
from src.domain.entities.department import EJE_TRONCAL
from src.presentation.dashboard.components.html import render_cards_grid, render_html

PRESET_ALL = "Todo el país (9)"
PRESET_EJE = "Eje Troncal (3)"
PRESET_REST = "Resto del país (6)"
PRESET_FREE = "Selección libre"


@dataclass(frozen=True)
class DashboardFilters:
    departments: list[str]
    start_year: int
    end_year: int
    show_breaks: bool


def render_hero(df: pd.DataFrame, n_figures: int) -> None:
    """Cabecera como letrero verde de carretera: los departamentos con más vehículos, como destinos."""
    y0, y1 = int(df["anio"].min()), int(df["anio"].max())
    n_depts = int(df["departamento"].nunique())
    top, total = top_departments(df, y1, n=3)
    rows = "".join(
        f'<li class="sign-row"><span>{html.escape(name)}</span><span class="sign-value">{value:,.0f}</span></li>'
        for name, value in top
    )
    render_html(
        f"""
        <div class="road-sign">
            <div class="road-sign-inner">
                <div>
                    <h1>Parque automotor de Bolivia</h1>
                    <p class="road-sign-lede">
                        Cuántos vehículos hay en cada departamento entre {y0} y {y1}, cómo se relacionan con la
                        población y la economía, y qué tan bien se pueden anticipar. {n_depts} departamentos,
                        {len(df)} registros oficiales del <strong>INE (RUAT)</strong> y <strong>CEPALSTAT</strong>.
                    </p>
                </div>
                <div>
                    <ul class="sign-rows">
                        {rows}
                        <li class="sign-row total"><span>Bolivia</span><span class="sign-value">{total:,.0f}</span></li>
                    </ul>
                    <div class="sign-caption">Vehículos registrados en {y1}</div>
                </div>
            </div>
        </div>
        """
    )


def render_sidebar_filters(df: pd.DataFrame) -> DashboardFilters:
    """Barra lateral sobria con los controles esenciales de filtrado."""
    render_html(
        """
        <div class="sidebar-title">Filtros</div>
        <div class="sidebar-note">
            Elige departamentos y años. Los indicadores, los gráficos y sus explicaciones se recalculan solos.
        </div>
        """,
        container=st.sidebar,
    )

    all_depts = sorted(df["departamento"].unique().tolist())
    preset = st.sidebar.radio(
        "Bloque territorial",
        options=[PRESET_ALL, PRESET_EJE, PRESET_REST, PRESET_FREE],
        index=0,
    )

    if preset == PRESET_ALL:
        selected = all_depts
        st.sidebar.caption("Incluye los 9 departamentos oficiales.")
    elif preset == PRESET_EJE:
        selected = [d for d in all_depts if d in EJE_TRONCAL]
        st.sidebar.caption("Incluye: Santa Cruz, La Paz y Cochabamba.")
    elif preset == PRESET_REST:
        selected = [d for d in all_depts if d not in EJE_TRONCAL]
        st.sidebar.caption("Incluye: Beni, Chuquisaca, Oruro, Pando, Potosí y Tarija.")
    else:
        selected = st.sidebar.multiselect(
            "Departamentos incluidos",
            options=all_depts,
            default=all_depts,
            placeholder="Elige uno o más departamentos",
        )

    min_year, max_year = int(df["anio"].min()), int(df["anio"].max())
    start_year, end_year = st.sidebar.slider(
        "Horizonte de análisis",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
        step=1,
    )
    show_breaks = st.sidebar.toggle("Destacar quiebres históricos (2011 y 2020)", value=True)

    render_html(
        """
        <div class="sidebar-card">
            <h4>Referencia</h4>
            <strong>Fuentes:</strong> INE Bolivia (RUAT y Población) y CEPALSTAT (PIB).<br>
            <strong>Eje Troncal:</strong> Santa Cruz, La Paz y Cochabamba.<br>
            <strong>Mejor modelo a 1 año:</strong> Regresión Lasso (error medio de solo 2.51%).
        </div>
        """,
        container=st.sidebar,
    )
    return DashboardFilters(list(selected), int(start_year), int(end_year), bool(show_breaks))


def render_kpis(kpi: KpiSummary) -> None:
    """Las 5 tarjetas KPI editoriales del periodo y territorio activos."""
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
            f"{kpi.motorization_end - kpi.motorization_start:+.1f} veh. por 1,000 hab."
            if has_span
            else "veh. por 1,000 hab.",
            "",
            "",
        ),
        (
            f"Crecimiento anual medio {s}–{e}",
            f"{kpi.cagr_pct:.2f}%" if not math.isnan(kpi.cagr_pct) else "N/D",
            f"{int(round(kpi.vehicles_end - kpi.vehicles_start)):+,} vehículos nuevos" if has_span else "Requiere ≥ 2 años",
            "",
            "",
        ),
        (
            f"Peso del Eje Troncal en {e}",
            f"{kpi.eje_share_end_pct:.2f}%",
            f"{kpi.eje_share_end_pct - kpi.eje_share_start_pct:+.2f} pts frente a {s}" if has_span else "Sobre total nacional",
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
    render_cards_grid(cards, columns=5)
