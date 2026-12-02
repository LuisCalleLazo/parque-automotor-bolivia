"""Casos de uso de lectura: panel para análisis, versión de datos y estado del dataset."""

from __future__ import annotations

from src.application.dto import DatasetStatus, PanelSnapshot
from src.application.services.analytics_service import enrich_panel
from src.core.constants import PANEL_DATASET_ID
from src.core.exceptions import DataSourceError
from src.domain.repositories import MetadataRepository, PanelDataSource, PanelRepository
from src.domain.services.panel_rules import dataset_version, records_to_frame


class GetPanelDataUseCase:
    """Recupera el panel persistido y lo prepara para el análisis."""

    def __init__(self, panel_repository: PanelRepository, metadata_repository: MetadataRepository) -> None:
        self._panel_repo = panel_repository
        self._metadata_repo = metadata_repository

    def current_version(self) -> str:
        """Versión de datos (lectura de un único documento de metadatos)."""
        metadata = self._metadata_repo.get(PANEL_DATASET_ID)
        if metadata is not None:
            return metadata.data_version
        return dataset_version({k: v[0] for k, v in self._panel_repo.get_content_hashes().items()})

    def execute(self) -> PanelSnapshot:
        records = self._panel_repo.get_all()
        frame = records_to_frame(records)
        version = dataset_version({r.natural_key: r.content_hash for r in records})
        return PanelSnapshot(frame=enrich_panel(frame) if not frame.empty else frame, data_version=version)


class GetDatasetStatusUseCase:
    """Estado del dataset y detección de cambios en las fuentes originales."""

    def __init__(
        self,
        panel_repository: PanelRepository,
        metadata_repository: MetadataRepository,
        data_source: PanelDataSource,
        database_target: str,
    ) -> None:
        self._panel_repo = panel_repository
        self._metadata_repo = metadata_repository
        self._source = data_source
        self._target = database_target

    def execute(self) -> DatasetStatus:
        metadata = self._metadata_repo.get(PANEL_DATASET_ID)
        try:
            current = self._source.fingerprints()
            available = True
        except DataSourceError:
            current, available = {}, False

        changed = bool(available and (metadata is None or metadata.source_fingerprints != current))
        return DatasetStatus(
            record_count=self._panel_repo.count(),
            metadata=metadata,
            sources_available=available,
            sources_changed=changed,
            database_target=self._target,
        )
