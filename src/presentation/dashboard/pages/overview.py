"""Pestaña 1: Panorama histórico, crecimiento interanual y concentración regional."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.services import insights_service
from src.application.services.analytics_service import compute_national_series, compute_regional_series
from src.presentation.dashboard.charts import figures
from src.presentation.dashboard.charts.base import PLOTLY_CONFIG
from src.presentation.dashboard.components.html import (
    render_chart_guide,
    render_conclusion,
    section_heading,
    section_sub,
)

METRIC_OPTIONS: dict[str, str] = {
    "Vehículos registrados (unidades)": "vehiculos",
    "Tasa de motorización (vehículos por 1,000 habitantes)": "tasa_motorizacion",
    "PIB departamental (millones de USD)": "pib_millones_usd",
    "PIB per cápita (USD por habitante)": "pib_per_capita_usd",
}


def render(df_full: pd.DataFrame, df_filtered: pd.DataFrame, start_year: int, end_year: int, show_breaks: bool) -> None:
    section_heading("Trayectoria histórica y dinámica nacional", kicker="Panorama")
    section_sub(
        "Observa cómo evolucionó la cantidad de vehículos año por año, cuándo ocurrieron saltos atípicos "
        "y cuánto concentra el Eje Troncal. Las explicaciones bajo cada gráfico se recalculan con tus filtros."
    )

    col_ctrl1, col_ctrl2 = st.columns([2.2, 1])
    metric_label = col_ctrl1.selectbox("Indicador de evolución temporal", options=list(METRIC_OPTIONS), index=0)
    use_log = col_ctrl2.toggle("Usar escala logarítmica en el eje vertical", value=False)
    metric_col = METRIC_OPTIONS[metric_label]

    fig_line = figures.evolution_line(
        df_filtered,
        metric_col,
        metric_label,
        start_year,
        end_year,
        log_scale=use_log,
        show_breaks=show_breaks,
    )
    st.plotly_chart(fig_line, width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Una línea más empinada",
                "indica que ese departamento suma unidades más rápido que los demás en ese tramo.",
            ),
            (
                "Escala logarítmica",
                "evita que los departamentos grandes aplasten a los pequeños: dos líneas paralelas crecen al mismo porcentaje anual, aunque partan de niveles distintos.",
            ),
            (
                "Líneas verticales punteadas",
                "marcan los quiebres históricos (2011, nacionalización de vehículos; 2020, pandemia). Compara la pendiente antes y después de cada una.",
            ),
        ],
        insights=insights_service.evolution_insights(df_filtered, metric_col, metric_label, start_year, end_year),
    )

    national = compute_national_series(df_filtered)
    c_left, c_right = st.columns(2, gap="medium")

    c_left.plotly_chart(figures.yoy_growth_bars(national), width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Barra alta",
                "ese año entraron muchos más vehículos de lo habitual (la barra dorada es 2011, la terracota 2020).",
            ),
            (
                "Barra baja pero positiva",
                "el parque siguió creciendo, solo que más despacio; únicamente una barra negativa significaría menos vehículos que el año anterior.",
            ),
        ],
        insights=insights_service.yoy_insights(national),
        container=c_left,
    )

    c_right.plotly_chart(
        figures.regional_area(regional := compute_regional_series(df_full, start_year, end_year)),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    render_chart_guide(
        [
            (
                "Altura de cada franja",
                "es el número de vehículos de cada bloque; la suma de ambas es el total nacional de ese año.",
            ),
            (
                "Si la proporción entre franjas no cambia",
                "ambos bloques crecen al mismo ritmo, aunque el total se multiplique. Este gráfico usa siempre los 9 departamentos.",
            ),
        ],
        insights=insights_service.regional_insights(regional),
        container=c_right,
    )

    render_conclusion(insights_service.national_conclusion(national, start_year, end_year))
