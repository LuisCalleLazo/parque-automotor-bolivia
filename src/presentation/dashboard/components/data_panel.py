"""Panel lateral de gestión de datos: estado de MongoDB y sincronización manual."""

from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone

import streamlit as st

from src.core.exceptions import AppError
from src.presentation.dashboard import state
from src.presentation.dashboard.components.html import render_html

# Bolivia (BOT) usa UTC−4 todo el año, sin horario de verano.
_LOCAL_TZ = timezone(timedelta(hours=-4), name="BOT")
_MODE_LABELS = {
    "incremental": "Incremental (solo nuevos y modificados)",
    "full": "Completa (además elimina registros ausentes en la fuente)",
}


def _fmt_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    return value.astimezone(_LOCAL_TZ).strftime("%d/%m/%Y %H:%M")


def render_data_panel(*, manual_sync_enabled: bool, default_mode: str) -> None:
    """Muestra el estado del dataset y, si está habilitado, el botón de sincronización."""
    with st.sidebar.expander("Gestión de datos (MongoDB)", expanded=False):
        try:
            status = state.dataset_status()
        except AppError as exc:
            st.error(exc.message)
            return

        meta = status.metadata
        if status.sources_changed:
            dot_cls, label = "warn", "Las fuentes Excel cambiaron desde la última sincronización"
        else:
            dot_cls, label = "", "Datos sincronizados con las fuentes"
        render_html(f'<div class="data-status"><span class="dot {dot_cls}"></span>{html.escape(label)}</div>')

        years = f"{meta.year_min}–{meta.year_max}" if meta and meta.year_min else "—"
        last = meta.last_run if meta else None
        last_stats = (
            f"+{last.stats.inserted} / ~{last.stats.updated} / ={last.stats.unchanged}" if last else "—"
        )
        render_html(
            f"""
            <div class="data-status-grid">
                <span>Registros</span><strong>{status.record_count:,}</strong>
                <span>Cobertura</span><strong>{html.escape(years)}</strong>
                <span>Última sincronización</span><strong>{_fmt_dt(meta.last_sync_at if meta else None)}</strong>
                <span>Último resultado</span><strong>{html.escape(last_stats)}</strong>
            </div>
            """
        )
        st.caption("Resultado: +nuevos / ~actualizados / =sin cambios.")

        if not status.sources_available:
            st.warning("No se encuentran los archivos Excel originales en DATA_SOURCE_PATH.")
            return
        if not manual_sync_enabled:
            st.caption("La sincronización manual está deshabilitada (ENABLE_MANUAL_SYNC=false).")
            return

        modes = list(_MODE_LABELS)
        mode = st.radio(
            "Modo de sincronización",
            options=modes,
            index=modes.index(default_mode) if default_mode in modes else 0,
            format_func=_MODE_LABELS.__getitem__,
            key="sync_mode",
        )
        if st.button("Sincronizar ahora", type="primary", width="stretch", key="sync_now"):
            with st.spinner("Leyendo fuentes, validando y sincronizando con MongoDB..."):
                try:
                    report = state.run_manual_sync(mode)
                except AppError as exc:
                    st.error(f"{exc.message}")
                    if exc.details:
                        st.caption(exc.details)
                    return
            st.session_state["last_sync_message"] = (
                f"Sincronización {report.mode} completada: {report.summary()} ({report.duration_seconds:.1f} s)."
            )
            st.rerun()

        message = st.session_state.pop("last_sync_message", None)
        if message:
            st.success(message)
