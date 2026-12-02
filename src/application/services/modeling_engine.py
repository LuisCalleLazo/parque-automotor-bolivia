"""Utilidades de modelado, validación temporal y métricas sin fuga de datos.

Provee funciones modulares y reproducibles (``RANDOM_STATE = 42``) para:
- División temporal estricta (Train histórico vs. últimos ``test_years`` años).
- Validación cruzada temporal por año calendario (``PanelTimeSeriesSplit``) que
  nunca divide un mismo año entre entrenamiento y validación.
- Construcción de pipelines ``scikit-learn`` (``ColumnTransformer`` +
  ``StandardScaler`` + ``OneHotEncoder``) ajustados exclusivamente en Train.
- Evaluación unificada de ``R2``, ``R2_Ajustado``, ``MAE``, ``RMSE`` y ``MAPE (%)``,
  además del desglose de errores por departamento y extracción de coeficientes.

Ubicación original: ``src/modeling.py`` (se conserva como alias de compatibilidad
para los notebooks).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score, root_mean_squared_error
from sklearn.model_selection import BaseCrossValidator, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

RANDOM_STATE: int = 42


class PanelTimeSeriesSplit(BaseCrossValidator):
    """Validador cruzado temporal por bloques de años completos para datos de panel.

    Garantiza que todas las observaciones de los 9 departamentos pertenecientes a un
    mismo año caigan juntas en entrenamiento o en validación, preservando el orden
    cronológico estricto sin fuga temporal.
    """

    def __init__(self, years: np.ndarray | pd.Series, n_splits: int = 4, val_years: int = 2) -> None:
        self.years = np.asarray(years)
        self.n_splits = n_splits
        self.val_years = val_years

    def get_n_splits(self, X: Any = None, y: Any = None, groups: Any = None) -> int:
        return self.n_splits

    def split(self, X: Any, y: Any = None, groups: Any = None) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        unique_years = np.sort(np.unique(self.years))
        total_years = len(unique_years)
        min_train_years = total_years - self.n_splits * self.val_years
        if min_train_years < 4:
            # Ajustar dinámicamente con ventana de 1 año si la serie es corta
            val_span = 1
            min_train_years = total_years - self.n_splits * val_span
        else:
            val_span = self.val_years

        if min_train_years < 3:
            raise ValueError(
                f"Años insuficientes ({total_years}) para n_splits={self.n_splits} en PanelTimeSeriesSplit."
            )

        for fold in range(self.n_splits):
            train_end_idx = min_train_years + fold * val_span
            val_end_idx = train_end_idx + val_span
            train_years = unique_years[:train_end_idx]
            val_years_arr = unique_years[train_end_idx:val_end_idx]

            train_idx = np.where(np.isin(self.years, train_years))[0]
            val_idx = np.where(np.isin(self.years, val_years_arr))[0]
            yield train_idx, val_idx


def temporal_train_test_split(
    df: pd.DataFrame,
    test_years: int = 4,
    year_col: str = "anio",
) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Divide un panel cronológicamente dejando los últimos ``test_years`` años para Test.

    Retorna ``(df_train, df_test, cutoff_year)`` donde ``df_train`` contiene
    ``anio <= cutoff_year`` y ``df_test`` contiene ``anio > cutoff_year``.
    """
    max_year = int(df[year_col].max())
    cutoff_year = max_year - test_years

    df_sorted = df.sort_values([year_col, "departamento"]).reset_index(drop=True)
    df_train = df_sorted.loc[df_sorted[year_col] <= cutoff_year].copy().reset_index(drop=True)
    df_test = df_sorted.loc[df_sorted[year_col] > cutoff_year].copy().reset_index(drop=True)

    assert not df_train.empty and not df_test.empty, "Split temporal generó un conjunto vacío."
    assert int(df_train[year_col].max()) < int(df_test[year_col].min()), (
        "Violación de orden temporal: existe traslape entre Train y Test."
    )
    return df_train, df_test, cutoff_year


