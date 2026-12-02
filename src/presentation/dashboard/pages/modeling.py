"""Pestaña 3: Evaluación de modelos (Experimentos A y B), matriz de confusión y simulador."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.dto import ExperimentBundle, ModelingBenchmarks
from src.application.services import insights_service
from src.application.services.modeling_service import ModelingService
from src.application.services.statistics_service import classify_growth_predictions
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

    section_heading("Evaluación de modelos predictivos y explicativos", kicker="Modelado")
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

    worst_row = metrics_raw.iloc[-1]
    section_heading(f"Tabla comparativa de los {len(metrics_view)} modelos ({test_label})", margin_top=True, kicker="Ranking")
    section_sub(
        "Ordenados del más preciso al menos preciso según su error porcentual MAPE (%). "
        f"El mejor ({format_model_name(str(best_row['Modelo']))}) se equivoca {best_row['Test_MAPE_pct']:.2f}% en promedio; "
        f"el peor ({format_model_name(str(worst_row['Modelo']))}) llega a {worst_row['Test_MAPE_pct']:.1f}%. "
        "Si el MAPE de validación y el de prueba son parecidos, el modelo generaliza de forma estable."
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

    pred_df = service.predictions_frame(bundle, selected_model)
    err_df = service.errors_by_department(bundle, selected_model)

    c_p1, c_p2 = st.columns(2, gap="medium")
    c_p1.plotly_chart(
        figures.real_vs_predicted(pred_df, selected_label, test_label),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    render_chart_guide(
        [
            (
                "La diagonal punteada es la predicción perfecta",
                "un punto sobre ella significa que el modelo estimó exactamente los vehículos reales de ese departamento y año.",
            ),
            (
                "Debajo o encima de la diagonal",
                "debajo = el modelo se quedó corto (subestimó); encima = exageró (sobreestimó). La distancia vertical es el error.",
            ),
        ],
        insights=insights_service.prediction_insights(pred_df),
        container=c_p1,
    )

    c_p2.plotly_chart(
        figures.department_error_bars(err_df, selected_label),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    render_chart_guide(
        [
            (
                "Barra más corta y verde = mejor",
                "un MAPE de 1% significa que el modelo se equivoca por unos 10 vehículos por cada 1,000 reales.",
            ),
            (
                "Barras terracota",
                "señalan departamentos donde el modelo tiene más dificultad, normalmente por su tamaño reducido o por cambios bruscos de ritmo.",
            ),
        ],
        insights=insights_service.department_error_insights(err_df),
        container=c_p2,
    )

    _render_confusion(bundle, selected_model, selected_label, test_label)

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
                        "Barra hacia la derecha (verde, positiva)",
                        "cuando ese factor sube (por ejemplo el PIB o el parque previo), la cantidad de vehículos estimados sube.",
                    ),
                    (
                        "Barra hacia la izquierda (terracota, negativa) o en 0",
                        "ajusta el nivel base hacia abajo, o bien la regularización la anuló por no aportar información nueva.",
                    ),
                    (
                        "Coeficiente estandarizado",
                        "todas las variables se llevan a la misma escala antes de ajustar, así que la longitud de la barra es comparable entre ellas.",
                    ),
                ],
                insights=insights_service.coefficient_insights(coef_df),
            )

    _render_simulator(df_full, benchmarks, service)


CRITERION_OPTIONS: dict[str, str] = {
    "Ranking relativo": "relative",
    "Umbrales fijos (ritmo real)": "absolute",
}


def _render_confusion(bundle: ExperimentBundle, model_name: str, model_label: str, test_label: str) -> None:
    section_heading("Matriz de confusión del ritmo de crecimiento", margin_top=True, kicker="Clasificación")
    section_sub(
        "Los modelos estiman cantidades, no categorías. Para evaluarlos como clasificador, cada departamento-año del "
        f"periodo de prueba ({test_label}) se etiqueta según su crecimiento anual en Bajo, Moderado o Alto (terciles), y "
        "se compara la categoría real con la que implica la estimación del modelo."
    )
    criterion_label = (
        st.segmented_control(
            "Criterio de clasificación del valor estimado",
            options=list(CRITERION_OPTIONS),
            default="Ranking relativo",
            key="confusion_criterion",
        )
        or "Ranking relativo"
    )
    try:
        report = classify_growth_predictions(bundle, model_name, criterion=CRITERION_OPTIONS[criterion_label])
    except ValueError as exc:
        st.info(str(exc))
        return

    q1, q2 = report.thresholds_pct
    render_cards_grid(
        [
            ("Exactitud (accuracy)", f"{report.accuracy * 100:.1f}%", f"{report.n_correct} de {report.n_obs} aciertos · azar ≈ 33%", "", ""),
            ("F1 macro", f"{report.macro_f1:.3f}", f"Exactitud balanceada: {report.balanced_accuracy * 100:.1f}%", "", ""),
            (
                "Sesgo del ritmo estimado",
                f"{report.mean_growth_bias_pp:+.2f} pts",
                f"Error medio absoluto: {report.mean_abs_growth_error_pp:.2f} pts",
                "accent",
                "warm",
            ),
            ("Confusiones graves", f"{report.severe_errors}", "Bajo ↔ Alto (saltan una categoría)", "", ""),
        ],
        columns=4,
    )

    col_chart, col_side = st.columns([1.3, 1], gap="medium")
    col_chart.plotly_chart(
        figures.confusion_matrix_heatmap(report, f"Crecimiento real vs. estimado · {model_label}"),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    criterion_rule = (
        "el valor estimado se clasifica con sus propios terciles: mide si el modelo ordena bien quién crece más, aunque tenga sesgo de nivel."
        if report.criterion == "relative"
        else f"el valor estimado se clasifica con los mismos cortes que el real ({q1:.2f}% y {q2:.2f}%): mide si el modelo acierta el ritmo y deja ver su sesgo."
    )
    render_chart_guide(
        [
            (
                "Categorías reales",
                f"Bajo < {q1:.2f}% ≤ Moderado < {q2:.2f}% ≤ Alto, según el crecimiento anual observado (~{report.n_obs // 3} casos por categoría).",
            ),
            ("Diagonal con borde dorado", "son los aciertos; todo lo que queda fuera son confusiones."),
            ("Color", "intensidad = porcentaje de la fila (cuántos casos de cada categoría real fueron reconocidos)."),
            ("Criterio activo", criterion_rule),
        ],
        insights=insights_service.confusion_insights(report),
        container=col_side,
    )

    with col_side.expander("Sensibilidad y precisión por categoría"):
        per_class = pd.DataFrame(
            {
                "Categoría": report.classes,
                "Sensibilidad (recall)": [report.recall_by_class[c] for c in report.classes],
                "Precisión": [report.precision_by_class[c] for c in report.classes],
            }
        )
        st.dataframe(
            per_class,
            hide_index=True,
            width="stretch",
            column_config={
                "Sensibilidad (recall)": st.column_config.ProgressColumn(min_value=0.0, max_value=1.0, format="percent"),
                "Precisión": st.column_config.ProgressColumn(min_value=0.0, max_value=1.0, format="percent"),
            },
        )
        st.caption(
            "Sensibilidad: de los casos que realmente fueron de esa categoría, cuántos detectó el modelo. "
            "Precisión: de los casos que el modelo puso en esa categoría, cuántos lo eran de verdad."
        )

    with st.expander("Ver el detalle de cada departamento-año clasificado"):
        detail = report.detail[
            ["departamento", "anio", "crec_real_pct", "crec_estimado_pct", "clase_real", "clase_estimada", "acierto"]
        ]
        st.dataframe(
            detail,
            hide_index=True,
            width="stretch",
            column_config={
                "departamento": st.column_config.TextColumn("Departamento"),
                "anio": st.column_config.NumberColumn("Año", format="%d"),
                "crec_real_pct": st.column_config.NumberColumn("Crecimiento real", format="%.2f%%"),
                "crec_estimado_pct": st.column_config.NumberColumn("Crecimiento estimado", format="%.2f%%"),
                "clase_real": st.column_config.TextColumn("Categoría real"),
                "clase_estimada": st.column_config.TextColumn("Categoría estimada"),
                "acierto": st.column_config.CheckboxColumn("Acierto"),
            },
        )


def _render_simulator(df_full: pd.DataFrame, benchmarks: ModelingBenchmarks, service: ModelingService) -> None:
    base_year = int(df_full["anio"].max())
    target_year = base_year + 1

    st.divider()
    section_heading(f"Simulador práctico de proyección para {target_year}", kicker="Simulador")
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
    best_b = benchmarks.exp_b.result.metrics_table
    test_mape = float(best_b.loc[best_b["Modelo"] == proj.predictive_model, "Test_MAPE_pct"].iloc[0])
    render_chart_guide(
        [
            (
                f"¿Cuál cifra tomar como pronóstico principal para {proj.target_year}?",
                f"La segunda tarjeta ({format_model_name(proj.predictive_model)}): parte del parque real de {proj.base_year} y es el modelo más preciso del Experimento B.",
            ),
            (
                "¿Por qué la cuarta tarjeta puede dar un número menor?",
                "Los modelos de árboles no extrapolan más allá del máximo que vieron al entrenar; se muestra para ilustrar ese hallazgo del estudio.",
            ),
            (
                "Los controles",
                "solo cambian PIB y población; el resto del pronóstico lo explica el parque del año previo, por eso el resultado se mueve poco.",
            ),
        ],
        insights=insights_service.simulator_insights(proj, test_mape),
    )
