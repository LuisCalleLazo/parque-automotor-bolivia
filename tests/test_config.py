from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.core.config import Settings
from src.core.constants import PROJECT_ROOT


def test_builds_uri_from_host_and_escapes_credentials() -> None:
    s = Settings(_env_file=None, mongo_host="mongodb", mongo_username="admin", mongo_password="p@ss:w/rd")
    assert s.mongo_connection_uri() == "mongodb://admin:p%40ss%3Aw%2Frd@mongodb:27017/?authSource=admin"
    assert "p@ss" not in s.mongo_redacted_uri()


def test_uri_without_credentials() -> None:
    s = Settings(_env_file=None, mongo_host="localhost", mongo_username="", mongo_password="")
    assert s.mongo_connection_uri() == "mongodb://localhost:27017/"


def test_atlas_uri_takes_precedence_and_is_redacted() -> None:
    uri = "mongodb+srv://user:secret@cluster0.example.mongodb.net/?retryWrites=true"
    s = Settings(_env_file=None, mongo_uri=uri, mongo_host="ignored")
    assert s.mongo_connection_uri() == uri
    assert "secret" not in s.mongo_redacted_uri()
    assert "cluster0.example.mongodb.net" in s.mongo_redacted_uri()


def test_invalid_sync_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_sync_mode="sometimes")


def test_username_without_password_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, mongo_username="admin", mongo_password="")


def test_relative_paths_resolve_against_project_root() -> None:
    s = Settings(_env_file=None, data_source_path="data/raw/")
    assert s.data_source_path == (PROJECT_ROOT / "data" / "raw").resolve()


def test_values_are_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MONGO_DATABASE", "otra_db")
    monkeypatch.setenv("DATA_SYNC_MODE", "FULL")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    s = Settings(_env_file=None)
    assert (s.mongo_database, s.data_sync_mode, s.log_level) == ("otra_db", "full", "DEBUG")
