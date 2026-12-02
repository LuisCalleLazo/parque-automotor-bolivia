"""Repositorio MongoDB de ``PanelRecord`` con unicidad por clave natural y upserts masivos.

Esquema de cada documento de la colección ``MONGO_COLLECTION_DATA``::

    {
        "_id": ObjectId,
        "departamento": "La Paz", "anio": 2024,        # clave natural (índice único)
        "vehiculos": ..., "poblacion": ..., ...,        # valores del panel
        "content_hash": "sha256 de los valores",       # solo detección de cambios
        "schema_version": 1,
        "source": "excel:...",
        "created_at": datetime, "updated_at": datetime
    }
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from pymongo import ASCENDING, UpdateOne
from pymongo.collection import Collection
from pymongo.errors import BulkWriteError, PyMongoError

from src.core.constants import PANEL_SCHEMA_VERSION
from src.core.exceptions import PersistenceError
from src.core.logging import get_logger
from src.domain.entities.panel_record import NaturalKey, PanelRecord
from src.domain.repositories.panel_repository import PanelRepository

logger = get_logger(__name__)

UNIQUE_INDEX_NAME = "uq_departamento_anio"
_DUPLICATE_KEY = 11000


class MongoPanelRepository(PanelRepository):
    def __init__(self, collection: Collection[Any]) -> None:
        self._col = collection

    # ------------------------------------------------------------------ Esquema
    def ensure_schema(self) -> None:
        try:
            self._col.create_index(
                [("departamento", ASCENDING), ("anio", ASCENDING)], unique=True, name=UNIQUE_INDEX_NAME
            )
            self._col.create_index([("anio", ASCENDING)], name="ix_anio")
        except PyMongoError as exc:
            raise PersistenceError("No se pudieron crear los índices del panel.", details=str(exc)) from exc

    # ------------------------------------------------------------------ Lectura
    def count(self) -> int:
        try:
            return int(self._col.count_documents({}))
        except PyMongoError as exc:
            raise PersistenceError("No se pudo contar los registros del panel.", details=str(exc)) from exc

    def get_all(self) -> list[PanelRecord]:
        projection = {name: 1 for name in PanelRecord.field_names()} | {"_id": 0}
        try:
            cursor = self._col.find({}, projection).sort([("departamento", ASCENDING), ("anio", ASCENDING)])
            return [PanelRecord.from_mapping(doc) for doc in cursor]
        except PyMongoError as exc:
            raise PersistenceError("No se pudo leer el panel desde MongoDB.", details=str(exc)) from exc

    def get_content_hashes(self) -> dict[NaturalKey, tuple[str, int]]:
        projection = {"departamento": 1, "anio": 1, "content_hash": 1, "schema_version": 1, "_id": 0}
        try:
            return {
                (str(doc["departamento"]), int(doc["anio"])): (
                    str(doc.get("content_hash", "")),
                    int(doc.get("schema_version", 0)),
                )
                for doc in self._col.find({}, projection)
            }
        except PyMongoError as exc:
            raise PersistenceError("No se pudieron leer las huellas del panel.", details=str(exc)) from exc

    # ---------------------------------------------------------------- Escritura
    @staticmethod
    def _build_operation(record: PanelRecord, timestamp: datetime, source: str) -> UpdateOne:
        return UpdateOne(
            {"departamento": record.departamento, "anio": record.anio},
            {
                "$set": {
                    **record.values(),
                    "content_hash": record.content_hash,
                    "schema_version": PANEL_SCHEMA_VERSION,
                    "source": source,
                    "updated_at": timestamp,
                },
                "$setOnInsert": {"created_at": timestamp},
            },
            upsert=True,
        )

    def upsert_many(
        self,
        records: Sequence[PanelRecord],
        *,
        timestamp: datetime,
        source: str,
    ) -> tuple[int, int]:
        if not records:
            return 0, 0
        operations = [self._build_operation(r, timestamp, source) for r in records]
        try:
            result = self._col.bulk_write(operations, ordered=False)
        except BulkWriteError as exc:
            # Carrera entre dos upserts concurrentes sobre la misma clave: reintentar
            # una vez (el segundo intento encuentra el documento y lo actualiza).
            write_errors = exc.details.get("writeErrors", [])
            if write_errors and all(err.get("code") == _DUPLICATE_KEY for err in write_errors):
                logger.warning("Conflicto de clave duplicada en upsert concurrente; reintentando.")
                result = self._col.bulk_write(operations, ordered=False)
            else:
                raise PersistenceError("Falló la escritura masiva del panel.", details=str(write_errors[:3])) from exc
        except PyMongoError as exc:
            raise PersistenceError("Falló la escritura masiva del panel.", details=str(exc)) from exc
        return int(result.upserted_count), int(result.modified_count)

    def delete_by_keys(self, keys: Iterable[NaturalKey]) -> int:
        filters = [{"departamento": dept, "anio": year} for dept, year in keys]
        if not filters:
            return 0
        try:
            return int(self._col.delete_many({"$or": filters}).deleted_count)
        except PyMongoError as exc:
            raise PersistenceError("No se pudieron eliminar registros obsoletos.", details=str(exc)) from exc
