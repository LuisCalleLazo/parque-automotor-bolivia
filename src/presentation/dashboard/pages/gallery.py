"""Pestaña 4: Galería curada con las figuras oficiales generadas por los notebooks."""

from __future__ import annotations

import html

import streamlit as st

from src.application.services.figure_catalog import CATEGORY_EDA, CATEGORY_MODELING, FigureCatalogService
from src.domain.entities.figure import FigureSpec
from src.presentation.dashboard.components.html import render_html, section_heading


def _render_figure_card(spec: FigureSpec) -> None:
    """Tarjeta curada con guía clara y descarga en 300 DPI."""
    if spec.path is None:
        return
    badge_cls = "eda" if spec.category == CATEGORY_EDA else "mod"
    render_html(
        f"""
        <div class="gallery-card">
            <span class="phase-badge {badge_cls}">{html.escape(spec.phase)} · {html.escape(spec.category)}</span>
            <div class="gallery-title">{html.escape(spec.title)}</div>
            <p class="gallery-desc">{html.escape(spec.description)}</p>
            <p class="gallery-how"><strong>Cómo leerlo:</strong> {html.escape(spec.how_to_read)}</p>
            <p class="gallery-highlight"><strong>Qué significa en Bolivia:</strong> {html.escape(spec.highlight)}</p>
        </div>
        """
    )
    st.image(str(spec.path), width="stretch")
    st.download_button(
        label="Descargar en alta resolución (PNG · 300 DPI)",
        data=spec.path.read_bytes(),
        file_name=spec.filename,
        mime="image/png",
        key=f"dl_{spec.filename}",
    )
    render_html("<div style='margin-bottom: 1.35rem;'></div>")


def render(catalog: FigureCatalogService) -> None:
    figures = catalog.available()
    eda_count = sum(1 for f in figures if f.category == CATEGORY_EDA)
    mod_count = sum(1 for f in figures if f.category == CATEGORY_MODELING)

    section_heading("Galería oficial de visualizaciones del estudio", kicker="Archivo visual")
    render_html(
        f"""
        <div class="editorial-callout accent">
            <strong>Colección completa ({len(figures)} gráficos en 300 DPI):</strong>
            Reúne las <strong>{eda_count} figuras de Análisis Exploratorio</strong> y las
            <strong>{mod_count} figuras de Modelado e Interpretabilidad</strong> generadas en los notebooks.
            Cada tarjeta explica en palabras sencillas <strong>cómo leer el gráfico</strong> y <strong>qué significa el hallazgo</strong>.
        </div>
        """
    )

    f_col1, f_col2, f_col3 = st.columns([2.1, 1.9, 1.3], gap="medium")
    cat_filter = f_col1.radio(
        "Filtrar por etapa",
        options=[f"Todos ({len(figures)})", f"{CATEGORY_EDA} ({eda_count})", f"{CATEGORY_MODELING} ({mod_count})"],
        horizontal=True,
    )
    search_q = f_col2.text_input("Buscar por tema o palabra clave", placeholder="Ej. VIF, SHAP, CAGR, 2011, residuos...")
    layout_mode = f_col3.radio("Tamaño de vista", options=["2 columnas", "1 columna (ampliada)"], horizontal=True)

    category = CATEGORY_EDA if cat_filter.startswith("EDA") else CATEGORY_MODELING if cat_filter.startswith("Modelado") else None
    filtered = FigureCatalogService.filter(figures, category=category, query=search_q)

    if not filtered:
        st.warning("No se encontraron gráficos que coincidan con el criterio de búsqueda.")
        return

    st.caption(f"Mostrando {len(filtered)} de {len(figures)} figuras oficiales.")

    if layout_mode.startswith("1 columna"):
        for spec in filtered:
            _render_figure_card(spec)
        return

    for idx in range(0, len(filtered), 2):
        cols = st.columns(2, gap="large")
        with cols[0]:
            _render_figure_card(filtered[idx])
        if idx + 1 < len(filtered):
            with cols[1]:
                _render_figure_card(filtered[idx + 1])
