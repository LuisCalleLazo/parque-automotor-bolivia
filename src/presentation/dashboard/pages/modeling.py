"""Pestaña 3: Evaluación de modelos (Experimentos A y B) y simulador de proyección."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.dto import ModelingBenchmarks
from src.application.services.modeling_service import ModelingService
from src.presentation.dashboard.charts import figures
from src.presentation.dashboard.charts.base import PLOTLY_CONFIG
from src.presentation.dashboard.components.html import (
    render_cards_grid,
    render_chart_guide,
    render_html,
    section_heading,
    section_sub,
)
from src.presentation.dashboard.labels import format_feature_name, format_model_name

EXP_B_LABEL = "Experimento B — Predictivo a 1 año (usa cuántos autos había el año anterior)"
EXP_A_LABEL = "Experimento A — Explicativo estructural (solo usa población, PIB y año, sin año previo)"


def render(df_full: pd.DataFrame, benchmarks: ModelingBenchmarks, service: ModelingService) -> None:
    train_y0, train_y1 = benchmarks.exp_a.train_year_range
    test_y0, test_y1 = benchmarks.exp_a.test_year_range
    test_label = f"{test_y0}–{test_y1}"

    section_heading("Evaluación de modelos predictivos y explicativos")
    render_html(
        f"""
        <div class="editorial-callout">
            <strong>¿Cómo se pusieron a prueba los modelos?</strong>
            Se les enseñó únicamente la historia entre <strong>{train_y0} y {train_y1}</strong> y luego se les pidió adivinar
            los años <strong>{test_y0} a {test_y1}</strong> sin haberlos visto nunca. El indicador clave es el
            <strong>MAPE (%)</strong>: indica en qué porcentaje se equivoca el modelo en promedio (mientras más cerca
            de <strong>0%</strong>, más exacto es; y el <strong>R²</strong> mientras más cerca de <strong>1.000</strong>, mejor ajuste tiene).
        </div>
        """
    )

    exp_choice = st.radio("Elige qué experimento deseas analizar", options=[EXP_B_LABEL, EXP_A_LABEL], horizontal=True)
    exp_key = "exp_b" if exp_choice == EXP_B_LABEL else "exp_a"
    bundle = benchmarks.get(exp_key)
    res = bundle.result

    metrics_raw = res.metrics_table.copy()
    metrics_view = metrics_raw.copy()
    metrics_view["Modelo_ES"] = metrics_view["Modelo"].map(format_model_name)
    best_row = metrics_raw.iloc[0]

    render_cards_grid(
        [
            ("Modelo más preciso (menor MAPE)", format_model_name(str(best_row["Modelo"])), f"Ganador en prueba {test_label}", "", ""),
            (
                "Error porcentual medio (MAPE)",
                f"{best_row['Test_MAPE_pct']:.2f}%",
                f"En validación previa: {best_row['CV_MAPE_pct']:.2f}%",
                "accent",
                "warm",
            ),
            ("Ajuste global (R² en prueba)", f"{best_row['Test_R2']:.4f}", f"R² ajustado: {best_row['Test_R2_Adj']:.4f}", "", ""),
            ("Error absoluto medio (MAE)", f"{best_row['Test_MAE']:,.0f} veh.", f"RMSE: {best_row['Test_RMSE']:,.0f} veh.", "", ""),
        ],
        columns=4,
    )

    section_heading(f"Tabla comparativa de los {len(metrics_view)} modelos ({test_label})", margin_top=True)
    section_sub(
        "Ordenados del más preciso al menos preciso según su error porcentual MAPE (%). Nota cómo los modelos "
        "con escala logarítmica fallan al final de la tabla (errores mayores al 90%)."
    )
    st.dataframe(
        metrics_view[
            ["Modelo_ES", "CV_MAPE_pct", "Train_R2", "Test_R2", "Test_R2_Adj", "Test_MAE", "Test_RMSE", "Test_MAPE_pct"]
        ],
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

    label_to_raw = {format_model_name(m): m for m in metrics_raw["Modelo"].tolist()}
    selected_label = st.selectbox(
        "Selecciona un modelo para ver sus aciertos y errores en detalle",
        options=list(label_to_raw),
        index=0,
        key=f"model_select_{exp_key}",
    )
    selected_model = label_to_raw[selected_label]

    c_p1, c_p2 = st.columns(2, gap="medium")
    c_p1.plotly_chart(
        figures.real_vs_predicted(service.predictions_frame(bundle, selected_model), selected_label, test_label),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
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

    c_p2.plotly_chart(
        figures.department_error_bars(service.errors_by_department(bundle, selected_model), selected_label),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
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

    coef_df = service.linear_coefficients(bundle, selected_model)
    if coef_df is not None:
        with st.expander(f"Ver qué variables pesan más dentro de {selected_label} (coeficientes estandarizados)"):
            coef_df = coef_df.copy()
            coef_df["variable_es"] = coef_df["variable"].map(format_feature_name)
            top_coef = coef_df.head(12).sort_values("coeficiente")
            st.plotly_chart(figures.coefficient_bars(top_coef, selected_label), width="stretch", config=PLOTLY_CONFIG)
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

    _render_simulator(df_full, benchmarks, service)


def _render_simulator(df_full: pd.DataFrame, benchmarks: ModelingBenchmarks, service: ModelingService) -> None:
    base_year = int(df_full["anio"].max())
    target_year = base_year + 1

    st.divider()
    section_heading(f"Simulador práctico de proyección para {target_year}")
    section_sub(
        f"Mueve los controles para ensayar qué pasaría con el parque automotor de un departamento en {target_year} "
        "según cuánto crezcan su economía (PIB) y su población."
    )

    sim_c1, sim_c2, sim_c3 = st.columns(3, gap="medium")
    all_depts = sorted(df_full["departamento"].unique().tolist())
    sim_dept = sim_c1.selectbox(
        "Departamento a simular",
        options=all_depts,
        index=all_depts.index("Santa Cruz") if "Santa Cruz" in all_depts else 0,
    )
    pib_growth = sim_c2.slider(f"Cambio supuesto del PIB en {target_year} (%)", min_value=-10.0, max_value=15.0, value=3.0, step=0.5)
    pop_growth = sim_c3.slider(f"Cambio supuesto de población en {target_year} (%)", min_value=0.0, max_value=5.0, value=1.5, step=0.1)

    proj = service.simulate_projection(
        benchmarks, df_full, department=sim_dept, gdp_growth_pct=pib_growth, population_growth_pct=pop_growth
    )

    render_cards_grid(
        [
            (
                f"Cierre real {proj.base_year} · {sim_dept}",
                f"{int(round(proj.base_vehicles)):,} veh.",
                f"Motorización {proj.base_year}: {proj.base_motorization:.1f} / 1,000 hab.",
                "",
                "",
            ),
            (
                f"Proyección {proj.target_year} · {format_model_name(proj.predictive_model)}",
                f"{int(round(proj.predictive_value)):,} veh.",
                f"{proj.delta_vehicles:+,.0f} veh. ({proj.delta_pct:+.2f}% vs. {proj.base_year})",
                "",
                "",
            ),
            (
                f"Motorización proyectada {proj.target_year}",
                f"{proj.projected_motorization:.1f}",
                f"{proj.projected_motorization - proj.base_motorization:+.1f} veh. por 1,000 hab.",
                "",
                "",
            ),
            (
                f"Comparación sin año previo · {format_model_name(proj.structural_model)}",
                f"{int(round(proj.structural_value)):,} veh.",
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
                f"¿Cuál cifra debo tomar como pronóstico principal para {proj.target_year}?",
                f"La segunda tarjeta ({format_model_name(proj.predictive_model)}), porque parte del parque real de {proj.base_year} y demostró apenas 2.51% de error en prueba.",
            ),
            (
                "¿Por qué la cuarta tarjeta (XGBoost) da un número menor en departamentos grandes?",
                "Porque los modelos basados en árboles no extrapolan tendencias nuevas más allá del máximo que vieron al entrenarse (año 2020); se incluye justamente para ilustrar en vivo ese hallazgo clave del estudio.",
            ),
        ]
    )
