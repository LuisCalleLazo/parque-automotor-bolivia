"""Estilo editorial unificado para las figuras Plotly."""

from __future__ import annotations

import plotly.graph_objects as go

from src.presentation.dashboard.styles import COLOR_BORDER, COLOR_GRID, COLOR_INK, COLOR_MUTED, COLOR_PRIMARY

PLOTLY_CONFIG: dict[str, object] = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d",
        "autoScale2d",
        "hoverClosestCartesian",
        "hoverCompareCartesian",
        "toggleSpikelines",
    ],
}


def style_editorial_figure(fig: go.Figure, height: int = 420, *, has_legend: bool = True) -> go.Figure:
    """Aplica estilo editorial unificado y ubica la leyenda abajo para evitar solapamientos."""
    bottom_margin = 88 if has_legend else 42
    fig.update_layout(
        font=dict(family="Segoe UI, -apple-system, Roboto, Helvetica Neue, sans-serif", color=COLOR_INK, size=12),
        title=dict(
            font=dict(size=15, color=COLOR_INK, family="Segoe UI, -apple-system, Roboto, sans-serif", weight=600),
            x=0.01,
            xanchor="left",
            pad=dict(b=12),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=32, r=28, t=56, b=bottom_margin),
        hoverlabel=dict(
            bgcolor="#3A3A3A",
            bordercolor="#4A4A4A",
            align="left",
            font=dict(color="#FFFFFF", size=12, family="Segoe UI, sans-serif"),
        ),
        modebar=dict(bgcolor="rgba(0,0,0,0)", color="#8A8A8A", activecolor=COLOR_PRIMARY),
        hoverdistance=24,
        showlegend=has_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.2,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=COLOR_MUTED),
            title_text="",
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        linecolor=COLOR_BORDER,
        tickfont=dict(color=COLOR_MUTED, size=11),
        title_font=dict(color=COLOR_MUTED, size=12),
    )
    fig.update_yaxes(
        showgrid=True,
        automargin=True,
        gridcolor=COLOR_GRID,
        gridwidth=1,
        zeroline=False,
        linecolor=COLOR_BORDER,
        tickfont=dict(color=COLOR_MUTED, size=11),
        title_font=dict(color=COLOR_MUTED, size=12),
    )
    return fig
