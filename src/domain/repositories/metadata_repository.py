"""Contrato de persistencia de metadatos y trazabilidad del dataset."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.entities.dataset_metadata import DatasetMetadata, SyncRun


class MetadataRepository(ABC):
    """Puerto de salida para el estado de sincronización de cada dataset."""

    @abstractmethod
    def ensure_schema(self) -> None:
        """Crea índices/estructuras necesarias (idempotente)."""

    @abstractmethod
    def get(self, dataset_id: str) -> DatasetMetadata | None:
        """Metadatos del dataset o ``None`` si nunca se sincronizó."""

    @abstractmethod
    def record_sync(
        self,
        *,
        dataset_id: str,
        run: SyncRun,
        record_count: int,
        data_version: str,
        schema_version: int,
        year_min: int | None,
        year_max: int | None,
        departments: tuple[str, ...],
    ) -> DatasetMetadata:
        """Persiste el resultado de una sincronización y devuelve el estado actualizado."""
