"""Configuración tipada y validada a partir de variables de entorno (y ``.env``).

Se usa ``pydantic-settings``: cada campo se lee de la variable de entorno del mismo
nombre en mayúsculas (``mongo_host`` ← ``MONGO_HOST``). Las variables reales del
entorno tienen prioridad sobre el archivo ``.env`` de la raíz del proyecto.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.core.constants import PROJECT_ROOT
from src.core.exceptions import ConfigurationError

AppEnv = Literal["development", "staging", "production", "test"]
SyncMode = Literal["incremental", "full"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Parámetros de ejecución de la aplicación."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------------------------------------------------------------- Application
    app_name: str = "Parque Automotor de Bolivia"
    app_env: AppEnv = "production"
    debug: bool = False
    app_container_port: int = Field(default=8501, ge=1, le=65535)
    app_server_port: int = Field(default=8501, ge=1, le=65535)

    # ------------------------------------------------------------------ Streamlit
    streamlit_server_address: str = "0.0.0.0"
    streamlit_server_headless: bool = True
    streamlit_browser_gather_usage_stats: bool = False

    # -------------------------------------------------------------------- MongoDB
    mongo_host: str = "localhost"
    mongo_port: int = Field(default=27017, ge=1, le=65535)
    mongo_database: str = "econometric_db"
    mongo_username: str | None = None
    mongo_password: SecretStr | None = None
    mongo_auth_source: str = "admin"
    mongo_uri: SecretStr | None = None
    mongo_collection_data: str = "economic_data"
    mongo_collection_metadata: str = "dataset_metadata"
    mongo_server_selection_timeout_ms: int = Field(default=5000, ge=100)

    # ---------------------------------------------------------------- Data source
    data_source_path: Path = Path("data/raw")
    data_file_parque: str = "ine_parque_automotor.xlsx"
    data_file_poblacion: str = "ine_poblacion_depto.xlsx"
    data_file_pib: str = "cepalstat_pib_depto.xlsx"
    auto_sync_data: bool = True
    data_sync_mode: SyncMode = "incremental"
    enable_manual_sync: bool = True
    export_processed_csv: bool = True
    processed_data_path: Path = Path("data/processed/panel_parque_automotor.csv")

    # ------------------------------------------------------- Modelos y artefactos
    models_path: Path = Path("models")
    figures_path: Path = Path("reports/figures")
    cache_ttl_seconds: int = Field(default=300, ge=0)

    # -------------------------------------------------------------------- Logging
    log_level: LogLevel = "INFO"

    # ---------------------------------------------------------------- Validadores
    @field_validator("mongo_uri", "mongo_password", mode="before")
    @classmethod
    def _empty_secret_as_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("mongo_username", mode="before")
    @classmethod
    def _empty_username_as_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("log_level", "app_env", "data_sync_mode", mode="before")
    @classmethod
    def _normalize_case(cls, value: object, info) -> object:  # type: ignore[no-untyped-def]
        if not isinstance(value, str):
            return value
        value = value.strip()
        return value.upper() if info.field_name == "log_level" else value.lower()

    @field_validator("data_source_path", "processed_data_path", "models_path", "figures_path")
    @classmethod
    def _resolve_relative_to_project(cls, value: Path) -> Path:
        return value if value.is_absolute() else (PROJECT_ROOT / value).resolve()

    @model_validator(mode="after")
    def _check_credentials(self) -> Settings:
        if self.mongo_uri is None and bool(self.mongo_username) != bool(self.mongo_password):
            raise ValueError(
                "MONGO_USERNAME y MONGO_PASSWORD deben definirse juntos (o ambos vacíos)."
            )
        return self

    # ------------------------------------------------------------ Propiedades
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def source_files(self) -> dict[str, Path]:
        """Rutas absolutas de las fuentes originales, indexadas por rol."""
        return {
            "parque": self.data_source_path / self.data_file_parque,
            "poblacion": self.data_source_path / self.data_file_poblacion,
            "pib": self.data_source_path / self.data_file_pib,
        }

    @property
    def benchmarks_cache_path(self) -> Path:
        return self.models_path / "modeling_benchmarks.joblib"

    def mongo_connection_uri(self) -> str:
        """URI de conexión: ``MONGO_URI`` (p. ej. Atlas) o construida desde host/puerto."""
        if self.mongo_uri is not None:
            return self.mongo_uri.get_secret_value()

        credentials = ""
        if self.mongo_username and self.mongo_password:
            user = quote_plus(self.mongo_username)
            password = quote_plus(self.mongo_password.get_secret_value())
            credentials = f"{user}:{password}@"

        uri = f"mongodb://{credentials}{self.mongo_host}:{self.mongo_port}/"
        if credentials:
            uri += f"?authSource={quote_plus(self.mongo_auth_source)}"
        return uri

    def mongo_redacted_uri(self) -> str:
        """URI apta para logs: nunca contiene la contraseña."""
        if self.mongo_uri is not None:
            raw = self.mongo_uri.get_secret_value()
            scheme, _, rest = raw.partition("://")
            host_part = rest.rsplit("@", 1)[-1]
            return f"{scheme}://***@{host_part}" if "@" in rest else raw
        user = f"{self.mongo_username}:***@" if self.mongo_username else ""
        return f"mongodb://{user}{self.mongo_host}:{self.mongo_port}/"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Carga (una sola vez por proceso) y valida la configuración."""
    try:
        return Settings()
    except ValidationError as exc:
        problems = [
            f"{'.'.join(str(p) for p in err['loc']).upper() or 'CONFIG'}: {err['msg']}"
            for err in exc.errors()
        ]
        raise ConfigurationError(
            "La configuración de entorno es inválida. Revisa tu archivo .env.",
            details="; ".join(problems),
        ) from exc
