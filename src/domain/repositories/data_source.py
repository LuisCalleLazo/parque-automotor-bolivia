"""Contrato de las fuentes originales de datos (p. ej. archivos Excel oficiales)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class RawPanelExtraction:
    """Resultado de la extracción de las fuentes originales.

    - ``base_panel``: columnas ``departamento, anio, vehiculos, poblacion, pib_miles_usd``
      (intersección exacta de las tres fuentes).
    - ``national_totals``: columnas ``anio, total_nacional_excel`` para auditoría cruzada.
    """

    base_panel: pd.DataFrame
    national_totals: pd.DataFrame
    source_fingerprints: dict[str, str]


class PanelDataSource(ABC):
    """Puerto de entrada de datos crudos."""

    @abstractmethod
    def describe(self) -> str:
        """Descripción corta de la fuente (para logs y trazabilidad)."""

    @abstractmethod
    def fingerprints(self) -> dict[str, str]:
        """Huella del contenido de cada archivo fuente (detecta modificaciones baratamente)."""

    @abstractmethod
    def extract(self) -> RawPanelExtraction:
        """Lee, limpia y cruza las fuentes en un panel base tidy."""
