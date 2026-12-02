"""Jerarquía de excepciones compartida por todas las capas de la aplicación.

Las capas superiores (presentación, CLI) capturan ``AppError`` para mostrar
mensajes claros al usuario sin exponer trazas ni credenciales.
"""

from __future__ import annotations


class AppError(Exception):
    """Excepción base de la aplicación con un mensaje apto para el usuario final."""

    def __init__(self, message: str, *, details: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def __str__(self) -> str:
        return self.message if not self.details else f"{self.message} ({self.details})"


class ConfigurationError(AppError):
    """Variables de entorno ausentes, inválidas o inconsistentes."""


class DatabaseConnectionError(AppError):
    """No fue posible conectar o autenticarse contra MongoDB."""


class PersistenceError(AppError):
    """Fallo al leer o escribir en el sistema de persistencia."""


class DataSourceError(AppError):
    """Las fuentes originales (Excel) no existen o tienen un formato inesperado."""


class SyncError(AppError):
    """La sincronización de datos no pudo completarse."""
