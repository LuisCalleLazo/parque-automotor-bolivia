"""Pestaña 1: Panorama histórico, crecimiento interanual y concentración regional."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.services.analytics_service import compute_national_series, compute_regional_series
from src.presentation.dashboard.charts import figures
from src.presentation.dashboard.charts.base import PLOTLY_CONFIG
from src.presentation.dashboard.components.html import render_chart_guide, render_html, section_heading, section_sub

METRIC_OPTIONS: dict[str, str] = {
    "Vehículos registrados (unidades)": "vehiculos",
    "Tasa de motorización (vehículos por 1,000 habitantes)": "tasa_motorizacion",
    "PIB departamental (millones de USD)": "pib_millones_usd",
    "PIB per cápita (USD por habitante)": "pib_per_capita_usd",
}


def render(df_full: pd.DataFrame, df_filtered: pd.DataFrame, start_year: int, end_year: int, show_breaks: bool) -> None:
    section_heading("Trayectoria histórica y dinámica nacional")
    section_sub(
        "Observa cómo evolucionó la cantidad de vehículos año por año, cuándo ocurrieron saltos atípicos "
        "y cuánto concentra el Eje Troncal."
    )

    col_ctrl1, col_ctrl2 = st.columns([2.2, 1])
    metric_label = col_ctrl1.selectbox("Indicador de evolución temporal", options=list(METRIC_OPTIONS), index=0)
    use_log = col_ctrl2.toggle("Usar escala logarítmica en el eje vertical", value=False)

    fig_line = figures.evolution_line(
        df_filtered,
        METRIC_OPTIONS[metric_label],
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

    c_left.plotly_chart(figures.yoy_growth_bars(compute_national_series(df_filtered)), width="stretch", config=PLOTLY_CONFIG)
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

    c_right.plotly_chart(
        figures.regional_area(compute_regional_series(df_full, start_year, end_year)),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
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
