"""Dashboard interactivo en Streamlit: Parque Automotor de Bolivia (2003–2024).

Ejecutar desde la raíz del proyecto con:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import (  # noqa: E402
    DEPT_PALETTE,
    EJE_TRONCAL,
    FigureSpec,
    compute_cagr_table,
    compute_national_series,
    get_available_figures,
    load_modeling_benchmarks,
    load_panel_data,
)
from src.modeling import evaluate_by_department, extract_linear_coefficients  # noqa: E402

st.set_page_config(
    page_title="Parque Automotor de Bolivia (2003–2024) | Dashboard",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_custom_css() -> None:
    """Aplica estilos visuales sobrios y consistentes de portafolio analítico."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
        }
        .hero-banner {
            background: linear-gradient(135deg, #0F2942 0%, #1B4F72 60%, #1F6F78 100%);
            color: #FFFFFF;
            padding: 1.4rem 1.8rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(15, 41, 66, 0.14);
        }
        .hero-banner h1 {
            color: #FFFFFF;
            font-size: 1.85rem;
            margin: 0 0 0.35rem 0;
            font-weight: 700;
            letter-spacing: -0.01em;
        }
        .hero-banner p {
            color: #E2E8F0;
            margin: 0;
            font-size: 0.98rem;
            line-height: 1.45;
        }
        .hero-badges {
            margin-top: 0.75rem;
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        .hero-badge {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.24);
            color: #F8FAFC;
            padding: 0.22rem 0.68rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 500;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #1B4F72;
            padding: 0.85rem 1rem;
            border-radius: 10px;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
        }
        .insight-box {
            background-color: #F0F7FF;
            border-left: 4px solid #1B4F72;
            padding: 0.85rem 1.05rem;
            border-radius: 8px;
            margin: 0.5rem 0 1rem 0;
            color: #0F172A;
            font-size: 0.92rem;
        }
        .figure-card-header {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.9rem 1.1rem;
            margin-bottom: 0.6rem;
        }
        .phase-pill {
            display: inline-block;
            background: #E0F2FE;
            color: #0369A1;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            margin-bottom: 0.35rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    """Renderiza el encabezado ejecutivo del dashboard."""
    st.markdown(
        """
        <div class="hero-banner">
            <h1>🚗 Parque Automotor en Bolivia (2003–2024)</h1>
            <p>
                Dashboard analítico y predictivo sobre datos de panel de los 9 departamentos de Bolivia.
                Integra registros oficiales del <strong>INE / RUAT</strong> y <strong>CEPALSTAT</strong>,
                análisis econométrico de quiebres estructurales, modelos de regresión con validación temporal
                estricta y la galería completa de gráficos en alta resolución (300 DPI).
            </p>
            <div class="hero-badges">
                <span class="hero-badge">Panel 2003–2024 (198 obs.)</span>
                <span class="hero-badge">9 Departamentos Oficiales</span>
                <span class="hero-badge">Conciliación TOTAL = 0.0 veh.</span>
                <span class="hero-badge">Validación Temporal Sin Fuga</span>
                <span class="hero-badge">14 Figuras Oficiales 300 DPI</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(df: pd.DataFrame) -> tuple[list[str], tuple[int, int], bool]:
    """Construye la barra lateral con filtros globales y metadatos del proyecto."""
    st.sidebar.markdown("## 🎛️ Filtros de Exploración")
    st.sidebar.caption(
        "Los filtros aplican a los KPIs, análisis temporal, comparativa departamental y tabla de datos."
    )

    all_depts = sorted(df["departamento"].unique().tolist())
    preset = st.sidebar.radio(
        "Selección rápida de región:",
        options=["Todo el país (9)", "Solo Eje Troncal (3)", "Resto del país (6)", "Personalizado"],
        index=0,
    )

    if preset == "Todo el país (9)":
        default_depts = all_depts
    elif preset == "Solo Eje Troncal (3)":
        default_depts = [d for d in all_depts if d in EJE_TRONCAL]
    elif preset == "Resto del país (6)":
        default_depts = [d for d in all_depts if d not in EJE_TRONCAL]
    else:
        default_depts = all_depts

    selected_depts = st.sidebar.multiselect(
        "Departamentos:",
        options=all_depts,
        default=default_depts,
    )

    min_year = int(df["anio"].min())
    max_year = int(df["anio"].max())
    year_range = st.sidebar.slider(
        "Rango de años:",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
        step=1,
    )

    show_breaks = st.sidebar.checkbox(
        "Mostrar quiebres 2011 y 2020 en gráficos",
        value=True,
    )

    st.sidebar.divider()
    st.sidebar.markdown("### 📥 Descarga Rápida")
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.sidebar.download_button(
        label="Descargar panel completo (CSV)",
        data=csv_bytes,
        file_name="panel_parque_automotor.csv",
        mime="text/csv",
        width="stretch",
    )

    st.sidebar.divider()
    st.sidebar.markdown("### ℹ️ Ficha Técnica")
    st.sidebar.markdown(
        """
        - **Fuentes:** INE Bolivia (RUAT y Población) + CEPALSTAT (PIB departamental).
        - **Cobertura:** 2003–2024 (22 años × 9 deptos.).
        - **Mejor modelo Exp. A:** XGBoost (`MAPE 10.75%`).
        - **Mejor modelo Exp. B:** Lasso (`MAPE 2.51%`) y Ridge (`MAE 2,671`).
        """
    )

    return selected_depts, year_range, show_breaks


def render_kpis(
    df_full: pd.DataFrame,
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
) -> None:
    """Renderiza la franja superior con los 5 KPIs más relevantes del periodo seleccionado."""
    agg = compute_national_series(df_filtered)
    row_start = agg.loc[agg["anio"] == start_year].iloc[0]
    row_end = agg.loc[agg["anio"] == end_year].iloc[0]

    n_years = end_year - start_year
    v0 = float(row_start["vehiculos"])
    v1 = float(row_end["vehiculos"])
    mult = v1 / v0 if v0 > 0 else np.nan
    cagr = ((v1 / v0) ** (1.0 / n_years) - 1.0) * 100.0 if n_years > 0 and v0 > 0 else np.nan

    mot0 = float(row_start["tasa_motorizacion"])
    mot1 = float(row_end["tasa_motorizacion"])
    mot_diff = mot1 - mot0

    pib_pc0 = float(row_start["pib_per_capita_usd"])
    pib_pc1 = float(row_end["pib_per_capita_usd"])
    pib_pc_pct = ((pib_pc1 / pib_pc0) - 1.0) * 100.0 if pib_pc0 > 0 else 0.0

    # Participación del Eje Troncal en el total nacional del año final
    nat_end = df_full.loc[df_full["anio"] == end_year]
    eje_share_end = (
        nat_end.loc[nat_end["es_eje_troncal"] == 1, "vehiculos"].sum()
        / nat_end["vehiculos"].sum()
        * 100.0
    )
    nat_start = df_full.loc[df_full["anio"] == start_year]
    eje_share_start = (
        nat_start.loc[nat_start["es_eje_troncal"] == 1, "vehiculos"].sum()
        / nat_start["vehiculos"].sum()
        * 100.0
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        label=f"Parque Automotor ({end_year})",
        value=f"{int(round(v1)):,}",
        delta=f"{mult:.2f}× vs. {start_year}" if n_years > 0 else "Año único",
    )
    c2.metric(
        label=f"Motorización ({end_year})",
        value=f"{mot1:.1f} / 1k hab.",
        delta=f"{mot_diff:+.1f} vs. {start_year}" if n_years > 0 else "Año único",
    )
    c3.metric(
        label=f"CAGR Vehículos ({start_year}–{end_year})",
        value=f"{cagr:.2f}% anual" if not np.isnan(cagr) else "N/A",
        delta=f"{int(round(v1 - v0)):+,} veh. netos" if n_years > 0 else None,
    )
    c4.metric(
        label=f"Peso Eje Troncal ({end_year})",
        value=f"{eje_share_end:.2f}%",
        delta=f"{eje_share_end - eje_share_start:+.2f} pp vs. {start_year}" if n_years > 0 else None,
    )
    c5.metric(
        label=f"PIB per Cápita ({end_year})",
        value=f"${pib_pc1:,.0f} USD",
        delta=f"{pib_pc_pct:+.1f}% vs. {start_year}" if n_years > 0 else None,
    )


def render_tab_overview(
    df_full: pd.DataFrame,
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
    show_breaks: bool,
) -> None:
    """Pestaña 1: Resumen ejecutivo, evolución temporal y quiebres estructurales."""
    col_ctrl1, col_ctrl2 = st.columns([2, 1])
    metric_options = {
        "Vehículos registrados (unidades)": "vehiculos",
        "Tasa de motorización (veh./1,000 hab.)": "tasa_motorizacion",
        "PIB departamental (millones USD)": "pib_millones_usd",
        "PIB per cápita (USD/hab.)": "pib_per_capita_usd",
    }
    selected_metric_label = col_ctrl1.selectbox(
        "Indicador a visualizar en la evolución temporal:",
        options=list(metric_options.keys()),
        index=0,
    )
    metric_col = metric_options[selected_metric_label]
    use_log = col_ctrl2.toggle("Escala logarítmica en eje Y", value=False)

    fig_line = px.line(
        df_filtered,
        x="anio",
        y=metric_col,
        color="departamento",
        markers=True,
        color_discrete_map=DEPT_PALETTE,
        labels={
            "anio": "Año",
            metric_col: selected_metric_label,
            "departamento": "Departamento",
        },
        title=f"Evolución Departamental: {selected_metric_label} ({start_year}–{end_year})",
    )
    fig_line.update_layout(
        hovermode="x unified",
        legend_title_text="Departamento",
        height=440,
        margin=dict(l=20, r=20, t=55, b=20),
    )
    if use_log:
        fig_line.update_yaxes(type="log")

    if show_breaks:
        if start_year <= 2011 <= end_year:
            fig_line.add_vline(
                x=2011,
                line_dash="dash",
                line_color="#D97706",
                annotation_text="2011: Nacionalización (Ley 133)",
                annotation_position="top left",
            )
        if start_year <= 2020 <= end_year:
            fig_line.add_vline(
                x=2020,
                line_dash="dot",
                line_color="#DC2626",
                annotation_text="2020: COVID-19",
                annotation_position="top right",
            )

    st.plotly_chart(fig_line, width="stretch")

    # Segunda fila: Crecimiento interanual + Participación Eje Troncal vs. Resto
    c_left, c_right = st.columns(2)

    agg_sel = compute_national_series(df_filtered).dropna(subset=["crecimiento_interanual_pct"])
    bar_colors = [
        "#D97706" if yr == 2011 else ("#DC2626" if yr == 2020 else "#1B4F72")
        for yr in agg_sel["anio"]
    ]
    fig_yoy = go.Figure(
        go.Bar(
            x=agg_sel["anio"],
            y=agg_sel["crecimiento_interanual_pct"],
            marker_color=bar_colors,
            text=agg_sel["crecimiento_interanual_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            hovertemplate=(
                "<b>Año %{x}</b><br>"
                "Crecimiento interanual: %{y:.2f}%<br>"
                "<extra></extra>"
            ),
        )
    )
    fig_yoy.update_layout(
        title="Tasa de Crecimiento Interanual del Stock Vehicular (%)",
        xaxis_title="Año",
        yaxis_title="Variación interanual (%)",
        height=390,
        margin=dict(l=20, r=20, t=55, b=20),
        showlegend=False,
    )
    c_left.plotly_chart(fig_yoy, width="stretch")

    # Participación Eje Troncal vs Resto (sobre panel nacional en el rango elegido)
    df_range_full = df_full.loc[df_full["anio"].between(start_year, end_year)]
    reg_agg = (
        df_range_full.groupby(["anio", "region"], as_index=False)["vehiculos"]
        .sum()
        .sort_values(["anio", "region"])
    )
    fig_area = px.area(
        reg_agg,
        x="anio",
        y="vehiculos",
        color="region",
        color_discrete_map={"Eje Troncal": "#1B4F72", "Resto del País": "#38BDF8"},
        labels={"anio": "Año", "vehiculos": "Vehículos", "region": "Bloque Regional"},
        title="Concentración Nacional: Eje Troncal vs. Resto del País",
    )
    fig_area.update_layout(
        hovermode="x unified",
        height=390,
        margin=dict(l=20, r=20, t=55, b=20),
    )
    c_right.plotly_chart(fig_area, width="stretch")

    st.markdown(
        """
        <div class="insight-box">
            <strong>Síntesis de Hallazgos Clave (2003–2024):</strong>
            El parque automotor nacional se multiplicó por <strong>5.82×</strong> (de 443,888 a 2,583,283 vehículos;
            CAGR nacional de <strong>8.75%</strong>). El <strong>Eje Troncal</strong> concentra el <strong>79.72%</strong>
            del parque en 2024, con Santa Cruz (937,799 veh.) desplazando a La Paz (579,504 veh.).
            Se verifican dos quiebres históricos nítidos: el salto de <strong>2011 (+12.67%)</strong> por la
            Ley N° 133 de nacionalización vehicular y la desaceleración de <strong>2020 (+4.75%)</strong> por la pandemia.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_tab_departments(
    df_filtered: pd.DataFrame,
    start_year: int,
    end_year: int,
) -> None:
    """Pestaña 2: Análisis departamental, CAGR, motorización vs. PIB per cápita."""
    cagr_df = compute_cagr_table(df_filtered, start_year, end_year)
    c_left, c_right = st.columns(2)

    if end_year > start_year:
        cagr_sorted = cagr_df.sort_values("CAGR Vehículos (%)", ascending=True)
        fig_cagr = px.bar(
            cagr_sorted,
            x="CAGR Vehículos (%)",
            y="Departamento",
            color="Región",
            orientation="h",
            text=cagr_sorted["CAGR Vehículos (%)"].map(lambda v: f"{v:.2f}%"),
            color_discrete_map={"Eje Troncal": "#1B4F72", "Resto del País": "#0EA5E9"},
            title=f"Ranking de Crecimiento Compuesto Anual — CAGR ({start_year}–{end_year})",
        )
        fig_cagr.update_traces(textposition="outside")
        fig_cagr.update_layout(
            height=420,
            margin=dict(l=20, r=40, t=55, b=20),
            xaxis_title="CAGR (% anual)",
            yaxis_title="",
        )
        c_left.plotly_chart(fig_cagr, width="stretch")
    else:
        c_left.info("Selecciona un rango de al menos 2 años en la barra lateral para calcular la CAGR.")

    # Contraste volumen vs motorización en el año final
    mot_sorted = cagr_df.sort_values(f"Motorización ({end_year})", ascending=True)
    fig_mot = px.bar(
        mot_sorted,
        x=f"Motorización ({end_year})",
        y="Departamento",
        color="Región",
        orientation="h",
        text=mot_sorted[f"Motorización ({end_year})"].map(lambda v: f"{v:.1f}"),
        color_discrete_map={"Eje Troncal": "#0F766E", "Resto del País": "#64748B"},
        title=f"Tasa de Motorización ({end_year}) — Vehículos por cada 1,000 hab.",
    )
    fig_mot.update_traces(textposition="outside")
    fig_mot.update_layout(
        height=420,
        margin=dict(l=20, r=40, t=55, b=20),
        xaxis_title="Vehículos / 1,000 habitantes",
        yaxis_title="",
    )
    c_right.plotly_chart(fig_mot, width="stretch")

    # Scatter interactivo PIB per cápita vs Tasa de motorización
    st.markdown("### Relación Economía vs. Motorización por Departamento")
    snap_year = st.slider(
        "Año de corte para el gráfico de burbujas:",
        min_value=start_year,
        max_value=end_year,
        value=end_year,
        key="bubble_year_slider",
    )
    df_snap = df_filtered.loc[df_filtered["anio"] == snap_year].copy()
    fig_bubble = px.scatter(
        df_snap,
        x="pib_per_capita_usd",
        y="tasa_motorizacion",
        size="vehiculos",
        color="region",
        text="departamento",
        size_max=58,
        color_discrete_map={"Eje Troncal": "#1B4F72", "Resto del País": "#F59E0B"},
        hover_data={
            "vehiculos": ":,",
            "poblacion": ":,",
            "pib_millones_usd": ":.1f",
            "pib_per_capita_usd": ":.0f",
            "tasa_motorizacion": ":.1f",
        },
        labels={
            "pib_per_capita_usd": "PIB per Cápita (USD / habitante)",
            "tasa_motorizacion": "Tasa de Motorización (veh. / 1,000 hab.)",
            "region": "Bloque Regional",
        },
        title=f"PIB per Cápita vs. Tasa de Motorización ({snap_year}) — Tamaño = Parque Total",
    )
    fig_bubble.update_traces(textposition="top center")
    fig_bubble.update_layout(height=440, margin=dict(l=20, r=20, t=55, b=20))
    st.plotly_chart(fig_bubble, width="stretch")

    st.markdown(f"### Tabla Comparativa Departamental ({start_year}–{end_year})")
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
            f"PIB ({end_year}, M USD)": st.column_config.NumberColumn(format="$%,.1f M"),
            f"PIB per Cápita ({end_year}, USD)": st.column_config.NumberColumn(format="$%,.0f"),
            "Participación (%)": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )


def render_tab_modeling(df_full: pd.DataFrame) -> None:
    """Pestaña 3: Benchmarks de los Experimentos A y B, diagnóstico y simulador 2025."""
    st.markdown(
        """
        <div class="insight-box">
            <strong>Protocolo de Validación Temporal Estricta (sin <em>data leakage</em>):</strong>
            Los modelos se entrenan exclusivamente con el histórico hasta <strong>2020</strong> y se evalúan
            fuera de muestra en <strong>2021–2024</strong> (36 observaciones). La selección de hiperparámetros usa
            <code>PanelTimeSeriesSplit</code> por años completos optimizando <code>MAPE (%)</code>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    benchmarks = load_modeling_benchmarks()

    exp_choice = st.radio(
        "Selecciona el experimento a inspeccionar:",
        options=[
            "Experimento B — Predictivo a 1 Año (con vehiculos_lag1)",
            "Experimento A — Explicativo / Estructural (sin lag)",
        ],
        horizontal=True,
    )
    exp_key = "exp_b" if exp_choice.startswith("Experimento B") else "exp_a"
    exp_bundle = benchmarks[exp_key]
    res = exp_bundle["result"]
    df_test = exp_bundle["test"]
    metrics_df = res.metrics_table.copy()

    # Resumen del modelo ganador
    best_row = metrics_df.iloc[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Modelo Ganador (MAPE)", str(best_row["Modelo"]))
    m2.metric("Test MAPE (%)", f"{best_row['Test_MAPE_pct']:.2f}%", delta=f"CV: {best_row['CV_MAPE_pct']:.2f}%")
    m3.metric("Test R²", f"{best_row['Test_R2']:.4f}", delta=f"R² Adj: {best_row['Test_R2_Adj']:.4f}")
    m4.metric("Test MAE / RMSE", f"{best_row['Test_MAE']:,.0f}", delta=f"RMSE: {best_row['Test_RMSE']:,.0f}")

    st.markdown("#### Comparativa Completa de Modelos (Test 2021–2024)")
    display_cols = [
        "Modelo",
        "CV_MAPE_pct",
        "Train_R2",
        "Test_R2",
        "Test_R2_Adj",
        "Test_MAE",
        "Test_RMSE",
        "Test_MAPE_pct",
    ]
    st.dataframe(
        metrics_df[display_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "CV_MAPE_pct": st.column_config.NumberColumn("CV MAPE (%)", format="%.2f%%"),
            "Train_R2": st.column_config.NumberColumn("Train R²", format="%.3f"),
            "Test_R2": st.column_config.NumberColumn("Test R²", format="%.3f"),
            "Test_R2_Adj": st.column_config.NumberColumn("Test R² Adj.", format="%.3f"),
            "Test_MAE": st.column_config.NumberColumn("Test MAE (veh.)", format="%,.0f"),
            "Test_RMSE": st.column_config.NumberColumn("Test RMSE (veh.)", format="%,.0f"),
            "Test_MAPE_pct": st.column_config.NumberColumn("Test MAPE (%)", format="%.2f%%"),
        },
    )

    # Selección de modelo específico para gráficos interactivos Real vs Predicho y error por depto
    model_names = metrics_df["Modelo"].tolist()
    selected_model = st.selectbox(
        "Inspeccionar predicciones y errores por departamento para el modelo:",
        options=model_names,
        index=0,
        key=f"model_select_{exp_key}",
    )

    y_pred_test = res.test_predictions[selected_model]
    pred_df = df_test[["departamento", "anio", "vehiculos"]].copy()
    pred_df["predicho"] = y_pred_test
    pred_df["error_pct"] = ((pred_df["predicho"] - pred_df["vehiculos"]) / pred_df["vehiculos"]) * 100.0

    dept_err_df = evaluate_by_department(df_test, y_pred_test)

    c_p1, c_p2 = st.columns(2)
    max_val = float(max(pred_df["vehiculos"].max(), pred_df["predicho"].max())) * 1.05
    fig_rvp = px.scatter(
        pred_df,
        x="vehiculos",
        y="predicho",
        color="departamento",
        symbol="anio",
        color_discrete_map=DEPT_PALETTE,
        labels={
            "vehiculos": "Vehículos Reales (Test 2021–2024)",
            "predicho": f"Vehículos Predichos ({selected_model})",
            "departamento": "Departamento",
        },
        title=f"Real vs. Predicho (2021–2024) — {selected_model}",
    )
    fig_rvp.add_shape(
        type="line",
        x0=0,
        y0=0,
        x1=max_val,
        y1=max_val,
        line=dict(color="#64748B", dash="dash"),
    )
    fig_rvp.update_layout(height=420, margin=dict(l=20, r=20, t=55, b=20))
    c_p1.plotly_chart(fig_rvp, width="stretch")

    fig_err = px.bar(
        dept_err_df.sort_values("MAPE_pct", ascending=True),
        x="MAPE_pct",
        y="departamento",
        orientation="h",
        text=dept_err_df.sort_values("MAPE_pct", ascending=True)["MAPE_pct"].map(lambda v: f"{v:.2f}%"),
        color="MAPE_pct",
        color_continuous_scale="Tealgrn",
        labels={"MAPE_pct": "MAPE (%)", "departamento": ""},
        title=f"Error Porcentual (MAPE %) por Departamento — {selected_model}",
    )
    fig_err.update_traces(textposition="outside")
    fig_err.update_layout(height=420, margin=dict(l=20, r=40, t=55, b=20), coloraxis_showscale=False)
    c_p2.plotly_chart(fig_err, width="stretch")

    # Coeficientes estandarizados si el modelo es lineal
    if selected_model in {"OLS", "Ridge", "Lasso"}:
        with st.expander(f"Ver coeficientes estandarizados del modelo {selected_model}"):
            coef_df = extract_linear_coefficients(res.fitted_models[selected_model])
            fig_coef = px.bar(
                coef_df.head(12).sort_values("coeficiente"),
                x="coeficiente",
                y="variable",
                orientation="h",
                color="coeficiente",
                color_continuous_scale="RdBu",
                color_continuous_midpoint=0,
                title=f"Principales Coeficientes Estandarizados ({selected_model})",
            )
            fig_coef.update_layout(height=360, margin=dict(l=20, r=20, t=45, b=20))
            st.plotly_chart(fig_coef, width="stretch")

    st.divider()
    st.markdown("### 🔮 Simulador Interactivo de Proyección a 1 Año (Escenario 2025)")
    st.caption(
        "Simulación ilustrativa a partir de los datos reales de 2024 usando los modelos ganadores del estudio: "
        "Lasso (Experimento B, MAPE 2.51%) y XGBoost (Experimento A, MAPE 10.75%)."
    )

    sim_c1, sim_c2, sim_c3 = st.columns(3)
    sim_dept = sim_c1.selectbox(
        "Departamento a proyectar:",
        options=sorted(df_full["departamento"].unique().tolist()),
        index=sorted(df_full["departamento"].unique().tolist()).index("Santa Cruz"),
    )
    pib_growth = sim_c2.slider(
        "Variación proyectada del PIB 2025 (%):",
        min_value=-10.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
    )
    pop_growth = sim_c3.slider(
        "Variación proyectada de Población 2025 (%):",
        min_value=0.0,
        max_value=5.0,
        value=1.5,
        step=0.1,
    )

    base_2024 = df_full.loc[(df_full["departamento"] == sim_dept) & (df_full["anio"] == 2024)].iloc[0]
    sim_pob = float(base_2024["poblacion"]) * (1.0 + pop_growth / 100.0)
    sim_pib = float(base_2024["pib_miles_usd"]) * (1.0 + pib_growth / 100.0)
    sim_lag1 = float(base_2024["vehiculos"])

    input_b = pd.DataFrame(
        [
            {
                "vehiculos_lag1": sim_lag1,
                "poblacion": sim_pob,
                "pib_miles_usd": sim_pib,
                "anio": 2025,
                "evento_nacionalizacion_2011": 0,
                "evento_pandemia_2020": 0,
                "departamento": sim_dept,
            }
        ]
    )
    input_a = input_b.drop(columns=["vehiculos_lag1"])

    best_b_name = benchmarks["exp_b"]["result"].best_model_name
    best_a_name = benchmarks["exp_a"]["result"].best_model_name
    pred_2025_b = float(
        np.clip(benchmarks["exp_b"]["result"].fitted_models[best_b_name].predict(input_b)[0], 1.0, None)
    )
    pred_2025_a = float(
        np.clip(benchmarks["exp_a"]["result"].fitted_models[best_a_name].predict(input_a)[0], 1.0, None)
    )

    delta_veh_b = pred_2025_b - sim_lag1
    delta_pct_b = (delta_veh_b / sim_lag1) * 100.0
    sim_mot_2025 = (pred_2025_b / sim_pob) * 1000.0

    sc1, sc2, sc3, sc4 = st.columns(4)
    sc1.metric(f"Base Real 2024 ({sim_dept})", f"{int(round(sim_lag1)):,} veh.")
    sc2.metric(
        f"Proyección 2025 ({best_b_name} — Exp. B)",
        f"{int(round(pred_2025_b)):,} veh.",
        delta=f"{delta_veh_b:+,.0f} ({delta_pct_b:+.2f}%)",
    )
    sc3.metric(
        "Motorización Estimada 2025",
        f"{sim_mot_2025:.1f} / 1k hab.",
        delta=f"{sim_mot_2025 - float(base_2024['tasa_motorizacion']):+.1f} vs. 2024",
    )
    sc4.metric(
        f"Referencia Estructural ({best_a_name} — Exp. A)",
        f"{int(round(pred_2025_a)):,} veh.",
        help="Sin rezago autorregresivo; los modelos de árboles no extrapolan más allá del rango de entrenamiento.",
    )


def render_figure_card(fig_spec: FigureSpec) -> None:
    """Renderiza una tarjeta con título, contexto analítico, imagen 300 DPI y botón de descarga."""
    st.markdown(
        f"""
        <div class="figure-card-header">
            <span class="phase-pill">{fig_spec.phase} · {fig_spec.category}</span>
            <h4 style="margin: 0.15rem 0 0.35rem 0; color: #0F172A;">{fig_spec.title}</h4>
            <p style="margin: 0 0 0.35rem 0; color: #334155; font-size: 0.9rem;">{fig_spec.description}</p>
            <p style="margin: 0; color: #1B4F72; font-size: 0.88rem;"><strong>Hallazgo clave:</strong> {fig_spec.highlight}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.image(str(fig_spec.path), caption=fig_spec.filename, width="stretch")

    img_bytes = fig_spec.path.read_bytes()
    st.download_button(
        label=f"⬇️ Descargar PNG 300 DPI ({fig_spec.filename})",
        data=img_bytes,
        file_name=fig_spec.filename,
        mime="image/png",
        key=f"dl_{fig_spec.filename}",
    )
    st.markdown("<div style='margin-bottom: 1.2rem;'></div>", unsafe_allow_html=True)


def render_tab_gallery() -> None:
    """Pestaña 4: Galería oficial con las 14 figuras existentes en reports/figures/."""
    figures = get_available_figures()
    eda_count = sum(1 for f in figures if f.category == "EDA y Diagnóstico")
    mod_count = sum(1 for f in figures if f.category == "Modelado e Interpretabilidad")

    st.markdown(
        f"""
        <div class="insight-box">
            <strong>Galería Oficial del Proyecto ({len(figures)} gráficos en 300 DPI):</strong>
            Aquí se reúnen todas las visualizaciones generadas en los notebooks de
            <strong>EDA ({eda_count} figuras)</strong> y <strong>Modelado e Interpretabilidad ({mod_count} figuras)</strong>,
            listas para inspección detallada o descarga directa en formato PNG.
        </div>
        """,
        unsafe_allow_html=True,
    )

    f_col1, f_col2, f_col3 = st.columns([2, 2, 1.4])
    cat_filter = f_col1.radio(
        "Categoría de gráficos:",
        options=[
            f"Todos ({len(figures)})",
            f"EDA y Diagnóstico ({eda_count})",
            f"Modelado e Interpretabilidad ({mod_count})",
        ],
        horizontal=True,
    )
    search_q = f_col2.text_input(
        "Buscar gráfico por título o tema:",
        placeholder="Ej. VIF, SHAP, CAGR, 2011, residuos...",
    )
    layout_mode = f_col3.radio(
        "Disposición:",
        options=["2 columnas", "1 columna (grande)"],
        horizontal=True,
    )

    filtered_figs = figures
    if cat_filter.startswith("EDA"):
        filtered_figs = [f for f in filtered_figs if f.category == "EDA y Diagnóstico"]
    elif cat_filter.startswith("Modelado"):
        filtered_figs = [f for f in filtered_figs if f.category == "Modelado e Interpretabilidad"]

    if search_q.strip():
        q = search_q.strip().lower()
        filtered_figs = [
            f
            for f in filtered_figs
            if q in f.title.lower()
            or q in f.description.lower()
            or q in f.highlight.lower()
            or q in f.filename.lower()
        ]

    if not filtered_figs:
        st.warning("No se encontraron gráficos que coincidan con el filtro aplicado.")
        return

    st.caption(f"Mostrando {len(filtered_figs)} de {len(figures)} figuras oficiales desde `reports/figures/`.")

    if layout_mode == "1 columna (grande)":
        for fig_spec in filtered_figs:
            render_figure_card(fig_spec)
    else:
        for idx in range(0, len(filtered_figs), 2):
            cols = st.columns(2, gap="large")
            with cols[0]:
                render_figure_card(filtered_figs[idx])
            if idx + 1 < len(filtered_figs):
                with cols[1]:
                    render_figure_card(filtered_figs[idx + 1])


def render_tab_data_explorer(df_filtered: pd.DataFrame) -> None:
    """Pestaña 5: Explorador del panel limpio, diccionario de variables y metodología."""
    st.markdown("### Panel Procesado (`data/processed/panel_parque_automotor.csv`)")
    st.caption(
        f"Mostrando {len(df_filtered)} registros según los filtros activos "
        f"({df_filtered['departamento'].nunique()} departamentos, "
        f"{int(df_filtered['anio'].min())}–{int(df_filtered['anio'].max())})."
    )

    cols_to_show = [
        "departamento",
        "anio",
        "vehiculos",
        "poblacion",
        "pib_miles_usd",
        "tasa_motorizacion",
        "vehiculos_lag1",
        "pib_per_capita_usd",
        "evento_nacionalizacion_2011",
        "evento_pandemia_2020",
        "es_eje_troncal",
    ]
    st.dataframe(
        df_filtered[cols_to_show],
        width="stretch",
        hide_index=True,
        column_config={
            "anio": st.column_config.NumberColumn("Año", format="%d"),
            "vehiculos": st.column_config.NumberColumn("Vehículos", format="%,d"),
            "poblacion": st.column_config.NumberColumn("Población", format="%,d"),
            "pib_miles_usd": st.column_config.NumberColumn("PIB (Miles USD)", format="%,.1f"),
            "tasa_motorizacion": st.column_config.NumberColumn("Motorización (/1k)", format="%.2f"),
            "vehiculos_lag1": st.column_config.NumberColumn("Vehículos Lag-1", format="%,.0f"),
            "pib_per_capita_usd": st.column_config.NumberColumn("PIB per Cápita (USD)", format="$%,.1f"),
        },
    )

    csv_filtered = df_filtered[cols_to_show].to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Descargar vista filtrada (CSV)",
        data=csv_filtered,
        file_name="panel_parque_automotor_filtrado.csv",
        mime="text/csv",
    )

    st.divider()
    c_meta1, c_meta2 = st.columns(2)
    with c_meta1:
        st.markdown("#### Fuentes Oficiales y Auditoría")
        st.markdown(
            """
            | Archivo Fuente (`data/raw/`) | Institución | Cobertura Cruda | Rol |
            | :--- | :--- | :---: | :--- |
            | `ine_parque_automotor.xlsx` | INE / RUAT (`PA_dep_serv`) | 2003–2025 | Variable objetivo ($Y$) |
            | `ine_poblacion_depto.xlsx` | INE Rev. 2014 (`Hoja1`) | 2000–2025 | Predictor ($X_1$) |
            | `cepalstat_pib_depto.xlsx` | CEPALSTAT / INE (`datos`) | 2000–2024 | Predictor ($X_2$, miles USD) |

            - **Intersección exacta:** 2003–2024 (22 años × 9 departamentos = **198 observaciones**).
            - **Conciliación cruzada:** Diferencia máxima absoluta de **0.0 vehículos** frente a la fila `TOTAL` nacional en todos los años.
            """
        )

    with c_meta2:
        st.markdown("#### Diccionario de Variables Clave")
        st.markdown(
            """
            - **`vehiculos`**: Total de vehículos registrados por departamento (sin duplicar subtipos de servicio).
            - **`poblacion`**: Población departamental proyectada (habitantes).
            - **`pib_miles_usd`**: PIB departamental a precios corrientes en miles de USD.
            - **`tasa_motorizacion`**: `(vehiculos / poblacion) × 1,000`.
            - **`pib_per_capita_usd`**: `(pib_miles_usd × 1,000) / poblacion`.
            - **`vehiculos_lag1`**: Stock vehicular del año inmediato anterior (agrupado por departamento).
            - **`evento_nacionalizacion_2011` / `evento_pandemia_2020`**: Variables dummy de quiebres estructurales.
            """
        )


def main() -> None:
    """Punto de entrada principal de la aplicación Streamlit."""
    inject_custom_css()
    render_hero()

    df_full = load_panel_data()
    selected_depts, (start_year, end_year), show_breaks = render_sidebar(df_full)

    if not selected_depts:
        st.warning("Selecciona al menos un departamento en la barra lateral para visualizar el dashboard.")
        return

    df_filtered = df_full.loc[
        df_full["departamento"].isin(selected_depts)
        & df_full["anio"].between(start_year, end_year)
    ].copy()

    render_kpis(df_full, df_filtered, start_year, end_year)

    tab_overview, tab_depts, tab_models, tab_gallery, tab_data = st.tabs(
        [
            "📈 Resumen y Evolución",
            "🗺️ Análisis Departamental",
            "🤖 Modelado y Simulador",
            "🖼️ Galería de Gráficos (14)",
            "🗂️ Datos y Metodología",
        ]
    )

    with tab_overview:
        render_tab_overview(df_full, df_filtered, start_year, end_year, show_breaks)

    with tab_depts:
        render_tab_departments(df_filtered, start_year, end_year)

    with tab_models:
        render_tab_modeling(df_full)

    with tab_gallery:
        render_tab_gallery()

    with tab_data:
        render_tab_data_explorer(df_filtered)


if __name__ == "__main__":
    main()
