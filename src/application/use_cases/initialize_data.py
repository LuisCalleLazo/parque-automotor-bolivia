"""Caso de uso de arranque: verificar persistencia y realizar la carga inicial si hace falta."""

from __future__ import annotations

from collections.abc import Callable

from src.application.dto import InitializationResult
from src.application.use_cases.sync_panel_data import SyncPanelDataUseCase
from src.core.logging import get_logger
from src.domain.repositories import MetadataRepository, PanelRepository

logger = get_logger(__name__)


class InitializeDataUseCase:
    """Primera ejecución → carga automática; ejecuciones posteriores → solo lectura.

    1. Verifica la conexión (``connection_check`` lanza ``DatabaseConnectionError``).
    2. Garantiza índices/esquema (idempotente).
    3. Si la colección está vacía y ``auto_sync`` está activo, sincroniza desde las
       fuentes originales. Si ya hay datos, no se vuelve a cargar nada.
    """

    def __init__(
        self,
        connection_check: Callable[[], None],
        panel_repository: PanelRepository,
        metadata_repository: MetadataRepository,
        sync_use_case: SyncPanelDataUseCase,
        *,
        auto_sync: bool,
    ) -> None:
        self._check = connection_check
        self._panel_repo = panel_repository
        self._metadata_repo = metadata_repository
        self._sync = sync_use_case
        self._auto_sync = auto_sync

    def execute(self) -> InitializationResult:
        self._check()
        self._panel_repo.ensure_schema()
        self._metadata_repo.ensure_schema()

        count = self._panel_repo.count()
        if count > 0:
            logger.info("Persistencia con %d registros: se omite la carga inicial.", count)
            return InitializationResult(record_count=count, initial_sync=None, auto_sync_enabled=self._auto_sync)

        if not self._auto_sync:
            logger.warning("La base está vacía y AUTO_SYNC_DATA=false: se requiere sincronización manual.")
            return InitializationResult(record_count=0, initial_sync=None, auto_sync_enabled=False)

        logger.info("Base vacía: ejecutando carga inicial desde las fuentes originales.")
        report = self._sync.execute(trigger="auto-initial")
        return InitializationResult(record_count=report.record_count, initial_sync=report, auto_sync_enabled=True)
