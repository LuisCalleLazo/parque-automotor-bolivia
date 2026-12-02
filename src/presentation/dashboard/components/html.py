"""Primitivas HTML reutilizables: estilos, tarjetas KPI, guías de lectura y encabezados."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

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
    style = ' style="margin-top:0.4rem;"' if margin_top else ""
    render_html(f'<div class="section-heading"{style}>{html.escape(text)}</div>')


def section_sub(text: str) -> None:
    render_html(f'<div class="section-sub">{html.escape(text)}</div>')


def render_chart_guide(rules: list[tuple[str, str]], *, container: Any = st) -> None:
    """Guía breve y cotidiana debajo de cada gráfico ('Si observas X -> significa Y')."""
    items_html = "".join(
        f"<li><strong>{html.escape(cond)}:</strong> {html.escape(meaning)}</li>" for cond, meaning in rules
    )
    render_html(
        f"""
        <div class="chart-guide">
            <div class="chart-guide-title">Cómo leer este gráfico</div>
            <ul class="chart-guide-list">{items_html}</ul>
        </div>
        """,
        container=container,
    )


def render_cards_grid(cards: list[KpiCard], *, columns: int = 5, container: Any = st) -> None:
    """Fila de tarjetas métricas sin truncar títulos ni desbordar HTML."""
    grid_cls = "kpi-grid-4" if columns == 4 else "kpi-grid"
    html_cards = []
    for label, value, delta, card_cls, delta_cls in cards:
        delta_block = f'<div class="kpi-delta {delta_cls}">{html.escape(delta)}</div>' if delta else ""
        html_cards.append(
            f'<div class="kpi-card {card_cls}">'
            f'<div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{html.escape(value)}</div>'
            f"{delta_block}"
            f"</div>"
        )
    render_html(f'<div class="{grid_cls}">{"".join(html_cards)}</div>', container=container)
