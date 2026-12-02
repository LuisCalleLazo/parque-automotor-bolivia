"""Constantes globales e invariantes del proyecto (independientes del entorno)."""

from __future__ import annotations

from pathlib import Path
from typing import Final

PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parents[2]

# Identificador lógico del dataset en la colección de metadatos.
PANEL_DATASET_ID: Final[str] = "panel_parque_automotor"

# Versión del esquema de documentos persistidos en MongoDB. Incrementarla obliga a
# reescribir todos los registros en la siguiente sincronización.
PANEL_SCHEMA_VERSION: Final[int] = 1

# Versión del pipeline de modelado. Incrementarla invalida el caché de modelos.
MODEL_PIPELINE_VERSION: Final[int] = 1

# Máximo de ejecuciones de sincronización conservadas en el historial de metadatos.
SYNC_HISTORY_LIMIT: Final[int] = 20

# Decimales usados al calcular la huella de contenido de cada registro, para que
# el ruido de coma flotante no se interprete como un cambio real.
CONTENT_HASH_DECIMALS: Final[int] = 9
