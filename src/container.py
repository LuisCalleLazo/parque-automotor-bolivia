"""Raíz de composición (inyección de dependencias).

Es el único módulo que conoce todas las capas: instancia los adaptadores de
infraestructura y los inyecta en los casos de uso. La presentación (Streamlit o
CLI) solo recibe casos de uso y servicios; nunca accede a MongoDB directamente.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

from src.application.services.figure_catalog import FigureCatalogService
from src.application.services.modeling_service import ModelingService
from src.application.use_cases import (
    GetDatasetStatusUseCase,
    GetPanelDataUseCase,
    InitializeDataUseCase,
    SyncPanelDataUseCase,
)
from src.core.config import Settings, get_settings
from src.core.logging import configure_logging
from src.infrastructure.data_sources import ExcelPanelDataSource
from src.infrastructure.database.mongodb import MongoConnection
from src.infrastructure.database.repositories import MongoMetadataRepository, MongoPanelRepository
from src.infrastructure.persistence import CsvPanelExporter, JoblibModelStore


@dataclass
class AppContainer:
    settings: Settings
    _connection: MongoConnection | None = field(default=None, repr=False)

    # ----------------------------------------------------------- Infraestructura
    @property
    def connection(self) -> MongoConnection:
        if self._connection is None:
            self._connection = MongoConnection(self.settings)
        return self._connection

    @cached_property
    def panel_repository(self) -> MongoPanelRepository:
        return MongoPanelRepository(self.connection.collection(self.settings.mongo_collection_data))

    @cached_property
    def metadata_repository(self) -> MongoMetadataRepository:
        return MongoMetadataRepository(self.connection.collection(self.settings.mongo_collection_metadata))

    @cached_property
    def data_source(self) -> ExcelPanelDataSource:
        files = self.settings.source_files
        return ExcelPanelDataSource(files["parque"], files["poblacion"], files["pib"])

    @cached_property
    def exporter(self) -> CsvPanelExporter | None:
        return CsvPanelExporter(self.settings.processed_data_path) if self.settings.export_processed_csv else None

    # ------------------------------------------------------------ Casos de uso
    @cached_property
    def sync_panel_data(self) -> SyncPanelDataUseCase:
        return SyncPanelDataUseCase(
            data_source=self.data_source,
            panel_repository=self.panel_repository,
            metadata_repository=self.metadata_repository,
            exporter=self.exporter,
            default_mode=self.settings.data_sync_mode,
        )

    @cached_property
    def initialize_data(self) -> InitializeDataUseCase:
        return InitializeDataUseCase(
            connection_check=self.connection.ping,
            panel_repository=self.panel_repository,
            metadata_repository=self.metadata_repository,
            sync_use_case=self.sync_panel_data,
            auto_sync=self.settings.auto_sync_data,
        )

    @cached_property
    def get_panel_data(self) -> GetPanelDataUseCase:
        return GetPanelDataUseCase(self.panel_repository, self.metadata_repository)

    @cached_property
    def get_dataset_status(self) -> GetDatasetStatusUseCase:
        return GetDatasetStatusUseCase(
            self.panel_repository, self.metadata_repository, self.data_source, self.connection.target
        )

    # --------------------------------------------------------------- Servicios
    @cached_property
    def modeling_service(self) -> ModelingService:
        return ModelingService(JoblibModelStore(self.settings.benchmarks_cache_path))

    @cached_property
    def figure_catalog(self) -> FigureCatalogService:
        return FigureCatalogService(self.settings.figures_path)

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()


def build_container(settings: Settings | None = None) -> AppContainer:
    """Construye el contenedor con la configuración de entorno y el logging listo."""
    settings = settings or get_settings()
    configure_logging("DEBUG" if settings.debug else settings.log_level)
    return AppContainer(settings=settings)
