"""Punto de entrada del dashboard Streamlit: Parque Automotor de Bolivia.

Ejecutar desde la raíz del proyecto:
    streamlit run src/presentation/streamlit_app.py

Esta capa solo orquesta la interfaz: obtiene datos y resultados a través de los
casos de uso (``src.presentation.dashboard.state``) y nunca accede a MongoDB.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402

from src.application.services.analytics_service import compute_kpis, filter_panel  # noqa: E402
from src.core.config import get_settings  # noqa: E402
from src.core.exceptions import AppError, ConfigurationError  # noqa: E402
from src.presentation.dashboard import state  # noqa: E402
from src.presentation.dashboard.components.data_panel import render_data_panel  # noqa: E402
from src.presentation.dashboard.components.html import inject_editorial_css  # noqa: E402
from src.presentation.dashboard.components.layout import (  # noqa: E402
    render_hero,
    render_kpis,
    render_sidebar_filters,
)
from src.presentation.dashboard.pages import departments, gallery, modeling, overview  # noqa: E402
from src.presentation.dashboard.pages import data_explorer  # noqa: E402


def _page_title() -> str:
    try:
        return get_settings().app_name
    except ConfigurationError:
        return "Parque Automotor de Bolivia"


def _render_fatal(exc: AppError, *, debug: bool) -> None:
    st.error(f"**{exc.message}**")
    if exc.details:
        st.caption(exc.details)
    if isinstance(exc, ConfigurationError):
        st.info("Copia `.env.example` como `.env`, ajusta los valores y reinicia la aplicación.")
    if debug:
        st.exception(exc)
    if st.button("Reintentar", type="primary"):
        state.reset_initialization()
        st.rerun()


def main() -> None:
    st.set_page_config(page_title=_page_title(), layout="wide", initial_sidebar_state="expanded")
    inject_editorial_css()

    debug = False
    try:
        settings = get_settings()
        debug = settings.debug
        init = state.initialize()
        if init.initial_sync is not None and not st.session_state.get("initial_sync_notified"):
            st.session_state["initial_sync_notified"] = True
            st.toast(f"Carga inicial completada en MongoDB: {init.initial_sync.summary()}.")
        version = state.current_data_version()
        df_full = state.load_panel(version)
    except AppError as exc:
        _render_fatal(exc, debug=debug)
        return

    if df_full.empty:
        st.warning(
            "La base de datos está vacía. Ejecuta una sincronización desde **Gestión de datos (MongoDB)** "
            "en la barra lateral (AUTO_SYNC_DATA está deshabilitado)."
        )
        render_data_panel(manual_sync_enabled=settings.enable_manual_sync, default_mode=settings.data_sync_mode)
        return

    container = state.get_container()
    n_figures = len(container.figure_catalog.available())
    render_hero(df_full, n_figures=n_figures)
    filters = render_sidebar_filters(df_full)
    render_data_panel(manual_sync_enabled=settings.enable_manual_sync, default_mode=settings.data_sync_mode)

    if not filters.departments:
        st.warning("Selecciona al menos un departamento en el panel lateral para visualizar los resultados.")
        return

    df_filtered = filter_panel(df_full, filters.departments, filters.start_year, filters.end_year)
    render_kpis(compute_kpis(df_full, df_filtered, filters.start_year, filters.end_year))

    tab_overview, tab_depts, tab_models, tab_gallery, tab_data = st.tabs(
        [
            "Panorama y Evolución",
            "Análisis Departamental",
            "Modelado y Simulador",
            f"Galería del Proyecto ({n_figures})",
            "Datos y Metodología",
        ]
    )

    with tab_overview:
        overview.render(df_full, df_filtered, filters.start_year, filters.end_year, filters.show_breaks)

    with tab_depts:
        departments.render(df_filtered, filters.start_year, filters.end_year)

    with tab_models:
        try:
            modeling.render(df_full, state.load_benchmarks(version), container.modeling_service)
        except AppError as exc:
            st.error(exc.message)

    with tab_gallery:
        gallery.render(container.figure_catalog)

    with tab_data:
        try:
            status = state.dataset_status()
        except AppError:
            status = None
        data_explorer.render(df_full, df_filtered, status)


if __name__ == "__main__":
    main()
