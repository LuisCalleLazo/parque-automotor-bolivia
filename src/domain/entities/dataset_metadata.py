"""Entidades de metadatos y trazabilidad de las sincronizaciones del dataset."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SyncStats:
    """Conteo de operaciones realizadas en una sincronización."""

    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0

    @property
    def total_processed(self) -> int:
        return self.inserted + self.updated + self.unchanged

    @property
    def has_changes(self) -> bool:
        return (self.inserted + self.updated + self.deleted) > 0


@dataclass(frozen=True, slots=True)
class SyncRun:
    """Registro histórico de una ejecución de sincronización."""

    started_at: datetime
    finished_at: datetime
    mode: str
    trigger: str
    stats: SyncStats
    source_fingerprints: dict[str, str]

    @property
    def duration_seconds(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()


@dataclass(frozen=True, slots=True)
class DatasetMetadata:
    """Estado persistido del dataset (una entrada por dataset lógico)."""

    dataset_id: str
    record_count: int
    data_version: str
    schema_version: int
    source_fingerprints: dict[str, str]
    created_at: datetime
    last_sync_at: datetime
    year_min: int | None = None
    year_max: int | None = None
    departments: tuple[str, ...] = ()
    last_run: SyncRun | None = None
    history: tuple[SyncRun, ...] = field(default_factory=tuple)
