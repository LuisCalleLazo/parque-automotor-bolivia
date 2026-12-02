"""Configuración centralizada e idempotente del logging de la aplicación."""

from __future__ import annotations

import logging
import sys

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_HANDLER_NAME = "app-console-handler"


def configure_logging(level: str = "INFO") -> None:
    """Configura el logger raíz una sola vez (seguro ante los re-runs de Streamlit)."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    if any(getattr(h, "name", None) == _HANDLER_NAME for h in root.handlers):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
    root.addHandler(handler)

    # Librerías muy verbosas en nivel DEBUG.
    for noisy in ("pymongo", "urllib3", "matplotlib", "PIL"):
        logging.getLogger(noisy).setLevel(max(logging.WARNING, root.level))


def get_logger(name: str) -> logging.Logger:
    """Devuelve un logger con el nombre del módulo solicitante."""
    return logging.getLogger(name)
