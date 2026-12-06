"""Pestaña 3: Evaluación de modelos (Experimentos A y B), matriz de confusión y simulador."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from src.application.dto import ExperimentBundle, ModelingBenchmarks
from src.application.services import insights_service
from src.application.services.econometrics_service import (
    ElasticityModel,
    GrowthAssumptions,
    model_variables,
    project_scenario,
    recent_growth,
    sensitivity_curve,
)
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

EXP_B_LABEL = "Experimento B: predecir el año siguiente (usa el parque del año anterior)"
EXP_A_LABEL = "Experimento A: explicar con población, PIB y año (sin el año anterior)"


def render(
    df_full: pd.DataFrame, benchmarks: ModelingBenchmarks, service: ModelingService, elasticity: ElasticityModel
) -> None:
    train_y0, train_y1 = benchmarks.exp_a.train_year_range
    test_y0, test_y1 = benchmarks.exp_a.test_year_range
    test_label = f"{test_y0}–{test_y1}"

    _render_variables(elasticity)

    section_heading("Evaluación de modelos predictivos y explicativos", margin_top=True)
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
                "",
                "",
            ),
            ("Ajuste global (R² en prueba)", f"{best_row['Test_R2']:.4f}", f"R² ajustado: {best_row['Test_R2_Adj']:.4f}", "", ""),
            ("Error absoluto medio (MAE)", f"{best_row['Test_MAE']:,.0f} veh.", f"RMSE: {best_row['Test_RMSE']:,.0f} veh.", "", ""),
        ],
        columns=4,
    )

    worst_row = metrics_raw.iloc[-1]
    section_heading(f"Tabla comparativa de los {len(metrics_view)} modelos ({test_label})", margin_top=True)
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
                "Barra más corta y azul, mejor",
                "un MAPE de 1% significa que el modelo se equivoca por unos 10 vehículos por cada 1,000 reales.",
            ),
            (
                "Barras naranjas",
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
                        "Barra hacia la derecha (azul, positiva)",
                        "cuando ese factor sube (por ejemplo el PIB o el parque previo), la cantidad de vehículos estimados sube.",
                    ),
                    (
                        "Barra hacia la izquierda (naranja, negativa) o en 0",
                        "ajusta el nivel base hacia abajo, o bien la regularización la anuló por no aportar información nueva.",
                    ),
                    (
                        "Coeficiente estandarizado",
                        "todas las variables se llevan a la misma escala antes de ajustar, así que la longitud de la barra es comparable entre ellas.",
                    ),
                ],
                insights=insights_service.coefficient_insights(coef_df),
            )

    _render_simulator(df_full, benchmarks, service, elasticity)


_ROLE_CLASS = {"Dependiente (Y)": "dep", "Independiente (X)": "ind", "Control": "ctl"}


def _render_variables(elasticity: ElasticityModel) -> None:
    section_heading("Variables del estudio: qué se explica y con qué")
    section_sub(
        "La variable dependiente (Y) es lo que se quiere explicar o predecir: el parque automotor. Las variables "
        "independientes (X) son los factores con los que se explica. Cada modelo usa un conjunto distinto."
    )
    rows = "".join(
        f'<div class="var-row">'
        f'<span class="role-chip {_ROLE_CLASS[r["Rol"]]}">{html.escape(r["Rol"])}</span>'
        f'<div><div class="var-name">{html.escape(r["Variable"])}</div>'
        f'<div class="var-desc">{html.escape(r["Qué mide"])}</div></div>'
        f'<div class="var-meta"><b>{html.escape(r["Modelos"])}</b>modelos</div>'
        f'<div class="var-meta"><b>{html.escape(r["Efecto esperado"])}</b>efecto esperado</div>'
        f"</div>"
        for r in model_variables().to_dict("records")
    )
    render_html(f'<div class="var-list">{rows}</div>')

    c_ml, c_eco = st.columns(2, gap="medium")
    with c_ml:
        st.markdown("**Experimentos A y B (aprendizaje automático)**")
        st.latex(
            r"\begin{aligned}\underbrace{\text{vehículos}_{it}}_{Y} = f\big(&\underbrace{\text{vehículos}_{i,t-1}}_{\text{solo B}},"
            r"\;\text{población}_{it},\;\text{PIB}_{it},\\ &\text{año}_t,\;D^{2011}_t,\;D^{2020}_t,\;\text{depto}_i\big)\end{aligned}"
        )
        st.caption(
            "i = departamento, t = año. f es cada uno de los 7 algoritmos comparados (OLS, Ridge, Lasso, "
            "bosque aleatorio, XGBoost y variantes logarítmicas)."
        )
    with c_eco:
        st.markdown("**Modelo de elasticidades (econométrico, usado por el simulador)**")
        st.latex(
            r"\underbrace{\ln(\text{motorización}_{it})}_{Y} = \alpha_i + \beta\,"
            r"\underbrace{\ln(\text{PIB per cápita}_{it})}_{X} + \varepsilon_{it}"
        )
        st.caption(
            f"β = {elasticity.beta:.2f} (error estándar {elasticity.std_error:.2f}, IC 95%: {elasticity.ci_low:.2f} a "
            f"{elasticity.ci_high:.2f}, p {'< 0.001' if elasticity.p_value < 0.001 else f'= {elasticity.p_value:.3f}'}), "
            f"R² = {elasticity.r2:.2f}, {elasticity.n_obs} observaciones de {elasticity.n_groups} departamentos. "
            "Efecto fijo α por departamento y errores agrupados por departamento."
        )


CRITERION_OPTIONS: dict[str, str] = {
    "Ranking relativo": "relative",
    "Umbrales fijos (ritmo real)": "absolute",
}


def _render_confusion(bundle: ExperimentBundle, model_name: str, model_label: str, test_label: str) -> None:
    section_heading("Matriz de confusión del ritmo de crecimiento", margin_top=True)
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
            ("Exactitud (accuracy)", f"{report.accuracy * 100:.1f}%", f"{report.n_correct} de {report.n_obs} aciertos (al azar, ≈ 33%)", "", ""),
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
        figures.confusion_matrix_heatmap(report, f"Crecimiento real frente al estimado con {model_label}"),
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
            ("Diagonal con borde amarillo", "son los aciertos; todo lo que queda fuera son confusiones."),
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


def _snap(value: float, step: float, low: float, high: float) -> float:
    return float(min(max(round(value / step) * step, low), high))


def _render_simulator(
    df_full: pd.DataFrame, benchmarks: ModelingBenchmarks, service: ModelingService, elasticity: ElasticityModel
) -> None:
    base_year = int(df_full["anio"].max())
    target_year = base_year + 1

    st.divider()
    section_heading(f"Simulador de proyección para {target_year}")
    section_sub(
        "Combina dos modelos. El pronóstico central (Lasso) proyecta la inercia del parque al ritmo reciente del "
        "departamento. Tu escenario ajusta ese pronóstico según cuánto se aparten el PIB y la población de ese "
        "ritmo, usando la elasticidad estimada."
    )

    sim_c1, sim_c2, sim_c3 = st.columns(3, gap="medium")
    all_depts = sorted(df_full["departamento"].unique().tolist())
    sim_dept = sim_c1.selectbox(
        "Departamento a simular",
        options=all_depts,
        index=all_depts.index("Santa Cruz") if "Santa Cruz" in all_depts else 0,
    )
    recent = recent_growth(df_full, sim_dept)
    # Ritmo reciente redondeado al paso de los controles: así, sin mover nada, el escenario = central.
    baseline = GrowthAssumptions(_snap(recent.gdp_pct, 0.1, -10.0, 15.0), _snap(recent.population_pct, 0.1, 0.0, 5.0))
    pib_growth = sim_c2.slider(
        f"Crecimiento supuesto del PIB en {target_year} (%)",
        min_value=-10.0,
        max_value=15.0,
        value=baseline.gdp_pct,
        step=0.1,
        key=f"sim_pib_{sim_dept}",
    )
    pop_growth = sim_c3.slider(
        f"Crecimiento supuesto de la población en {target_year} (%)",
        min_value=0.0,
        max_value=5.0,
        value=baseline.population_pct,
        step=0.1,
        key=f"sim_pop_{sim_dept}",
    )
    st.caption(
        f"Ritmo reciente de {sim_dept} ({base_year - 3}–{base_year}): PIB {baseline.gdp_pct:+.1f}% y población "
        f"{baseline.population_pct:+.1f}% por año. Los controles arrancan ahí; con esos valores tu escenario "
        "coincide con el pronóstico central."
    )

    proj = service.simulate_projection(
        benchmarks,
        df_full,
        department=sim_dept,
        gdp_growth_pct=baseline.gdp_pct,
        population_growth_pct=baseline.population_pct,
    )
    assumed = GrowthAssumptions(pib_growth, pop_growth)
    scenario = project_scenario(proj.predictive_value, baseline, assumed, elasticity)
    scenario_pop = proj.base_vehicles / proj.base_motorization * 1000.0 * (1 + pop_growth / 100)
    scenario_mot = scenario.scenario / scenario_pop * 1000.0

    render_cards_grid(
        [
            (
                f"{sim_dept}, cierre real {base_year}",
                f"{int(round(proj.base_vehicles)):,} veh.",
                f"Motorización: {proj.base_motorization:.1f} por 1,000 hab.",
                "",
                "",
            ),
            (
                f"Pronóstico central {target_year} ({format_model_name(proj.predictive_model)})",
                f"{int(round(proj.predictive_value)):,} veh.",
                f"{proj.delta_pct:+.2f}% frente a {base_year}, al ritmo reciente",
                "",
                "",
            ),
            (
                f"Tu escenario {target_year}",
                f"{int(round(scenario.scenario)):,} veh.",
                f"{scenario.adjustment_pct:+.2f}% frente al central; "
                f"{(scenario.scenario / proj.base_vehicles - 1) * 100:+.2f}% frente a {base_year}",
                "",
                "",
            ),
            (
                f"Motorización del escenario {target_year}",
                f"{scenario_mot:.1f}",
                f"{scenario_mot - proj.base_motorization:+.1f} por 1,000 hab. frente a {base_year}",
                "",
                "",
            ),
        ],
        columns=4,
        icons=["car", "trend", "target", "people"],
    )

    curve = sensitivity_curve(proj.predictive_value, baseline, pop_growth, elasticity)
    one_more = project_scenario(proj.predictive_value, baseline, GrowthAssumptions(pib_growth + 1, pop_growth), elasticity)
    col_chart, col_side = st.columns([1.35, 1], gap="medium")
    col_chart.plotly_chart(
        figures.scenario_sensitivity(
            curve,
            central=proj.predictive_value,
            baseline_gdp_pct=baseline.gdp_pct,
            assumed_gdp_pct=pib_growth,
            assumed_value=scenario.scenario,
            target_year=target_year,
            department=sim_dept,
        ),
        width="stretch",
        config=PLOTLY_CONFIG,
    )
    render_chart_guide(
        [
            (
                "Línea azul",
                "vehículos que tendría el departamento según el crecimiento del PIB que supongas, con la población del control.",
            ),
            (
                "Franja azul",
                "rango si la elasticidad real estuviera en los extremos de su intervalo de confianza del 95%.",
            ),
            (
                "Línea gris punteada",
                "pronóstico central de Lasso; es plana porque ese modelo no usa el PIB.",
            ),
            (
                "Por qué dos modelos",
                "Lasso es el más preciso a un año (menor error en la prueba), pero se apoya casi solo en el parque previo. "
                "El modelo de elasticidades es menos preciso año a año, pero sí mide cómo cambia el parque con el ingreso.",
            ),
        ],
        insights=insights_service.simulator_insights(
            proj,
            scenario,
            elasticity,
            assumed,
            service.coefficient_of(benchmarks.exp_b, proj.predictive_model, "pib_miles_usd"),
            one_more.scenario - scenario.scenario,
        ),
        container=col_side,
    )
