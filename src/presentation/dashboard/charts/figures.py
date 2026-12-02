"""Constructores de figuras Plotly del dashboard (reciben datos ya calculados)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.domain.entities.department import REGION_EJE_TRONCAL, REGION_RESTO
from src.presentation.dashboard.charts.base import style_editorial_figure
from src.presentation.dashboard.styles import (
    COLOR_ACCENT,
    COLOR_CLAY,
    COLOR_GOLD,
    COLOR_INK,
    COLOR_MUTED,
    COLOR_PRIMARY,
    COLOR_SAND,
    DEPT_PALETTE,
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
        title=f"Evolución por departamento · {metric_label} ({start_year}–{end_year})",
    )
    fig.update_traces(line=dict(width=2.3), marker=dict(size=5))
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
                annotation_text="2011 · Ley 133 (Nacionalización)",
                annotation_position="top left",
                annotation_font=dict(size=11, color=COLOR_GOLD),
            )
        if start_year <= PANDEMIC_YEAR <= end_year:
            fig.add_vline(
                x=PANDEMIC_YEAR,
                line_dash="dot",
                line_color=COLOR_ACCENT,
                line_width=1.6,
                annotation_text="2020 · Pandemia COVID-19",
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
        title="Variación interanual del parque automotor (%)",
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
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_SAND},
        labels={"anio": "Año", "vehiculos": "Vehículos registrados", "region": ""},
        title="Participación nacional · Eje Troncal frente al Resto del país",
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
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_CLAY},
        title=f"Velocidad de crecimiento anual — CAGR ({start_year}–{end_year})",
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
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_ACCENT},
        title=f"Tasa de motorización en {end_year} (vehículos por 1,000 hab.)",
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
        color_discrete_map={REGION_EJE_TRONCAL: COLOR_PRIMARY, REGION_RESTO: COLOR_ACCENT},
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
        title=f"PIB per cápita frente a motorización ({snap_year}) · El tamaño del círculo indica el parque total",
    )
    fig.update_traces(
        textposition="top center",
        cliponaxis=False,
        textfont=dict(size=11, color=COLOR_INK),
        marker=dict(opacity=0.86, line=dict(width=1.3, color="#FFFFFF")),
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
        title=f"Real frente a estimado · {model_label}",
    )
    fig.update_traces(marker=dict(size=9, opacity=0.88, line=dict(width=1, color="#FFFFFF")))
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
        labels={"MAPE_pct": "Error porcentual medio — MAPE (%)", "departamento": ""},
        title=f"Error MAPE (%) por departamento · {model_label}",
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
        color="coeficiente",
        color_continuous_scale=[[0.0, COLOR_ACCENT], [0.5, "#E8E3D9"], [1.0, COLOR_PRIMARY]],
        color_continuous_midpoint=0,
        labels={"coeficiente": "Impacto relativo (coeficiente estandarizado)", "variable_es": ""},
        title=f"Factores con mayor peso en la fórmula · {model_label}",
    )
    style_editorial_figure(fig, height=370, has_legend=False)
    fig.update_layout(coloraxis_showscale=False)
    return fig
