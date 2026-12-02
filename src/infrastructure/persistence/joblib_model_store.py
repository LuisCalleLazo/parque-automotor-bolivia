"""Caché en disco (joblib) de los benchmarks de modelado, indexado por huella de datos."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

import joblib

from src.core.logging import get_logger
from src.domain.repositories.model_store import ModelArtifactStore

logger = get_logger(__name__)


class JoblibModelStore(ModelArtifactStore):
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self, fingerprint: str) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        try:
            cached = joblib.load(self._path)
        except Exception as exc:  # artefacto corrupto o de otra versión de librerías
            logger.warning("No se pudo leer el caché de modelos (%s); se reentrenará.", exc)
            return None
        if isinstance(cached, dict) and cached.get("fingerprint") == fingerprint:
            return cached.get("payload")
        return None

    def save(self, fingerprint: str, payload: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Escritura atómica: evita dejar un artefacto a medio escribir.
        fd, tmp = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
        os.close(fd)
        try:
            joblib.dump({"fingerprint": fingerprint, "payload": payload}, tmp, compress=3)
            os.replace(tmp, self._path)
        except OSError as exc:
            logger.warning("No se pudo persistir el caché de modelos: %s", exc)
            Path(tmp).unlink(missing_ok=True)
