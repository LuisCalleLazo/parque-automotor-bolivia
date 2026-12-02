"""Objetos de transferencia de datos entre la aplicación y la presentación."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

import pandas as pd

from src.domain.entities.dataset_metadata import DatasetMetadata, SyncStats


@dataclass(frozen=True)
class SyncReport:
    """Resultado de una sincronización Excel → MongoDB."""

    mode: str
    trigger: str
    stats: SyncStats
    record_count: int
    data_version: str
    started_at: datetime
    finished_at: datetime
    audit: dict[str, float] = field(default_factory=dict)
    exported_csv: str | None = None

    @property
    def duration_seconds(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        s = self.stats
        return (
            f"{s.inserted} nuevos · {s.updated} actualizados · {s.unchanged} sin cambios"
            + (f" · {s.deleted} eliminados" if s.deleted else "")
        )


@dataclass(frozen=True)
class InitializationResult:
    """Estado tras el arranque: conexión verificada y carga inicial (si hizo falta)."""

    record_count: int
    initial_sync: SyncReport | None
    auto_sync_enabled: bool


@dataclass(frozen=True)
class DatasetStatus:
    """Estado del dataset para el panel de gestión de datos."""

    record_count: int
    metadata: DatasetMetadata | None
    sources_available: bool
    sources_changed: bool
    database_target: str


@dataclass(frozen=True)
class PanelSnapshot:
    """Panel listo para análisis junto con su versión de datos."""

    frame: pd.DataFrame
    data_version: str


@dataclass(frozen=True)
class KpiSummary:
    """Indicadores clave del periodo y territorio seleccionados."""

    start_year: int
    end_year: int
    vehicles_start: float
    vehicles_end: float
    multiplier: float
    cagr_pct: float
    motorization_start: float
    motorization_end: float
    gdp_pc_start: float
    gdp_pc_end: float
    gdp_pc_change_pct: float
    eje_share_start_pct: float
    eje_share_end_pct: float

    @property
    def n_years(self) -> int:
        return self.end_year - self.start_year


@dataclass(frozen=True)
class ProjectionResult:
    """Resultado del simulador de proyección a un año."""

    department: str
    base_year: int
    target_year: int
    base_vehicles: float
    base_motorization: float
    projected_population: float
    projected_gdp_miles_usd: float
    predictive_model: str
    predictive_value: float
    structural_model: str
    structural_value: float

    @property
    def delta_vehicles(self) -> float:
        return self.predictive_value - self.base_vehicles

    @property
    def delta_pct(self) -> float:
        return (self.delta_vehicles / self.base_vehicles) * 100.0 if self.base_vehicles else 0.0

    @property
    def projected_motorization(self) -> float:
        return (self.predictive_value / self.projected_population) * 1000.0


@dataclass(frozen=True)
class ExperimentBundle:
    """Resultados de un experimento de modelado y sus particiones."""

    result: Any  # ExperimentResult
    train: pd.DataFrame
    test: pd.DataFrame
    cutoff: int
    numeric_features: list[str]

    @property
    def test_year_range(self) -> tuple[int, int]:
        return int(self.test["anio"].min()), int(self.test["anio"].max())

    @property
    def train_year_range(self) -> tuple[int, int]:
        return int(self.train["anio"].min()), int(self.train["anio"].max())


@dataclass(frozen=True)
class ModelingBenchmarks:
    """Experimentos A (estructural) y B (predictivo con rezago)."""

    exp_a: ExperimentBundle
    exp_b: ExperimentBundle
    fingerprint: str

    def get(self, key: str) -> ExperimentBundle:
        return self.exp_a if key == "exp_a" else self.exp_b


InsightTone = Literal["neutral", "positive", "warning"]


@dataclass(frozen=True)
class Insight:
    """Hallazgo narrativo calculado a partir de los datos (titular + explicación)."""

    headline: str
    detail: str
    tone: InsightTone = "neutral"


@dataclass(frozen=True)
class CorrelationPair:
    var_a: str
    var_b: str
    coefficient: float
    p_value: float
    n_obs: int


@dataclass(frozen=True)
class CorrelationAnalysis:
    """Matriz de correlación con significancia y pares destacados."""

    method: str  # "pearson" | "spearman"
    perspective: str  # "levels" | "within" | "growth"
    matrix: pd.DataFrame  # coeficientes, índice/columnas = etiquetas legibles
    p_values: pd.DataFrame
    n_obs: pd.DataFrame
    pairs: list[CorrelationPair]  # ordenados por |r| descendente (sin diagonal)

    @property
    def labels(self) -> list[str]:
        return list(self.matrix.columns)


@dataclass(frozen=True)
class GrowthClassificationReport:
    """Matriz de confusión al clasificar el crecimiento anual real vs. estimado en categorías."""

    criterion: str  # "relative" | "absolute"
    classes: list[str]
    thresholds_pct: tuple[float, ...]  # cortes aplicados al crecimiento real
    predicted_thresholds_pct: tuple[float, ...]  # cortes aplicados al crecimiento estimado
    matrix: pd.DataFrame  # filas = clase real, columnas = clase estimada (conteos)
    detail: pd.DataFrame  # una fila por observación de prueba
    accuracy: float
    balanced_accuracy: float
    macro_f1: float
    severe_errors: int  # confusiones entre categorías extremas
    recall_by_class: dict[str, float]
    precision_by_class: dict[str, float]
    mean_abs_growth_error_pp: float
    mean_growth_bias_pp: float  # > 0: el modelo sobreestima el ritmo de crecimiento
    growth_rank_correlation: float  # Spearman entre crecimiento real y estimado

    @property
    def n_obs(self) -> int:
        return int(self.matrix.to_numpy().sum())

    @property
    def n_correct(self) -> int:
        return int(sum(self.matrix.iat[i, i] for i in range(len(self.classes))))


__all__ = [
    "CorrelationAnalysis",
    "CorrelationPair",
    "DatasetStatus",
    "GrowthClassificationReport",
    "Insight",
    "InsightTone",
    "ExperimentBundle",
    "InitializationResult",
    "KpiSummary",
    "ModelingBenchmarks",
    "PanelSnapshot",
    "ProjectionResult",
    "SyncReport",
]
