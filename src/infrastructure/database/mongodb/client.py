"""Gestión de la conexión a MongoDB (local, Docker o Atlas) configurada por entorno."""

from __future__ import annotations

from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import ConfigurationError as PyMongoConfigurationError
from pymongo.errors import OperationFailure, PyMongoError

from src.core.config import Settings
from src.core.exceptions import DatabaseConnectionError
from src.core.logging import get_logger

logger = get_logger(__name__)


class MongoConnection:
    """Envoltorio del ``MongoClient`` (thread-safe, con pool) compartido por los repositorios."""

    def __init__(self, settings: Settings, client: MongoClient[Any] | None = None) -> None:
        self._settings = settings
        self._target = settings.mongo_redacted_uri()
        try:
            self._client: MongoClient[Any] = client or MongoClient(
                settings.mongo_connection_uri(),
                serverSelectionTimeoutMS=settings.mongo_server_selection_timeout_ms,
                appname=settings.app_name,
                tz_aware=True,
            )
        except (PyMongoConfigurationError, ValueError) as exc:
            raise DatabaseConnectionError("La URI de MongoDB es inválida.", details=str(exc)) from exc
        self._db: Database[Any] = self._client[settings.mongo_database]

    @property
    def target(self) -> str:
        """Destino de conexión sin credenciales (apto para logs y UI)."""
        return f"{self._target} · db={self._settings.mongo_database}"

    @property
    def database(self) -> Database[Any]:
        return self._db

    def collection(self, name: str) -> Collection[Any]:
        return self._db[name]

    def ping(self) -> None:
        """Verifica conectividad y credenciales; lanza ``DatabaseConnectionError`` si falla."""
        try:
            self._client.admin.command("ping")
        except OperationFailure as exc:
            raise DatabaseConnectionError(
                "MongoDB rechazó las credenciales o permisos configurados.",
                details=f"{self._target}: {exc.code}",
            ) from exc
        except PyMongoError as exc:
            raise DatabaseConnectionError(
                "No fue posible conectar con MongoDB. Verifica que el servicio esté activo y las variables MONGO_*.",
                details=self._target,
            ) from exc
        logger.info("Conexión MongoDB verificada (%s)", self.target)

    def close(self) -> None:
        self._client.close()
