"""Caso de uso: sincronizar las fuentes originales con la persistencia (Excel → MongoDB).

Estrategia incremental basada en la clave natural ``(departamento, anio)``:

* **Nuevo**: la clave no existe en la base → se inserta (``created_at`` = ahora).
* **Modificado**: la clave existe pero su ``content_hash`` (o la versión de esquema)
  difiere → se actualizan sus valores (``updated_at`` = ahora, ``created_at`` intacto).
* **Sin cambios**: misma clave y misma huella → no se escribe nada.
* Modo ``full``: además elimina de la base las claves que ya no existen en la fuente.

Solo se envían a la base los registros nuevos o modificados, en una única operación
masiva de ``upsert``; el índice único sobre la clave natural impide duplicados.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from src.application.dto import SyncReport
from src.core.constants import PANEL_DATASET_ID, PANEL_SCHEMA_VERSION
from src.core.exceptions import AppError, SyncError
from src.core.logging import get_logger
from src.domain.entities.dataset_metadata import SyncRun, SyncStats
from src.domain.entities.panel_record import NaturalKey, PanelRecord
from src.domain.repositories import MetadataRepository, PanelDataSource, PanelExporter, PanelRepository
from src.domain.services.panel_rules import (
    dataset_version,
    derive_panel_variables,
    panel_to_records,
    validate_panel,
)

logger = get_logger(__name__)

SyncModeT = Literal["incremental", "full"]


def classify_changes(
    records: list[PanelRecord],
    existing: dict[NaturalKey, tuple[str, int]],
    schema_version: int = PANEL_SCHEMA_VERSION,
) -> tuple[list[PanelRecord], list[PanelRecord], int]:
    """Separa registros en ``(nuevos, modificados, n_sin_cambios)`` por clave natural."""
    new: list[PanelRecord] = []
    changed: list[PanelRecord] = []
    unchanged = 0
    for record in records:
        previous = existing.get(record.natural_key)
        if previous is None:
            new.append(record)
        elif previous[0] != record.content_hash or previous[1] != schema_version:
            changed.append(record)
        else:
            unchanged += 1
    return new, changed, unchanged


class SyncPanelDataUseCase:
    """Extrae, transforma, valida y persiste incrementalmente el panel."""

    def __init__(
        self,
        data_source: PanelDataSource,
        panel_repository: PanelRepository,
        metadata_repository: MetadataRepository,
        exporter: PanelExporter | None = None,
        default_mode: SyncModeT = "incremental",
    ) -> None:
        self._source = data_source
        self._panel_repo = panel_repository
        self._metadata_repo = metadata_repository
        self._exporter = exporter
        self._default_mode = default_mode

    def execute(self, *, mode: SyncModeT | None = None, trigger: str = "manual") -> SyncReport:
        mode = mode or self._default_mode
        if mode not in ("incremental", "full"):
            raise SyncError(f"Modo de sincronización no soportado: {mode!r}")

        started_at = datetime.now(UTC)
        logger.info("Sincronización iniciada (modo=%s, origen=%s, fuente=%s)", mode, trigger, self._source.describe())

        try:
            # 1-2. Extraer y normalizar desde las fuentes originales.
            extraction = self._source.extract()
            panel = derive_panel_variables(extraction.base_panel)
            # 3. Validar reglas de negocio antes de tocar la base.
            audit = validate_panel(panel, extraction.national_totals)
            records = panel_to_records(panel)

            # 4. Comparar contra lo persistido (una sola consulta con proyección).
            existing = self._panel_repo.get_content_hashes()
            new, changed, unchanged = classify_changes(records, existing)

            # 5. Escribir solo lo nuevo/modificado.
            timestamp = datetime.now(UTC)
            inserted, updated = self._panel_repo.upsert_many(
                [*new, *changed], timestamp=timestamp, source=self._source.describe()
            )

            final_hashes = {key: value[0] for key, value in existing.items()}
            final_hashes.update({r.natural_key: r.content_hash for r in records})

            deleted = 0
            if mode == "full":
                stale = set(existing) - {r.natural_key for r in records}
                if stale:
                    deleted = self._panel_repo.delete_by_keys(stale)
                    for key in stale:
                        final_hashes.pop(key, None)

            stats = SyncStats(inserted=inserted, updated=updated, unchanged=unchanged, deleted=deleted)
            version = dataset_version(final_hashes)
            years = sorted({year for _, year in final_hashes})
            finished_at = datetime.now(UTC)

            run = SyncRun(
                started_at=started_at,
                finished_at=finished_at,
                mode=mode,
                trigger=trigger,
                stats=stats,
                source_fingerprints=extraction.source_fingerprints,
            )
            self._metadata_repo.record_sync(
                dataset_id=PANEL_DATASET_ID,
                run=run,
                record_count=len(final_hashes),
                data_version=version,
                schema_version=PANEL_SCHEMA_VERSION,
                year_min=years[0] if years else None,
                year_max=years[-1] if years else None,
                departments=tuple(sorted({dept for dept, _ in final_hashes})),
            )

            exported = self._exporter.export(panel) if self._exporter is not None else None
        except AppError:
            logger.exception("La sincronización falló")
            raise
        except Exception as exc:  # pragma: no cover - errores inesperados
            logger.exception("Error inesperado durante la sincronización")
            raise SyncError("No se pudo completar la sincronización de datos.", details=str(exc)) from exc

        report = SyncReport(
            mode=mode,
            trigger=trigger,
            stats=stats,
            record_count=len(final_hashes),
            data_version=version,
            started_at=started_at,
            finished_at=finished_at,
            audit=audit,
            exported_csv=exported,
        )
        logger.info("Sincronización completada en %.2fs: %s", report.duration_seconds, report.summary())
        return report
