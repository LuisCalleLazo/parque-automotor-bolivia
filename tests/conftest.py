"""Fixtures compartidas: configuración aislada y MongoDB en memoria (mongomock)."""

from __future__ import annotations

from typing import Any

import mongomock
import pytest
from mongomock.collection import BulkOperationBuilder

from src.container import AppContainer
from src.core.config import Settings
from src.infrastructure.database.mongodb import MongoConnection

# mongomock 4.3 no acepta el argumento ``sort`` que pymongo>=4.11 envía al construir
# operaciones UpdateOne dentro de bulk_write. Se descarta solo en pruebas.
_original_add_update = BulkOperationBuilder.add_update


def _add_update_compat(self: Any, *args: Any, sort: Any = None, **kwargs: Any) -> Any:  # noqa: ARG001
    return _original_add_update(self, *args, **kwargs)


BulkOperationBuilder.add_update = _add_update_compat  # type: ignore[method-assign]


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        mongo_host="localhost",
        mongo_username=None,
        mongo_password=None,
        export_processed_csv=False,
        models_path=tmp_path / "models",
    )


@pytest.fixture
def mongo_client() -> mongomock.MongoClient:
    return mongomock.MongoClient(tz_aware=True)


@pytest.fixture
def container(settings: Settings, mongo_client: mongomock.MongoClient) -> AppContainer:
    return AppContainer(settings=settings, _connection=MongoConnection(settings, client=mongo_client))
