"""Orquestación de los Experimentos A y B, caché de modelos y simulador de proyección."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.application.dto import ExperimentBundle, ModelingBenchmarks, ProjectionResult
from src.application.services.modeling_engine import (
    evaluate_by_department,
    extract_linear_coefficients,
    run_regression_benchmark,
    temporal_train_test_split,
)
from src.core.constants import MODEL_PIPELINE_VERSION
from src.core.logging import get_logger
from src.domain.repositories.model_store import ModelArtifactStore
from src.domain.services.panel_rules import PANEL_COLUMNS

logger = get_logger(__name__)

NUMERIC_A: list[str] = [
    "poblacion",
    "pib_miles_usd",
    "anio",
    "evento_nacionalizacion_2011",
    "evento_pandemia_2020",
]
NUMERIC_B: list[str] = ["vehiculos_lag1", *NUMERIC_A]
CAT_COLS: list[str] = ["departamento"]
TARGET_COL = "vehiculos"
TEST_YEARS = 4
CV_SPLITS = 4
LINEAR_MODELS: frozenset[str] = frozenset({"OLS", "Ridge", "Lasso"})


def panel_fingerprint(panel: pd.DataFrame) -> str:
    """Huella estable de los datos que alimentan el modelado (+ versión del pipeline)."""
    canonical = panel.loc[:, list(PANEL_COLUMNS)].sort_values(["departamento", "anio"]).reset_index(drop=True)
    digest = hashlib.sha256()
    digest.update(
        json.dumps(
            {"pipeline": MODEL_PIPELINE_VERSION, "a": NUMERIC_A, "b": NUMERIC_B, "test_years": TEST_YEARS},
            sort_keys=True,
        ).encode()
    )
    digest.update(canonical.to_csv(index=False, float_format="%.9g").encode("utf-8"))
    return digest.hexdigest()


class ModelingService:
    """Entrena/carga los benchmarks y expone utilidades de evaluación y simulación."""

    def __init__(self, store: ModelArtifactStore) -> None:
        self._store = store

    # --------------------------------------------------------------- Benchmarks
    def get_benchmarks(self, panel: pd.DataFrame) -> ModelingBenchmarks:
        fingerprint = panel_fingerprint(panel)
        cached = self._store.load(fingerprint)
        if cached is not None:
            try:
                return ModelingBenchmarks(
                    exp_a=ExperimentBundle(**cached["exp_a"]),
                    exp_b=ExperimentBundle(**cached["exp_b"]),
                    fingerprint=fingerprint,
                )
            except (KeyError, TypeError) as exc:
                logger.warning("Caché de modelos incompatible, se reentrenará: %s", exc)

        logger.info("Entrenando Experimentos A y B (huella %s)...", fingerprint[:12])
        benchmarks = self._train(panel, fingerprint)
        self._store.save(
            fingerprint,
            {
                "exp_a": self._bundle_to_dict(benchmarks.exp_a),
                "exp_b": self._bundle_to_dict(benchmarks.exp_b),
            },
        )
        return benchmarks

    @staticmethod
    def _bundle_to_dict(bundle: ExperimentBundle) -> dict[str, object]:
        return {
            "result": bundle.result,
            "train": bundle.train,
            "test": bundle.test,
            "cutoff": bundle.cutoff,
            "numeric_features": bundle.numeric_features,
        }

    @staticmethod
    def _train(panel: pd.DataFrame, fingerprint: str) -> ModelingBenchmarks:
        df = panel.loc[:, list(PANEL_COLUMNS)].sort_values(["departamento", "anio"]).reset_index(drop=True)

        train_a, test_a, cutoff_a = temporal_train_test_split(df, test_years=TEST_YEARS, year_col="anio")
        res_a = run_regression_benchmark(
            df_train=train_a,
            df_test=test_a,
            numeric_features=NUMERIC_A,
            categorical_features=CAT_COLS,
            target_col=TARGET_COL,
            experiment_name="Experimento A (Estructural sin lag)",
            n_cv_splits=CV_SPLITS,
        )

        df_b = df.dropna(subset=["vehiculos_lag1"]).reset_index(drop=True)
        train_b, test_b, cutoff_b = temporal_train_test_split(df_b, test_years=TEST_YEARS, year_col="anio")
        res_b = run_regression_benchmark(
            df_train=train_b,
            df_test=test_b,
            numeric_features=NUMERIC_B,
            categorical_features=CAT_COLS,
            target_col=TARGET_COL,
            experiment_name="Experimento B (Predictivo a 1 año con lag1)",
            n_cv_splits=CV_SPLITS,
        )

        return ModelingBenchmarks(
            exp_a=ExperimentBundle(res_a, train_a, test_a, cutoff_a, list(NUMERIC_A)),
            exp_b=ExperimentBundle(res_b, train_b, test_b, cutoff_b, list(NUMERIC_B)),
            fingerprint=fingerprint,
        )

    # --------------------------------------------------------------- Evaluación
    @staticmethod
    def predictions_frame(bundle: ExperimentBundle, model_name: str) -> pd.DataFrame:
        """Real vs. predicho en el conjunto de prueba para un modelo."""
        pred_df = bundle.test[["departamento", "anio", TARGET_COL]].copy()
        pred_df["predicho"] = bundle.result.test_predictions[model_name]
        return pred_df

    @staticmethod
    def errors_by_department(bundle: ExperimentBundle, model_name: str) -> pd.DataFrame:
        return evaluate_by_department(bundle.test, bundle.result.test_predictions[model_name])

    @staticmethod
    def linear_coefficients(bundle: ExperimentBundle, model_name: str) -> pd.DataFrame | None:
        if model_name not in LINEAR_MODELS:
            return None
        return extract_linear_coefficients(bundle.result.fitted_models[model_name])

    @staticmethod
    def coefficient_of(bundle: ExperimentBundle, model_name: str, variable: str) -> float | None:
        """Coeficiente estandarizado de una variable en un modelo lineal (None si no es lineal)."""
        if model_name not in LINEAR_MODELS:
            return None
        coefs = extract_linear_coefficients(bundle.result.fitted_models[model_name])
        match = coefs.loc[coefs["variable"] == variable, "coeficiente"]
        return float(match.iloc[0]) if not match.empty else None

    # --------------------------------------------------------------- Simulación
    @staticmethod
    def simulate_projection(
        benchmarks: ModelingBenchmarks,
        panel: pd.DataFrame,
        *,
        department: str,
        gdp_growth_pct: float,
        population_growth_pct: float,
    ) -> ProjectionResult:
        """Proyecta el año siguiente al último observado con los mejores modelos A y B."""
        base_year = int(panel["anio"].max())
        target_year = base_year + 1
        base = panel.loc[(panel["departamento"] == department) & (panel["anio"] == base_year)].iloc[0]

        sim_pob = float(base["poblacion"]) * (1.0 + population_growth_pct / 100.0)
        sim_pib = float(base["pib_miles_usd"]) * (1.0 + gdp_growth_pct / 100.0)
        sim_lag1 = float(base["vehiculos"])

        input_b = pd.DataFrame(
            [
                {
                    "vehiculos_lag1": sim_lag1,
                    "poblacion": sim_pob,
                    "pib_miles_usd": sim_pib,
                    "anio": target_year,
                    "evento_nacionalizacion_2011": 0,
                    "evento_pandemia_2020": 0,
                    "departamento": department,
                }
            ]
        )
        input_a = input_b.drop(columns=["vehiculos_lag1"])

        best_b = benchmarks.exp_b.result.best_model_name
        best_a = benchmarks.exp_a.result.best_model_name
        pred_b = float(np.clip(benchmarks.exp_b.result.fitted_models[best_b].predict(input_b)[0], 1.0, None))
        pred_a = float(np.clip(benchmarks.exp_a.result.fitted_models[best_a].predict(input_a)[0], 1.0, None))

        return ProjectionResult(
            department=department,
            base_year=base_year,
            target_year=target_year,
            base_vehicles=sim_lag1,
            base_motorization=float(base["tasa_motorizacion"]),
            projected_population=sim_pob,
            projected_gdp_miles_usd=sim_pib,
            predictive_model=best_b,
            predictive_value=pred_b,
            structural_model=best_a,
            structural_value=pred_a,
        )
