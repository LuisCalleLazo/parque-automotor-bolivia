"""Cabecera editorial, barra lateral de filtros y fila de KPIs."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src.application.dto import KpiSummary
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
    """Cabecera editorial del observatorio (metadatos calculados desde los datos)."""
    y0, y1 = int(df["anio"].min()), int(df["anio"].max())
    n_depts = int(df["departamento"].nunique())
    render_html(
        f"""
        <div class="editorial-hero">
            <div class="hero-kicker">Observatorio Estadístico · Bolivia {y0}–{y1}</div>
            <h1>Parque Automotor de Bolivia</h1>
            <p class="hero-subtitle">
                Estudio econométrico y predictivo sobre los nueve departamentos del país, integrando registros
                oficiales del <strong>INE / RUAT</strong> y <strong>CEPALSTAT</strong>. Cada sección incluye
                guías prácticas para que cualquier persona pueda interpretar de forma directa qué significan las
                tendencias, los quiebres históricos y las proyecciones de los modelos.
            </p>
            <div class="hero-meta-bar">
                <span><strong>Cobertura:</strong> {y0}–{y1} ({len(df)} observaciones)</span>
                <span><strong>Ámbito:</strong> {n_depts} departamentos oficiales</span>
                <span><strong>Auditoría:</strong> Conciliación nacional exacta (0.0 veh.)</span>
                <span><strong>Archivo visual:</strong> {n_figures} figuras oficiales en 300 DPI</span>
            </div>
        </div>
        """
    )


def render_sidebar_filters(df: pd.DataFrame) -> DashboardFilters:
    """Barra lateral sobria con los controles esenciales de filtrado."""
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
    return DashboardFilters(list(selected), int(start_year), int(end_year), bool(show_breaks))


def render_kpis(kpi: KpiSummary) -> None:
    """Las 5 tarjetas KPI editoriales del periodo y territorio activos."""
    has_span = kpi.n_years > 0
    s, e = kpi.start_year, kpi.end_year
    cards = [
        (
            f"Parque Automotor ({e})",
            f"{int(round(kpi.vehicles_end)):,}",
            f"{kpi.multiplier:.2f}× respecto a {s}" if has_span else "Corte anual único",
            "",
            "",
        ),
        (
            f"Tasa de Motorización ({e})",
            f"{kpi.motorization_end:.1f}",
            f"{kpi.motorization_end - kpi.motorization_start:+.1f} veh. por 1,000 hab."
            if has_span
            else "veh. por 1,000 hab.",
            "",
            "",
        ),
        (
            f"Crecimiento Anual ({s}–{e})",
            f"{kpi.cagr_pct:.2f}%" if not math.isnan(kpi.cagr_pct) else "N/D",
            f"{int(round(kpi.vehicles_end - kpi.vehicles_start)):+,} vehículos nuevos" if has_span else "Requiere ≥ 2 años",
            "",
            "",
        ),
        (
            f"Concentración Eje Troncal ({e})",
            f"{kpi.eje_share_end_pct:.2f}%",
            f"{kpi.eje_share_end_pct - kpi.eje_share_start_pct:+.2f} pts frente a {s}" if has_span else "Sobre total nacional",
            "accent",
            "warm",
        ),
        (
            f"PIB per Cápita ({e})",
            f"${kpi.gdp_pc_end:,.0f}",
            f"{kpi.gdp_pc_change_pct:+.1f}% USD/hab. vs. {s}" if has_span else "USD por habitante",
            "",
            "",
        ),
    ]
    render_cards_grid(cards, columns=5)
