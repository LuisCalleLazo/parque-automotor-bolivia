"""Repositorio MongoDB de metadatos del dataset (estado, huellas de fuentes e historial)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from src.core.constants import SYNC_HISTORY_LIMIT
from src.core.exceptions import PersistenceError
from src.domain.entities.dataset_metadata import DatasetMetadata, SyncRun, SyncStats
from src.domain.repositories.metadata_repository import MetadataRepository


def _aware(value: Any) -> datetime:
    """Normaliza fechas a UTC con zona (mongomock/drivers antiguos devuelven naive)."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime.fromtimestamp(0, tz=UTC)


def _run_to_doc(run: SyncRun) -> dict[str, Any]:
    return {
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "mode": run.mode,
        "trigger": run.trigger,
        "stats": {
            "inserted": run.stats.inserted,
            "updated": run.stats.updated,
            "unchanged": run.stats.unchanged,
            "deleted": run.stats.deleted,
        },
        "source_fingerprints": dict(run.source_fingerprints),
    }


def _doc_to_run(doc: dict[str, Any]) -> SyncRun:
    stats = doc.get("stats", {})
    return SyncRun(
        started_at=_aware(doc.get("started_at")),
        finished_at=_aware(doc.get("finished_at")),
        mode=str(doc.get("mode", "")),
        trigger=str(doc.get("trigger", "")),
        stats=SyncStats(
            inserted=int(stats.get("inserted", 0)),
            updated=int(stats.get("updated", 0)),
            unchanged=int(stats.get("unchanged", 0)),
            deleted=int(stats.get("deleted", 0)),
        ),
        source_fingerprints=dict(doc.get("source_fingerprints", {})),
    )


class MongoMetadataRepository(MetadataRepository):
    def __init__(self, collection: Collection[Any]) -> None:
        self._col = collection

    def ensure_schema(self) -> None:
        # ``_id`` = dataset_id ya es único; no se requieren índices adicionales.
        return None

    def get(self, dataset_id: str) -> DatasetMetadata | None:
        try:
            doc = self._col.find_one({"_id": dataset_id})
        except PyMongoError as exc:
            raise PersistenceError("No se pudieron leer los metadatos.", details=str(exc)) from exc
        if doc is None:
            return None
        history = tuple(_doc_to_run(h) for h in doc.get("history", []))
        return DatasetMetadata(
            dataset_id=str(doc["_id"]),
            record_count=int(doc.get("record_count", 0)),
            data_version=str(doc.get("data_version", "")),
            schema_version=int(doc.get("schema_version", 0)),
            source_fingerprints=dict(doc.get("source_fingerprints", {})),
            created_at=_aware(doc.get("created_at")),
            last_sync_at=_aware(doc.get("last_sync_at")),
            year_min=doc.get("year_min"),
            year_max=doc.get("year_max"),
            departments=tuple(doc.get("departments", ())),
            last_run=history[-1] if history else None,
            history=history,
        )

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
        try:
            self._col.update_one(
                {"_id": dataset_id},
                {
                    "$set": {
                        "record_count": record_count,
                        "data_version": data_version,
                        "schema_version": schema_version,
                        "source_fingerprints": dict(run.source_fingerprints),
                        "last_sync_at": run.finished_at,
                        "year_min": year_min,
                        "year_max": year_max,
                        "departments": list(departments),
                    },
                    "$setOnInsert": {"created_at": run.started_at},
                    "$push": {"history": {"$each": [_run_to_doc(run)], "$slice": -SYNC_HISTORY_LIMIT}},
                },
                upsert=True,
            )
        except PyMongoError as exc:
            raise PersistenceError("No se pudieron guardar los metadatos de sincronización.", details=str(exc)) from exc

        metadata = self.get(dataset_id)
        if metadata is None:  # pragma: no cover - el upsert anterior lo garantiza
            raise PersistenceError("Los metadatos no quedaron registrados.")
        return metadata
