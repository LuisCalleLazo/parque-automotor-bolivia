"""Exportador del panel procesado a CSV (mantiene compatibles los notebooks)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.logging import get_logger
from src.domain.repositories.panel_exporter import PanelExporter
from src.domain.services.panel_rules import PANEL_COLUMNS

logger = get_logger(__name__)


class CsvPanelExporter(PanelExporter):
    def __init__(self, path: Path) -> None:
        self._path = path

    def export(self, panel: pd.DataFrame) -> str:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            panel.loc[:, list(PANEL_COLUMNS)].to_csv(self._path, index=False, encoding="utf-8")
        except OSError as exc:
            # El CSV es un artefacto auxiliar: su fallo no debe invalidar la sincronización.
            logger.warning("No se pudo exportar el CSV procesado a %s: %s", self._path, exc)
            return ""
        return str(self._path)
