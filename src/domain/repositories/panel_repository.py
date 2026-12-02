"""Contrato de persistencia de los registros del panel."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from datetime import datetime

from src.domain.entities.panel_record import NaturalKey, PanelRecord


class PanelRepository(ABC):
    """Puerto de salida para almacenar y consultar ``PanelRecord``.

    Las implementaciones deben garantizar unicidad por clave natural
    ``(departamento, anio)`` (p. ej. mediante un índice único).
    """

    @abstractmethod
    def ensure_schema(self) -> None:
        """Crea índices/estructuras necesarias (idempotente)."""

    @abstractmethod
    def count(self) -> int:
        """Número total de registros almacenados."""

    @abstractmethod
    def get_all(self) -> list[PanelRecord]:
        """Todos los registros ordenados por ``(departamento, anio)``."""

    @abstractmethod
    def get_content_hashes(self) -> dict[NaturalKey, tuple[str, int]]:
        """Mapa ``clave natural -> (content_hash, schema_version)`` de lo ya persistido."""

    @abstractmethod
    def upsert_many(
        self,
        records: Sequence[PanelRecord],
        *,
        timestamp: datetime,
        source: str,
    ) -> tuple[int, int]:
        """Inserta o actualiza por clave natural. Retorna ``(insertados, actualizados)``.

        Debe preservar ``created_at`` de los registros existentes y fijar
        ``updated_at = timestamp`` en los registros escritos.
        """

    @abstractmethod
    def delete_by_keys(self, keys: Iterable[NaturalKey]) -> int:
        """Elimina registros por clave natural. Retorna cuántos se eliminaron."""
