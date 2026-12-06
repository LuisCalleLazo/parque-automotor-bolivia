"""Constructores de figuras Plotly del dashboard (reciben datos ya calculados)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.application.dto import CorrelationAnalysis, GrowthClassificationReport
from src.domain.entities.department import REGION_EJE_TRONCAL, REGION_RESTO
from src.presentation.dashboard.charts.base import style_editorial_figure
from src.presentation.dashboard.styles import (
    COLOR_ACCENT,
    COLOR_GOLD,
    COLOR_INK,
    COLOR_MUTED,
    COLOR_PRIMARY,
    COLOR_REST,
    COLOR_SURFACE,
    DEPT_PALETTE,
    DIVERGING_SCALE,
    SEQUENTIAL_SCALE,
)

NATIONALIZATION_YEAR = 2011
PANDEMIC_YEAR = 2020


def evolution_line(
    df: pd.DataFrame,
    metric_col: str,
    metric_label: str,
    start_year: int,
    end_year: int,
    *,
    log_scale: bool,
    show_breaks: bool,
) -> go.Figure:
    fig = px.line(
        df,
        x="anio",
        y=metric_col,
        color="departamento",
        markers=True,
        color_discrete_map=DEPT_PALETTE,
        labels={"anio": "Año", metric_col: metric_label, "departamento": "Departamento"},
        title=f"{metric_label} por departamento, {start_year}–{end_year}",
    )
    fig.update_traces(line=dict(width=2), marker=dict(size=5))
    style_editorial_figure(fig, height=450, has_legend=True)
    fig.update_layout(hovermode="x unified")
    if log_scale:
        fig.update_yaxes(type="log")

    if show_breaks:
        if start_year <= NATIONALIZATION_YEAR <= end_year:
            fig.add_vline(
                x=NATIONALIZATION_YEAR,
                line_dash="dash",
                line_color=COLOR_GOLD,
                line_width=1.6,
                annotation_text="2011: Ley 133, nacionalización",
                annotation_position="top left",
                annotation_font=dict(size=11, color=COLOR_GOLD),
            )
        if start_year <= PANDEMIC_YEAR <= end_year:
            fig.add_vline(
                x=PANDEMIC_YEAR,
                line_dash="dot",
                line_color=COLOR_ACCENT,
                line_width=1.6,
                annotation_text="2020: pandemia",
                annotation_position="top right",
                annotation_font=dict(size=11, color=COLOR_ACCENT),
            )
    return fig


def yoy_growth_bars(national: pd.DataFrame) -> go.Figure:
    agg = national.dropna(subset=["crecimiento_interanual_pct"])
    bar_colors = [
        COLOR_GOLD if yr == NATIONALIZATION_YEAR else (COLOR_ACCENT if yr == PANDEMIC_YEAR else COLOR_PRIMARY)
        for yr in agg["anio"]
    ]
    max_yoy = float(agg["crecimiento_interanual_pct"].max()) if not agg.empty else 15.0
    min_yoy = min(0.0, float(agg["crecimiento_interanual_pct"].min()) * 1.15) if not agg.empty else 0.0

    fig = go.Figure(
        go.Bar(
            x=agg["anio"],
            y=agg["crecimiento_interanual_pct"],
            marker=dict(color=bar_colors, line=dict(width=0)),
            text=agg["crecimiento_interanual_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=10, color=COLOR_MUTED),
            hovertemplate="<b>Año %{x}</b><br>Variación interanual: %{y:.2f}%<extra></extra>",
        )
    )
    fig.update_layout(
        title="Crecimiento del parque respecto al año anterior (%)",
        xaxis_title="Año",
        yaxis_title="Crecimiento anual (%)",
    )
    style_editorial_figure(fig, height=395, has_legend=False)
    fig.update_yaxes(range=[min_yoy, max(max_yoy, 1.0) * 1.22])
    return fig


def regional_area(regional: pd.DataFrame) -> go.Figure:
    fig = px.area(
        regional,
        x="anio",
        y="vehiculos",
        color="region",
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_REST},
        labels={"anio": "Año", "vehiculos": "Vehículos registrados", "region": ""},
        title="Eje Troncal frente al resto del país",
    )
    style_editorial_figure(fig, height=395, has_legend=True)
    fig.update_layout(hovermode="x unified")
    return fig


def cagr_bars(cagr_df: pd.DataFrame, start_year: int, end_year: int) -> go.Figure:
    data = cagr_df.sort_values("CAGR Vehículos (%)", ascending=True)
    fig = px.bar(
        data,
        x="CAGR Vehículos (%)",
        y="Departamento",
        color="Región",
        orientation="h",
        text=data["CAGR Vehículos (%)"].map(lambda v: f"{v:.2f}%"),
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_REST},
        title=f"Crecimiento anual compuesto ({start_year}–{end_year})",
    )
    fig.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
    style_editorial_figure(fig, height=430, has_legend=True)
    fig.update_layout(xaxis_title="Crecimiento anual compuesto (%)", yaxis_title="")
    fig.update_xaxes(range=[0, max(float(data["CAGR Vehículos (%)"].max()), 0.1) * 1.22])
    return fig


def motorization_bars(cagr_df: pd.DataFrame, end_year: int) -> go.Figure:
    col = f"Motorización ({end_year})"
    data = cagr_df.sort_values(col, ascending=True)
    fig = px.bar(
        data,
        x=col,
        y="Departamento",
        color="Región",
        orientation="h",
        text=data[col].map(lambda v: f"{v:.1f}"),
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_REST},
        title=f"Motorización en {end_year} (veh. por 1,000 hab.)",
    )
    fig.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
    style_editorial_figure(fig, height=430, has_legend=True)
    fig.update_layout(xaxis_title="Vehículos por cada 1,000 habitantes", yaxis_title="")
    fig.update_xaxes(range=[0, float(data[col].max()) * 1.2])
    return fig


def gdp_vs_motorization_bubble(df_snap: pd.DataFrame, snap_year: int) -> go.Figure:
    x_min, x_max = float(df_snap["pib_per_capita_usd"].min()), float(df_snap["pib_per_capita_usd"].max())
    y_min, y_max = float(df_snap["tasa_motorizacion"].min()), float(df_snap["tasa_motorizacion"].max())
    x_pad = max((x_max - x_min) * 0.14, 200.0)
    y_pad = max((y_max - y_min) * 0.18, 20.0)

    fig = px.scatter(
        df_snap,
        x="pib_per_capita_usd",
        y="tasa_motorizacion",
        size="vehiculos",
        color="region",
        text="departamento",
        size_max=54,
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_REST},
        hover_data={
            "vehiculos": ":,",
            "poblacion": ":,",
            "pib_millones_usd": ":.1f",
            "pib_per_capita_usd": ":.0f",
            "tasa_motorizacion": ":.1f",
        },
        labels={
            "pib_per_capita_usd": "PIB per cápita (USD por habitante)",
            "tasa_motorizacion": "Tasa de motorización (vehículos / 1,000 hab.)",
            "region": "",
        },
        title=f"Ingreso por habitante y motorización en {snap_year} (el tamaño del círculo es el parque total)",
    )
    fig.update_traces(
        textposition="top center",
        cliponaxis=False,
        textfont=dict(size=11, color=COLOR_INK),
        marker=dict(opacity=0.86, line=dict(width=1.3, color=COLOR_SURFACE)),
    )
    style_editorial_figure(fig, height=440, has_legend=True)
    fig.update_xaxes(range=[max(0.0, x_min - x_pad), x_max + x_pad])
    fig.update_yaxes(range=[max(0.0, y_min - y_pad * 0.6), y_max + y_pad])
    return fig


def real_vs_predicted(pred_df: pd.DataFrame, model_label: str, test_label: str) -> go.Figure:
    max_val = float(max(pred_df["vehiculos"].max(), pred_df["predicho"].max())) * 1.08
    fig = px.scatter(
        pred_df,
        x="vehiculos",
        y="predicho",
        color="departamento",
        hover_data={"anio": True, "vehiculos": ":,", "predicho": ":,.0f"},
        color_discrete_map=DEPT_PALETTE,
        labels={
            "vehiculos": f"Vehículos reales ({test_label})",
            "predicho": "Vehículos estimados",
            "departamento": "Departamento",
            "anio": "Año",
        },
        title=f"Real frente a estimado con {model_label}",
    )
    fig.update_traces(marker=dict(size=9, opacity=0.88, line=dict(width=1, color=COLOR_SURFACE)))
    fig.add_shape(type="line", x0=0, y0=0, x1=max_val, y1=max_val, line=dict(color=COLOR_MUTED, dash="dash", width=1.4))
    style_editorial_figure(fig, height=465, has_legend=True)
    fig.update_layout(margin=dict(l=36, r=28, t=56, b=118))
    return fig


def department_error_bars(dept_err_df: pd.DataFrame, model_label: str) -> go.Figure:
    data = dept_err_df.sort_values("MAPE_pct", ascending=True)
    fig = px.bar(
        data,
        x="MAPE_pct",
        y="departamento",
        orientation="h",
        text=data["MAPE_pct"].map(lambda v: f"{v:.2f}%"),
        color="MAPE_pct",
        color_continuous_scale=[[0.0, COLOR_PRIMARY], [0.55, COLOR_GOLD], [1.0, COLOR_ACCENT]],
        labels={"MAPE_pct": "Error porcentual medio, MAPE (%)", "departamento": ""},
        title=f"Error medio por departamento (MAPE %), {model_label}",
    )
    fig.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=COLOR_INK))
    style_editorial_figure(fig, height=430, has_legend=False)
    fig.update_layout(coloraxis_showscale=False)
    fig.update_xaxes(range=[0, max(float(data["MAPE_pct"].max()) * 1.24, 1.0)])
    return fig


def coefficient_bars(top_coef: pd.DataFrame, model_label: str) -> go.Figure:
    fig = px.bar(
        top_coef,
        x="coeficiente",
        y="variable_es",
        orientation="h",
        labels={"coeficiente": "Impacto relativo (coeficiente estandarizado)", "variable_es": ""},
        title=f"Variables con más peso en {model_label}",
    )
    # Signo por color (azul positivo, naranja negativo): legible sobre fondo oscuro.
    fig.update_traces(marker_color=[COLOR_PRIMARY if v >= 0 else COLOR_ACCENT for v in top_coef["coeficiente"]])
    style_editorial_figure(fig, height=370, has_legend=False)
    return fig


def correlation_heatmap(analysis: CorrelationAnalysis, title: str) -> go.Figure:
    """Triángulo inferior de la matriz (sin la diagonal trivial), escala divergente centrada en 0."""
    labels = analysis.labels
    rows, cols = labels[1:], labels[:-1]
    z = analysis.matrix.loc[rows, cols].to_numpy(dtype=float)
    p = analysis.p_values.loc[rows, cols].to_numpy(dtype=float)
    n = analysis.n_obs.loc[rows, cols].to_numpy(dtype=float)
    mask = np.triu(np.ones_like(z, dtype=bool), k=1)  # celdas por encima de la diagonal del triángulo
    z = np.where(mask, np.nan, z)

    def stars(pv: float) -> str:
        return "" if np.isnan(pv) else "***" if pv < 0.01 else "**" if pv < 0.05 else "*" if pv < 0.10 else ""

    text = [
        ["" if np.isnan(z[i, j]) else f"{z[i, j]:+.2f}{stars(p[i, j])}" for j in range(len(cols))]
        for i in range(len(rows))
    ]
    p_txt = [
        ["" if np.isnan(p[i, j]) else ("p < 0.001" if p[i, j] < 0.001 else f"p = {p[i, j]:.3f}") for j in range(len(cols))]
        for i in range(len(rows))
    ]
    custom = np.dstack([np.array(p_txt, dtype=object), n.astype(int).astype(object)])

    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=cols,
            y=rows,
            zmin=-1,
            zmax=1,
            zmid=0,
            colorscale=DIVERGING_SCALE,
            xgap=3,
            ygap=3,
            hoverongaps=False,
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=12, family="Segoe UI, sans-serif"),
            customdata=custom,
            hovertemplate="<b>%{y} ↔ %{x}</b><br>r = %{z:+.3f}<br>%{customdata[0]}, n = %{customdata[1]}<extra></extra>",
            colorbar=dict(
                title=dict(text="r", side="top", font=dict(size=11, color=COLOR_MUTED)),
                tickvals=[-1, -0.5, 0, 0.5, 1],
                tickfont=dict(size=10, color=COLOR_MUTED),
                thickness=10,
                len=0.78,
                outlinewidth=0,
            ),
        )
    )
    fig.update_layout(title=title)
    style_editorial_figure(fig, height=500, has_legend=False)
    fig.update_xaxes(showgrid=False, tickangle=-30, side="bottom", linecolor="rgba(0,0,0,0)")
    fig.update_yaxes(showgrid=False, autorange="reversed", linecolor="rgba(0,0,0,0)")
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=32, r=24, t=64, b=40))
    return fig


def confusion_matrix_heatmap(report: GrowthClassificationReport, title: str) -> go.Figure:
    """Matriz de confusión: color = % de la fila (sensibilidad), texto = conteo y %."""
    m = report.matrix
    counts = m.to_numpy(dtype=float)
    row_tot = counts.sum(axis=1, keepdims=True)
    share = np.divide(counts, row_tot, out=np.zeros_like(counts), where=row_tot > 0)
    text = [
        [f"<b>{int(counts[i, j])}</b><br><span style='font-size:11px'>{share[i, j] * 100:.0f}% de la fila</span>" for j in range(counts.shape[1])]
        for i in range(counts.shape[0])
    ]
    x_labels = [f"{c} (estimado)" for c in m.columns]
    y_labels = [f"{c} (real)" for c in m.index]

    fig = go.Figure(
        go.Heatmap(
            z=share,
            x=x_labels,
            y=y_labels,
            zmin=0,
            zmax=1,
            colorscale=SEQUENTIAL_SCALE,
            xgap=4,
            ygap=4,
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=15, family="Segoe UI, sans-serif"),
            customdata=counts.astype(int),
            hovertemplate="Real <b>%{y}</b>, estimado <b>%{x}</b><br>%{customdata} casos (%{z:.0%} de la fila)<extra></extra>",
            showscale=False,
        )
    )
    # Contorno dorado sobre la diagonal (aciertos).
    for k in range(len(m)):
        fig.add_shape(
            type="rect",
            x0=k - 0.5,
            x1=k + 0.5,
            y0=k - 0.5,
            y1=k + 0.5,
            line=dict(color=COLOR_GOLD, width=2.5),
            fillcolor="rgba(0,0,0,0)",
            layer="above",
        )
    fig.update_layout(title=title)
    style_editorial_figure(fig, height=430, has_legend=False)
    fig.update_xaxes(showgrid=False, side="bottom", title_text="", linecolor="rgba(0,0,0,0)", tickfont=dict(size=12))
    fig.update_yaxes(showgrid=False, autorange="reversed", title_text="", linecolor="rgba(0,0,0,0)", tickfont=dict(size=12))
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=32, r=24, t=64, b=40))
    return fig


def scenario_sensitivity(
    curve: pd.DataFrame,
    *,
    central: float,
    baseline_gdp_pct: float,
    assumed_gdp_pct: float,
    assumed_value: float,
    target_year: int,
    department: str,
) -> go.Figure:
    """Vehículos proyectados según el crecimiento del PIB: escenario por elasticidades vs. pronóstico central."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=list(curve["pib_pct"]) + list(curve["pib_pct"][::-1]),
            y=list(curve["alto"]) + list(curve["bajo"][::-1]),
            fill="toself",
            fillcolor="rgba(79,155,232,0.16)",
            line=dict(width=0),
            hoverinfo="skip",
            name="Rango (IC 95% de β)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=curve["pib_pct"],
            y=curve["escenario"],
            mode="lines",
            line=dict(color=COLOR_PRIMARY, width=2.5),
            name="Escenario por elasticidades",
            hovertemplate="PIB %{x:+.1f}%<br><b>%{y:,.0f}</b> vehículos<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[curve["pib_pct"].min(), curve["pib_pct"].max()],
            y=[central, central],
            mode="lines",
            line=dict(color=COLOR_MUTED, width=1.6, dash="dash"),
            name="Pronóstico central (Lasso)",
            hovertemplate="Pronóstico central: <b>%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[assumed_gdp_pct],
            y=[assumed_value],
            mode="markers",
            marker=dict(size=11, color=COLOR_PRIMARY, line=dict(width=2, color=COLOR_SURFACE)),
            name="Tu supuesto",
            hovertemplate="Tu supuesto: PIB %{x:+.1f}%<br><b>%{y:,.0f}</b> vehículos<extra></extra>",
        )
    )
    fig.add_vline(
        x=baseline_gdp_pct,
        line_dash="dot",
        line_color=COLOR_GOLD,
        line_width=1.4,
        annotation_text=f"Ritmo reciente {baseline_gdp_pct:+.1f}%",
        annotation_position="top left",
        annotation_font=dict(size=11, color=COLOR_GOLD),
    )
    fig.update_layout(
        title=f"{department}: vehículos en {target_year} según el crecimiento del PIB",
        xaxis_title="Crecimiento supuesto del PIB (%)",
        yaxis_title=f"Vehículos en {target_year}",
        hovermode="closest",
    )
    style_editorial_figure(fig, height=420, has_legend=True)
    fig.update_xaxes(ticksuffix="%", zeroline=False)
    fig.update_yaxes(tickformat=",.0f")
    return fig
