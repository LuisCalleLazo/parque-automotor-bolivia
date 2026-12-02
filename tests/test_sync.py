"""Sincronización incremental Excel → MongoDB (mongomock) y comportamiento de arranque."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from src.application.use_cases import InitializeDataUseCase, SyncPanelDataUseCase
from src.container import AppContainer
from src.core.constants import PANEL_DATASET_ID
from src.core.exceptions import DatabaseConnectionError
from src.domain.repositories import PanelDataSource, RawPanelExtraction
from src.domain.services.panel_rules import PANEL_COLUMNS
from src.infrastructure.database.repositories.mongo_panel_repository import UNIQUE_INDEX_NAME
from tests.test_domain import make_base


class FakeSource(PanelDataSource):
    def __init__(self, base: pd.DataFrame) -> None:
        self.base = base

    def describe(self) -> str:
        return "fake"

    def fingerprints(self) -> dict[str, str]:
        return {"fake.xlsx": str(pd.util.hash_pandas_object(self.base, index=False).sum())}

    def extract(self) -> RawPanelExtraction:
        return RawPanelExtraction(self.base.copy(), pd.DataFrame(), self.fingerprints())


def build_sync(container: AppContainer, source: PanelDataSource) -> SyncPanelDataUseCase:
    return SyncPanelDataUseCase(source, container.panel_repository, container.metadata_repository)


def collection(container: AppContainer):
    return container.connection.collection(container.settings.mongo_collection_data)


def test_incremental_sync_inserts_updates_and_skips(container: AppContainer) -> None:
    container.panel_repository.ensure_schema()
    source = FakeSource(make_base())
    sync = build_sync(container, source)

    first = sync.execute()
    assert (first.stats.inserted, first.stats.updated, first.stats.unchanged) == (27, 0, 0)

    second = sync.execute()
    assert (second.stats.inserted, second.stats.updated, second.stats.unchanged) == (0, 0, 27)
    assert second.data_version == first.data_version

    doc_before = collection(container).find_one({"departamento": "Oruro", "anio": 2012})

    # Un valor modificado + un año nuevo para todos los departamentos.
    base = make_base(range(2010, 2014))
    base.loc[(base["departamento"] == "Oruro") & (base["anio"] == 2012), "vehiculos"] += 7
    source.base = base
    third = sync.execute()
    # 2013 es nuevo para los 9 departamentos; solo Oruro 2012 cambió de valor.
    assert third.stats.inserted == 9
    assert third.stats.updated == 1
    assert third.stats.unchanged == 26
    assert third.data_version != second.data_version

    doc_after = collection(container).find_one({"departamento": "Oruro", "anio": 2012})
    assert doc_after["vehiculos"] == doc_before["vehiculos"] + 7
    assert doc_after["created_at"] == doc_before["created_at"]
    assert doc_after["updated_at"] > doc_before["updated_at"]
    assert collection(container).count_documents({}) == 36


def test_full_mode_removes_records_missing_from_source(container: AppContainer) -> None:
    container.panel_repository.ensure_schema()
    source = FakeSource(make_base(range(2010, 2014)))
    sync = build_sync(container, source)
    sync.execute()

    source.base = make_base(range(2010, 2013))
    incremental = sync.execute(mode="incremental")
    assert incremental.stats.deleted == 0 and incremental.record_count == 36

    full = sync.execute(mode="full")
    assert full.stats.deleted == 9 and full.record_count == 27
    assert collection(container).count_documents({"anio": 2013}) == 0


def test_unique_index_on_natural_key(container: AppContainer) -> None:
    container.panel_repository.ensure_schema()
    info = collection(container).index_information()
    assert info[UNIQUE_INDEX_NAME]["unique"] is True
    assert info[UNIQUE_INDEX_NAME]["key"] == [("departamento", 1), ("anio", 1)]


def test_metadata_tracks_history(container: AppContainer) -> None:
    container.panel_repository.ensure_schema()
    sync = build_sync(container, FakeSource(make_base()))
    sync.execute(trigger="test-1")
    sync.execute(trigger="test-2")
    meta = container.metadata_repository.get(PANEL_DATASET_ID)
    assert meta is not None
    assert meta.record_count == 27 and (meta.year_min, meta.year_max) == (2010, 2012)
    assert [run.trigger for run in meta.history] == ["test-1", "test-2"]
    assert isinstance(meta.last_sync_at, datetime) and meta.last_sync_at.tzinfo is not None


def test_initialize_loads_only_when_empty(container: AppContainer) -> None:
    source = FakeSource(make_base())
    sync = build_sync(container, source)
    init = InitializeDataUseCase(
        container.connection.ping, container.panel_repository, container.metadata_repository, sync, auto_sync=True
    )
    first = init.execute()
    assert first.initial_sync is not None and first.record_count == 27

    source.base = make_base(range(2010, 2014))  # aunque la fuente cambie, el arranque no recarga
    second = init.execute()
    assert second.initial_sync is None and second.record_count == 27


def test_initialize_respects_auto_sync_disabled(container: AppContainer) -> None:
    sync = build_sync(container, FakeSource(make_base()))
    init = InitializeDataUseCase(
        container.connection.ping, container.panel_repository, container.metadata_repository, sync, auto_sync=False
    )
    result = init.execute()
    assert result.initial_sync is None and result.record_count == 0


def test_initialize_fails_cleanly_without_connection(container: AppContainer) -> None:
    def broken_ping() -> None:
        raise DatabaseConnectionError("sin conexión")

    sync = build_sync(container, FakeSource(make_base()))
    init = InitializeDataUseCase(
        broken_ping, container.panel_repository, container.metadata_repository, sync, auto_sync=True
    )
    with pytest.raises(DatabaseConnectionError):
        init.execute()


def test_real_excel_sources_roundtrip_through_mongo(container: AppContainer) -> None:
    """Integración: los Excel oficiales → MongoDB → DataFrame idéntico al CSV histórico."""
    result = container.initialize_data.execute()
    assert result.initial_sync is not None
    assert result.initial_sync.audit["reconciliation_max_diff"] == 0.0
    assert result.record_count == 198

    frame = container.get_panel_data.execute().frame
    expected = pd.read_csv(container.settings.processed_data_path)
    pd.testing.assert_frame_equal(
        frame[list(PANEL_COLUMNS)].reset_index(drop=True), expected[list(PANEL_COLUMNS)], check_dtype=False
    )

    status = container.get_dataset_status.execute()
    assert status.sources_available and not status.sources_changed
