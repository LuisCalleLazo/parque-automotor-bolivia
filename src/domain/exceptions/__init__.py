"""Excepciones propias del dominio (violaciones de reglas de negocio)."""

from __future__ import annotations

from src.core.exceptions import AppError


class DomainError(AppError):
    """Base de los errores de dominio."""


class InvalidRecordError(DomainError):
    """Un registro individual no cumple las invariantes de la entidad."""


class DataValidationError(DomainError):
    """El conjunto de datos procesado viola reglas de integridad del panel."""

    def __init__(self, message: str, *, issues: list[str] | None = None) -> None:
        self.issues = list(issues or [])
        details = "; ".join(self.issues) if self.issues else None
        super().__init__(message, details=details)


__all__ = ["DataValidationError", "DomainError", "InvalidRecordError"]
