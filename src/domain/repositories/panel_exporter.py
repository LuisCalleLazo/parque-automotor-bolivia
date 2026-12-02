"""Contrato para exportar el panel procesado a un formato de intercambio (p. ej. CSV)."""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class PanelExporter(ABC):
    """Puerto de salida usado para mantener compatibles los notebooks (CSV procesado)."""

    @abstractmethod
    def export(self, panel: pd.DataFrame) -> str:
        """Exporta el panel y devuelve la ubicación del artefacto generado."""