def evaluate_predictions(
    y_true: np.ndarray | pd.Series,
    y_pred: np.ndarray | pd.Series,
    n_features: int,
) -> dict[str, float]:
    """Calcula R2, R2 Ajustado, MAE, RMSE y MAPE (%) en escala original."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    n = len(y_t)

    r2 = float(r2_score(y_t, y_p))
    if n > n_features + 1:
        r2_adj = float(1.0 - (1.0 - r2) * (n - 1) / (n - n_features - 1))
    else:
        r2_adj = float("nan")

    mae = float(mean_absolute_error(y_t, y_p))
    rmse = float(root_mean_squared_error(y_t, y_p))
    mape = float(mean_absolute_percentage_error(y_t, y_p) * 100.0)

    return {
        "R2": r2,
        "R2_Ajustado": r2_adj,
        "MAE": mae,
        "RMSE": rmse,
        "MAPE_pct": mape,
    }


def evaluate_by_department(
    df_test: pd.DataFrame,
    y_pred: np.ndarray | pd.Series,
    target_col: str = "vehiculos",
    dept_col: str = "departamento",
) -> pd.DataFrame:
    """Calcula MAE, RMSE, MAPE (%) y sesgo medio por departamento en el conjunto de prueba."""
    eval_df = df_test[[dept_col, "anio", target_col]].copy()
    eval_df["y_pred"] = np.asarray(y_pred, dtype=float)
    eval_df["error"] = eval_df["y_pred"] - eval_df[target_col]
    eval_df["abs_error"] = eval_df["error"].abs()
    eval_df["ape_pct"] = (eval_df["abs_error"] / eval_df[target_col]) * 100.0

    rows = []
    for dept, grp in eval_df.groupby(dept_col):
        rows.append(
            {
                "departamento": dept,
                "vehiculos_prom_test": float(grp[target_col].mean()),
                "MAE": float(grp["abs_error"].mean()),
                "RMSE": float(np.sqrt(np.mean(grp["error"] ** 2))),
                "MAPE_pct": float(grp["ape_pct"].mean()),
                "sesgo_medio": float(grp["error"].mean()),
            }
        )
    return pd.DataFrame(rows).sort_values("MAPE_pct", ascending=True).reset_index(drop=True)


def build_preprocessor(
    numeric_features: list[str],
    categorical_features: list[str],
    drop_first: bool = False,
) -> ColumnTransformer:
    """Construye un ColumnTransformer sin data leakage (StandardScaler + OneHotEncoder)."""
    ohe_drop = "first" if drop_first else None
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numeric_features),
            (
                "cat",
                OneHotEncoder(drop=ohe_drop, handle_unknown="ignore", sparse_output=False),
                categorical_features,
            ),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def get_feature_names(fitted_estimator: Any) -> list[str]:
    """Extrae los nombres finales de columnas transformadas desde un Pipeline o TTR."""
    pipe = fitted_estimator.regressor_ if isinstance(fitted_estimator, TransformedTargetRegressor) else fitted_estimator
    pre: ColumnTransformer = pipe.named_steps["preprocessor"]
    return [str(name) for name in pre.get_feature_names_out()]


def extract_linear_coefficients(fitted_estimator: Any) -> pd.DataFrame:
    """Extrae coeficientes estandarizados de un Pipeline lineal (OLS, Ridge o Lasso)."""
    pipe = fitted_estimator.regressor_ if isinstance(fitted_estimator, TransformedTargetRegressor) else fitted_estimator
    feature_names = get_feature_names(fitted_estimator)
    model = pipe.named_steps["model"]
    coefs = np.asarray(model.coef_, dtype=float).ravel()

    df_coef = pd.DataFrame(
        {
            "variable": feature_names,
            "coeficiente": coefs,
            "abs_coeficiente": np.abs(coefs),
        }
    ).sort_values("abs_coeficiente", ascending=False).reset_index(drop=True)
    return df_coef


@dataclass
class ExperimentResult:
    """Contenedor tipado con métricas, modelos ajustados y predicciones de un experimento."""

    experiment_name: str
    metrics_table: pd.DataFrame
    fitted_models: dict[str, Any]
    train_predictions: dict[str, np.ndarray]
    test_predictions: dict[str, np.ndarray]
    best_params: dict[str, dict[str, Any]]
    best_model_name: str
    best_tree_model_name: str


def run_regression_benchmark(
    df_train: pd.DataFrame,
    df_test: pd.DataFrame,
    numeric_features: list[str],
    categorical_features: list[str],
    target_col: str = "vehiculos",
    experiment_name: str = "Experimento",
    n_cv_splits: int = 4,
) -> ExperimentResult:
    """Entrena y evalúa OLS, OLS (Log), Ridge, Ridge (Log), Lasso, RandomForest y XGBoost.

    Toda selección de hiperparámetros usa ``PanelTimeSeriesSplit`` sobre ``df_train``
    optimizando ``neg_mean_absolute_percentage_error`` (MAPE) para respetar la
    heterogeneidad de escala entre departamentos (Santa Cruz vs. Pando).
    """
    feature_cols = numeric_features + categorical_features
    X_train = df_train[feature_cols].copy()
    y_train = df_train[target_col].to_numpy(dtype=float)
    X_test = df_test[feature_cols].copy()
    y_test = df_test[target_col].to_numpy(dtype=float)

    cv = PanelTimeSeriesSplit(years=df_train["anio"].to_numpy(), n_splits=n_cv_splits, val_years=2)
    scoring = "neg_mean_absolute_percentage_error"

    model_specs: list[tuple[str, Any, dict[str, list[Any]] | None]] = [
        (
            "OLS",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=True)),
                    ("model", LinearRegression()),
                ]
            ),
            None,
        ),
        (
            "OLS (Log-Target)",
            TransformedTargetRegressor(
                regressor=Pipeline(
                    [
                        ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=True)),
                        ("model", LinearRegression()),
                    ]
                ),
                func=np.log,
                inverse_func=np.exp,
            ),
            None,
        ),
        (
            "Ridge",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=False)),
                    ("model", Ridge(random_state=RANDOM_STATE)),
                ]
            ),
            {"model__alpha": [0.01, 0.1, 0.5, 1.0, 5.0, 10.0, 25.0, 50.0, 100.0]},
        ),
        (
            "Ridge (Log-Target)",
            TransformedTargetRegressor(
                regressor=Pipeline(
                    [
                        ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=False)),
                        ("model", Ridge(random_state=RANDOM_STATE)),
                    ]
                ),
                func=np.log,
                inverse_func=np.exp,
            ),
            {"regressor__model__alpha": [0.01, 0.1, 0.5, 1.0, 5.0, 10.0, 25.0, 50.0]},
        ),
        (
            "Lasso",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=False)),
                    ("model", Lasso(random_state=RANDOM_STATE, max_iter=100_000, tol=1e-3)),
                ]
            ),
            {"model__alpha": [10.0, 50.0, 100.0, 250.0, 500.0, 1000.0, 2500.0]},
        ),
        (
            "RandomForest",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=False)),
                    (
                        "model",
                        RandomForestRegressor(
                            random_state=RANDOM_STATE,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
            {
                "model__n_estimators": [200, 400],
                "model__max_depth": [3, 4, 5, 6],
                "model__min_samples_leaf": [2, 3, 5],
            },
        ),
        (
            "XGBoost",
            Pipeline(
                [
                    ("preprocessor", build_preprocessor(numeric_features, categorical_features, drop_first=False)),
                    (
                        "model",
                        XGBRegressor(
                            objective="reg:squarederror",
                            random_state=RANDOM_STATE,
                            subsample=0.85,
                            colsample_bytree=0.85,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
            {
                "model__n_estimators": [150, 300],
                "model__max_depth": [3, 4, 5],
                "model__learning_rate": [0.03, 0.08],
                "model__min_child_weight": [2, 4],
                "model__reg_lambda": [1.0, 5.0],
            },
        ),
    ]

    rows: list[dict[str, Any]] = []
    fitted_models: dict[str, Any] = {}
    train_predictions: dict[str, np.ndarray] = {}
    test_predictions: dict[str, np.ndarray] = {}
    best_params: dict[str, dict[str, Any]] = {}

    for name, estimator, param_grid in model_specs:
        if param_grid is not None:
            search = GridSearchCV(
                estimator=estimator,
                param_grid=param_grid,
                cv=cv,
                scoring=scoring,
                refit=True,
                n_jobs=1,
            )
            search.fit(X_train, y_train)
            best_est = search.best_estimator_
            best_params[name] = search.best_params_
            cv_mape = float(-search.best_score_ * 100.0)
        else:
            best_est = estimator.fit(X_train, y_train)
            best_params[name] = {}
            # Calcular CV MAPE sin tuning para referencia homogénea
            fold_mapes = []
            for tr_idx, va_idx in cv.split(X_train):
                clone_est = _clone_estimator(estimator)
                clone_est.fit(X_train.iloc[tr_idx], y_train[tr_idx])
                va_pred = np.clip(clone_est.predict(X_train.iloc[va_idx]), a_min=1.0, a_max=None)
                fold_mapes.append(mean_absolute_percentage_error(y_train[va_idx], va_pred) * 100.0)
            cv_mape = float(np.mean(fold_mapes))

        n_transformed = len(get_feature_names(best_est))
        y_pred_train = np.clip(best_est.predict(X_train), a_min=1.0, a_max=None)
        y_pred_test = np.clip(best_est.predict(X_test), a_min=1.0, a_max=None)

        train_m = evaluate_predictions(y_train, y_pred_train, n_features=n_transformed)
        test_m = evaluate_predictions(y_test, y_pred_test, n_features=n_transformed)

        fitted_models[name] = best_est
        train_predictions[name] = y_pred_train
        test_predictions[name] = y_pred_test

        rows.append(
            {
                "Modelo": name,
                "CV_MAPE_pct": cv_mape,
                "Train_R2": train_m["R2"],
                "Train_R2_Adj": train_m["R2_Ajustado"],
                "Train_MAE": train_m["MAE"],
                "Train_RMSE": train_m["RMSE"],
                "Train_MAPE_pct": train_m["MAPE_pct"],
                "Test_R2": test_m["R2"],
                "Test_R2_Adj": test_m["R2_Ajustado"],
                "Test_MAE": test_m["MAE"],
                "Test_RMSE": test_m["RMSE"],
                "Test_MAPE_pct": test_m["MAPE_pct"],
            }
        )

    metrics_table = pd.DataFrame(rows).sort_values("Test_MAPE_pct", ascending=True).reset_index(drop=True)
    best_model_name = str(metrics_table.iloc[0]["Modelo"])

    tree_rows = metrics_table.loc[metrics_table["Modelo"].isin(["RandomForest", "XGBoost"])]
    best_tree_model_name = str(tree_rows.iloc[0]["Modelo"])

    return ExperimentResult(
        experiment_name=experiment_name,
        metrics_table=metrics_table,
        fitted_models=fitted_models,
        train_predictions=train_predictions,
        test_predictions=test_predictions,
        best_params=best_params,
        best_model_name=best_model_name,
        best_tree_model_name=best_tree_model_name,
    )


def _clone_estimator(estimator: Any) -> Any:
    """Clona un estimador scikit-learn de forma segura."""
    from sklearn.base import clone

    return clone(estimator)
