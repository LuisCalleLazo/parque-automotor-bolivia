"""Pestaña 2: Crecimiento compuesto, motorización, PIB per cápita y matriz de correlación."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.services import insights_service
from src.application.services.analytics_service import compute_cagr_table
from src.application.services.statistics_service import (
    compute_correlation_matrix,
    correlation_strength,
    is_derived_pair,
)
from src.presentation.dashboard.charts import figures
from src.presentation.dashboard.charts.base import PLOTLY_CONFIG
from src.presentation.dashboard.components.html import render_chart_guide, section_heading, section_sub
from src.presentation.dashboard.components.layout import render_department_directory


def render(df_filtered: pd.DataFrame, start_year: int, end_year: int) -> None:
    cagr_df = compute_cagr_table(df_filtered, start_year, end_year)
    render_department_directory(cagr_df, start_year, end_year)

    section_heading("Contraste territorial y estructura económica", margin_top=True)
    section_sub(
        "No es lo mismo tener muchos autos por tener mucha población que tener muchos autos por persona. "
        "Aquí se separan ambos efectos."
    )

    c_left, c_right = st.columns(2, gap="medium")

    if end_year > start_year:
        c_left.plotly_chart(figures.cagr_bars(cagr_df, start_year, end_year), width="stretch", config=PLOTLY_CONFIG)
        render_chart_guide(
            [
                (
                    "CAGR (tasa de crecimiento anual compuesta)",
                    "es el porcentaje constante que, repetido cada año, lleva del valor inicial al final. Permite comparar departamentos de tamaños muy distintos.",
                ),
                (
                    "Un porcentaje muy alto",
                    "puede deberse a un efecto base: quien parte de muy pocos vehículos se multiplica rápido sin llegar a tener un parque grande.",
                ),
            ],
            insights=insights_service.cagr_insights(cagr_df, start_year, end_year),
            container=c_left,
        )
    else:
        c_left.info("Selecciona un horizonte de al menos dos años en la barra lateral para calcular la CAGR.")

    c_right.plotly_chart(figures.motorization_bars(cagr_df, end_year), width="stretch", config=PLOTLY_CONFIG)
    render_chart_guide(
        [
            (
                "Motorización = vehículos por cada 1,000 habitantes",
                "250 equivale a 1 vehículo por cada 4 personas; 100, a 1 por cada 10.",
            ),
            (
                "Comparar con el ranking de parque total",
                "un departamento pequeño puede estar muy motorizado: aquí se mide la densidad por persona, no el volumen.",
            ),
        ],
        insights=insights_service.motorization_insights(cagr_df, end_year),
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
                "Ejes",
                "más a la derecha = mayor ingreso por persona; más arriba = más vehículos por cada 1,000 habitantes. Si los puntos suben en diagonal, a mayor ingreso, mayor motorización.",
            ),
            (
                "Tamaño de la burbuja",
                "es el parque total; un círculo pequeño muy arriba indica un departamento poco poblado pero muy motorizado.",
            ),
        ],
        insights=insights_service.bubble_insights(df_snap, snap_year),
    )

    _render_correlation(df_filtered, start_year, end_year)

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


PERSPECTIVE_OPTIONS: dict[str, str] = {
    "Niveles": "levels",
    "Dentro de cada departamento": "within",
    "Variaciones anuales (%)": "growth",
}
METHOD_OPTIONS: dict[str, str] = {"Pearson (lineal)": "pearson", "Spearman (por rangos)": "spearman"}
PERSPECTIVE_HELP: dict[str, str] = {
    "levels": "valores tal cual: compara departamentos grandes y pequeños a la vez",
    "within": "a cada valor se le resta el promedio de su departamento: solo queda cómo se mueven juntas en el tiempo",
    "growth": "cambio porcentual de un año al siguiente: elimina la tendencia común",
}


def _render_correlation(df_filtered: pd.DataFrame, start_year: int, end_year: int) -> None:
    section_heading("Matriz de correlación entre variables", margin_top=True)
    section_sub(
        "Mide qué tan juntas se mueven dos variables, de −1 (opuestas) a +1 (idénticas). Azul es una relación positiva, "
        "naranja una negativa y gris ninguna. Los asteriscos indican significancia estadística."
    )

    c1, c2 = st.columns([1.35, 1])
    persp_label = (
        c1.segmented_control("Perspectiva", options=list(PERSPECTIVE_OPTIONS), default="Niveles", key="corr_perspective")
        or "Niveles"
    )
    method_label = (
        c2.segmented_control("Método", options=list(METHOD_OPTIONS), default="Pearson (lineal)", key="corr_method")
        or "Pearson (lineal)"
    )
    perspective, method = PERSPECTIVE_OPTIONS[persp_label], METHOD_OPTIONS[method_label]

    analysis = compute_correlation_matrix(df_filtered, method=method, perspective=perspective)
    if len(analysis.labels) < 2 or not analysis.pairs:
        st.info("No hay suficientes observaciones con los filtros actuales para estimar correlaciones.")
        return

    col_chart, col_side = st.columns([1.45, 1], gap="medium")
    col_chart.plotly_chart(
        figures.correlation_heatmap(
            analysis, f"Correlación de {method_label.split(' ')[0]} en {persp_label.lower()}, {start_year}–{end_year}"
        ),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    render_chart_guide(
        [
            ("Cada celda", "cruza la variable de su fila con la de su columna; se muestra solo la mitad porque la matriz es simétrica."),
            ("r cercano a ±1", "relación muy fuerte; entre ±0.4 y ±0.6 moderada; por debajo de ±0.2 prácticamente nula."),
            ("Asteriscos", "*** p < 0.01, ** p < 0.05, * p < 0.10: cuantos más, menos probable es que la relación sea casualidad."),
            (
                "Correlación no es causalidad",
                "dos variables pueden moverse juntas porque ambas dependen de una tercera (el tamaño del departamento o el paso del tiempo).",
            ),
            ("Esta perspectiva", PERSPECTIVE_HELP[perspective] + "."),
        ],
        insights=insights_service.correlation_insights(analysis),
        container=col_side,
    )

    top = pd.DataFrame(
        [
            {
                "Par de variables": f"{p.var_a} ↔ {p.var_b}",
                "r": p.coefficient,
                "Intensidad": correlation_strength(p.coefficient),
                "p-valor": p.p_value,
                "Tipo": "Aritmética" if is_derived_pair(p.var_a, p.var_b) else "Empírica",
            }
            for p in analysis.pairs[:8]
        ]
    )
    with col_side.expander("Ranking de las relaciones más fuertes", expanded=False):
        st.dataframe(
            top,
            hide_index=True,
            width="stretch",
            column_config={
                "r": st.column_config.ProgressColumn("r", min_value=-1.0, max_value=1.0, format="%+.2f"),
                "p-valor": st.column_config.NumberColumn(format="%.4f"),
            },
        )
