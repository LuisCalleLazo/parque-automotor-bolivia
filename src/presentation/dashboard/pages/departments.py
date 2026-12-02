"""Pestaña 2: Crecimiento compuesto, motorización y relación con PIB per cápita."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.services.analytics_service import compute_cagr_table
from src.presentation.dashboard.charts import figures
from src.presentation.dashboard.charts.base import PLOTLY_CONFIG
from src.presentation.dashboard.components.html import render_chart_guide, section_heading, section_sub


def render(df_filtered: pd.DataFrame, start_year: int, end_year: int) -> None:
    section_heading("Contraste territorial y estructura económica")
    section_sub(
        "No es lo mismo tener muchos autos por tener mucha población que tener muchos autos por persona. "
        "Aquí se separan ambos efectos."
    )

    cagr_df = compute_cagr_table(df_filtered, start_year, end_year)
    c_left, c_right = st.columns(2, gap="medium")

    if end_year > start_year:
        c_left.plotly_chart(figures.cagr_bars(cagr_df, start_year, end_year), width="stretch", config=PLOTLY_CONFIG)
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

    c_right.plotly_chart(figures.motorization_bars(cagr_df, end_year), width="stretch", config=PLOTLY_CONFIG)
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

    section_heading("Ingreso por habitante frente a motorización", margin_top=True)
    snap_year = st.slider(
        "Elige el año que deseas inspeccionar en el mapa de burbujas",
        min_value=start_year,
        max_value=end_year,
        value=end_year,
        key="bubble_year_slider",
    ) if end_year > start_year else end_year
    df_snap = df_filtered.loc[df_filtered["anio"] == snap_year].copy()
    st.plotly_chart(figures.gdp_vs_motorization_bubble(df_snap, snap_year), width="stretch", config=PLOTLY_CONFIG)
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

    section_heading(f"Cuadro resumen por departamento ({start_year}–{end_year})", margin_top=True)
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
            f"PIB ({end_year}, M USD)": st.column_config.NumberColumn(f"PIB ({end_year}, mill. USD)", format="$%,.1f"),
            f"PIB per Cápita ({end_year}, USD)": st.column_config.NumberColumn(format="$%,.0f"),
            "Participación (%)": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )
