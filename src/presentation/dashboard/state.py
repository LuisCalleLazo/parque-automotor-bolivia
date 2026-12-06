"""Acceso a la capa de aplicación con caché de Streamlit.

Estrategia para evitar consultas innecesarias a MongoDB:

* ``current_data_version``: lee un único documento de metadatos y se cachea con
  TTL (``CACHE_TTL_SECONDS``); así otras instancias/servidores que sincronicen
  se detectan sin consultar la colección completa en cada interacción.
* ``load_panel(version)``: la colección completa solo se lee cuando cambia la
  versión de datos (la versión es la clave del caché).
* ``load_benchmarks(version)``: modelos entrenados por versión de datos, con
  persistencia adicional en disco (``models/``) entre reinicios.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.dto import DatasetStatus, InitializationResult, ModelingBenchmarks, SyncReport
from src.application.services.econometrics_service import ElasticityModel, estimate_income_elasticity
from src.container import AppContainer, build_container
from src.core.config import get_settings
from src.core.exceptions import ConfigurationError


def _cache_ttl() -> int:
    try:
        return get_settings().cache_ttl_seconds
    except ConfigurationError:
        return 300


_TTL = _cache_ttl()


@st.cache_resource(show_spinner=False)
def get_container() -> AppContainer:
    """Contenedor de dependencias único por proceso (incluye el pool de MongoDB)."""
    return build_container()


@st.cache_resource(show_spinner="Conectando con MongoDB y verificando los datos almacenados...")
def initialize() -> InitializationResult:
    """Se ejecuta una sola vez por proceso. Si falla, no se cachea y se reintenta."""
    return get_container().initialize_data.execute()


@st.cache_data(ttl=_TTL, show_spinner=False)
def current_data_version() -> str:
    return get_container().get_panel_data.current_version()


@st.cache_data(show_spinner="Cargando el panel desde MongoDB...", max_entries=3)
def load_panel(version: str) -> pd.DataFrame:  # noqa: ARG001 - la versión es la clave del caché
    return get_container().get_panel_data.execute().frame


@st.cache_resource(show_spinner="Cargando modelos validados (Experimentos A y B)...", max_entries=2)
def load_benchmarks(version: str) -> ModelingBenchmarks:
    return get_container().modeling_service.get_benchmarks(load_panel(version))


@st.cache_data(show_spinner=False, max_entries=4)
def load_elasticity(version: str) -> ElasticityModel:
    """Modelo de elasticidades (rápido de estimar); se recalcula solo si cambian los datos."""
    return estimate_income_elasticity(load_panel(version))


@st.cache_data(ttl=_TTL, show_spinner=False)
def dataset_status() -> DatasetStatus:
    return get_container().get_dataset_status.execute()


def run_manual_sync(mode: str) -> SyncReport:
    """Sincronización solicitada desde el dashboard; invalida los cachés dependientes."""
    report = get_container().sync_panel_data.execute(mode=mode, trigger="dashboard")  # type: ignore[arg-type]
    current_data_version.clear()
    dataset_status.clear()
    return report


def reset_initialization() -> None:
    initialize.clear()
    current_data_version.clear()
    dataset_status.clear()
