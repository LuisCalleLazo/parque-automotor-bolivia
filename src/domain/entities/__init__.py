"""Entidades del dominio."""

from src.domain.entities.dataset_metadata import DatasetMetadata, SyncRun, SyncStats
from src.domain.entities.department import (
    EJE_TRONCAL,
    OFFICIAL_DEPARTMENTS,
    REGION_EJE_TRONCAL,
    REGION_RESTO,
    canonical_department,
    region_of,
)
from src.domain.entities.figure import FigureSpec
from src.domain.entities.panel_record import NaturalKey, PanelRecord

__all__ = [
    "EJE_TRONCAL",
    "OFFICIAL_DEPARTMENTS",
    "REGION_EJE_TRONCAL",
    "REGION_RESTO",
    "DatasetMetadata",
    "FigureSpec",
    "NaturalKey",
    "PanelRecord",
    "SyncRun",
    "SyncStats",
    "canonical_department",
    "region_of",
]
