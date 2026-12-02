"""Contrato de almacenamiento de artefactos de modelado (modelos entrenados)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ModelArtifactStore(ABC):
    """Puerto de salida para cachear benchmarks/modelos entrenados por huella de datos."""

    @abstractmethod
    def load(self, fingerprint: str) -> dict[str, Any] | None:
        """Devuelve el artefacto si existe y corresponde a ``fingerprint``; si no, ``None``."""

    @abstractmethod
    def save(self, fingerprint: str, payload: dict[str, Any]) -> None:
        """Persiste el artefacto asociado a ``fingerprint``."""
