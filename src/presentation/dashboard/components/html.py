"""Primitivas HTML reutilizables: estilos, tarjetas KPI, guías de lectura y encabezados."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from src.application.dto import Insight
from src.presentation.dashboard.components.icons import icon
from src.presentation.dashboard.styles import editorial_css

KpiCard = tuple[str, str, str, str, str]  # (etiqueta, valor, delta, clase tarjeta, clase delta)


def render_html(raw_html: str, *, container: Any = st) -> None:
    """Renderiza HTML eliminando sangrías y líneas vacías para evitar bloques <pre><code>."""
    compact = "\n".join(line.strip() for line in raw_html.splitlines() if line.strip())
    container.markdown(compact, unsafe_allow_html=True)


def inject_editorial_css() -> None:
    """Inyecta el sistema visual editorial y oculta controles técnicos ajenos al estudio."""
    # render_html compacta las líneas: una línea vacía cerraría el bloque HTML de Markdown.
    render_html(f"<style>\n{editorial_css()}\n</style>")


def section_heading(text: str, *, margin_top: bool = False) -> None:
    cls = "section-block spaced" if margin_top else "section-block"
    render_html(f'<div class="{cls}"><h2 class="section-heading">{html.escape(text)}</h2></div>')


def section_sub(text: str) -> None:
    render_html(f'<div class="section-sub">{html.escape(text)}</div>')


def _insight_items(insights: list[Insight]) -> str:
    return "".join(
        f'<div class="insight-item tone-{html.escape(i.tone)}">'
        f'<div class="insight-headline">{html.escape(i.headline)}</div>'
        f'<div class="insight-detail">{html.escape(i.detail)}</div>'
        f"</div>"
        for i in insights
    )


def render_chart_guide(
    rules: list[tuple[str, str]],
    *,
    insights: list[Insight] | None = None,
    container: Any = st,
    open_rules: bool = False,
) -> None:
    """Panel bajo cada gráfico: hallazgos calculados con los datos activos + guía de lectura.

    ``insights`` cambian con los filtros (cifras reales); ``rules`` explican cómo leer
    el gráfico ('Si observas X → significa Y') y se muestran plegables.
    """
    rules_html = "".join(
        f"<li><strong>{html.escape(cond)}:</strong> {html.escape(meaning)}</li>" for cond, meaning in rules
    )
    findings = ""
    if insights:
        findings = (
            '<div class="insight-eyebrow">Lo que muestran los datos</div>'
            f'<div class="insight-grid">{_insight_items(insights)}</div>'
        )
    how_to = ""
    if rules:
        open_attr = " open" if open_rules or not insights else ""
        how_to = (
            f'<details class="chart-howto"{open_attr}><summary>Cómo leer este gráfico</summary>'
            f'<ul class="chart-guide-list">{rules_html}</ul></details>'
        )
    render_html(f'<div class="chart-guide">{findings}{how_to}</div>', container=container)


def render_conclusion(insight: Insight | None, *, container: Any = st) -> None:
    """Conclusión destacada (callout editorial) calculada con los datos activos."""
    if insight is None:
        return
    render_html(
        f"""
        <div class="editorial-callout conclusion">
            <div class="callout-eyebrow">{html.escape(insight.headline)}</div>
            <div>{html.escape(insight.detail)}</div>
        </div>
        """,
        container=container,
    )


def render_cards_grid(
    cards: list[KpiCard],
    *,
    columns: int = 5,
    icons: list[str] | None = None,
    container: Any = st,
) -> None:
    """Fila de tarjetas con avatar (ícono o inicial de la etiqueta), título, valor y nota."""
    grid_cls = "kpi-grid-4" if columns == 4 else "kpi-grid"
    html_cards = []
    for idx, (label, value, delta, card_cls, delta_cls) in enumerate(cards):
        glyph = icon(icons[idx], size=20) if icons and idx < len(icons) else html.escape(label[:1].upper())
        delta_block = f'<div class="kpi-delta {delta_cls}">{html.escape(delta)}</div>' if delta else ""
        html_cards.append(
            f'<div class="kpi-card {card_cls}">'
            f'<div class="kpi-head"><span class="avatar">{glyph}</span>'
            f'<div class="kpi-label">{html.escape(label)}</div></div>'
            f'<div class="kpi-value">{html.escape(value)}</div>'
            f"{delta_block}"
            f"</div>"
        )
    render_html(f'<div class="{grid_cls}">{"".join(html_cards)}</div>', container=container)


def render_empty_state(title: str, message: str, *, container: Any = st) -> None:
    """Estado vacío centrado: qué falta y cómo resolverlo."""
    render_html(
        f"""
        <div class="empty-state">
            <div class="empty-icon"><span>{icon("filter", size=34, stroke=2)}</span></div>
            <h3>{html.escape(title)}</h3>
            <p>{html.escape(message)}</p>
        </div>
        """,
        container=container,
    )
