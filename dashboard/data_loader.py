"""Capa de carga de datos, cálculo de indicadores, modelos y catálogo de gráficos.

Centraliza el acceso al panel procesado (``data/processed/panel_parque_automotor.csv``),
la ejecución reproducible de los Experimentos A y B mediante ``src.modeling`` y los
metadatos de las 14 figuras exportadas en ``reports/figures/``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import streamlit as st

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modeling import (  # noqa: E402
    ExperimentResult,
    run_regression_benchmark,
    temporal_train_test_split,
)

DATA_PATH: Path = PROJECT_ROOT / "data" / "processed" / "panel_parque_automotor.csv"
FIGURES_DIR: Path = PROJECT_ROOT / "reports" / "figures"
BENCHMARKS_CACHE_PATH: Path = Path(__file__).resolve().parent / "cache" / "modeling_benchmarks.joblib"

EJE_TRONCAL: tuple[str, ...] = ("Santa Cruz", "La Paz", "Cochabamba")

NUMERIC_A: list[str] = [
    "poblacion",
    "pib_miles_usd",
    "anio",
    "evento_nacionalizacion_2011",
    "evento_pandemia_2020",
]
NUMERIC_B: list[str] = [
    "vehiculos_lag1",
    "poblacion",
    "pib_miles_usd",
    "anio",
    "evento_nacionalizacion_2011",
    "evento_pandemia_2020",
]
CAT_COLS: list[str] = ["departamento"]

DEPT_PALETTE: dict[str, str] = {
    "Santa Cruz": "#0F766E",
    "La Paz": "#1D4ED8",
    "Cochabamba": "#B45309",
    "Tarija": "#7C3AED",
    "Oruro": "#DC2626",
    "Chuquisaca": "#0284C7",
    "Potosí": "#475569",
    "Beni": "#15803D",
    "Pando": "#DB2777",
}


@dataclass(frozen=True)
class FigureSpec:
    """Metadatos descriptivos de una figura exportada en ``reports/figures/``."""

    filename: str
    title: str
    category: str
    phase: str
    description: str
    highlight: str

    @property
    def path(self) -> Path:
        """Ruta absoluta al archivo PNG en disco."""
        return FIGURES_DIR / self.filename


FIGURES_CATALOG: tuple[FigureSpec, ...] = (
    FigureSpec(
        filename="eda_01_evolucion_temporal_eje_troncal.png",
        title="Evolución Temporal: Eje Troncal vs. Resto del País (2003–2024)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Trayectoria histórica del parque automotor en Bolivia diferenciando el peso "
            "del Eje Troncal (Santa Cruz, La Paz y Cochabamba) frente a los otros seis departamentos."
        ),
        highlight=(
            "El parque creció 5.82× (de 443,888 a 2,583,283 vehículos) manteniendo una concentración "
            "casi constante del Eje Troncal cercana al 79.7%."
        ),
    ),
    FigureSpec(
        filename="eda_02_crecimiento_interanual_quiebres.png",
        title="Crecimiento Interanual Nacional y Quiebres Estructurales (2011 y 2020)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Tasa de variación porcentual año contra año del stock vehicular nacional con "
            "señalización de los choques de política pública y pandemia."
        ),
        highlight=(
            "En 2011 (Ley N° 133 de nacionalización) el crecimiento saltó de 6.11% a 12.67% (+121,756 veh.); "
            "en 2020 (COVID-19) se desaceleró a 4.75%."
        ),
    ),
    FigureSpec(
        filename="eda_03_cagr_departamentos.png",
        title="Tasa de Crecimiento Anual Compuesto (CAGR) por Departamento",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Comparación del ritmo compuesto anual de expansión del parque automotor "
            "entre 2003 y 2024 para los nueve departamentos."
        ),
        highlight=(
            "Pando lidera en ritmo relativo (32.47% por base inicial diminuta), seguido de Beni (11.88%) "
            "y Santa Cruz (9.98%); la CAGR nacional es 8.75%."
        ),
    ),
    FigureSpec(
        filename="eda_04_volumen_vs_motorizacion_2024.png",
        title="Escala Absoluta vs. Tasa de Motorización Departamental (2024)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Contraste entre el número total de vehículos registrados y la intensidad "
            "vehicular normalizada por población (vehículos por cada 1,000 habitantes)."
        ),
        highlight=(
            "Santa Cruz (256.4) y Cochabamba (252.8) lideran la motorización; Tarija (237.8) y "
            "Oruro (214.6) superan en densidad a La Paz (192.1)."
        ),
    ),
    FigureSpec(
        filename="eda_05_correlaciones_pearson_spearman.png",
        title="Matrices de Correlación de Pearson y Spearman",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Evaluación de asociaciones lineales (Pearson) y monótonas (Spearman) entre "
            "vehículos, población, PIB departamental, PIB per cápita y rezago vehicular."
        ),
        highlight=(
            "Fuerte colinealidad estructural entre población y PIB (r = 0.87), anticipando "
            "riesgos de varianza inflada en regresión lineal ordinaria."
        ),
    ),
    FigureSpec(
        filename="eda_06_diagnostico_vif.png",
        title="Diagnóstico Formal de Multicolinealidad mediante VIF",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Factor de Inflación de la Varianza (VIF) calculado sobre los predictores "
            "macro-estructurales y la matriz completa con efectos fijos departamentales."
        ),
        highlight=(
            "El VIF alcanza 23.94 en predictores macro y 194.69 con efectos fijos (población), "
            "justificando formalmente la regularización Ridge/Lasso."
        ),
    ),
    FigureSpec(
        filename="mod_01_ols_diagnostico_residuos_expA.png",
        title="Diagnóstico de Supuestos OLS y Transformación Logarítmica (Experimento A)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Evaluación visual y estadística (Shapiro-Wilk) de residuos en escala original "
            "frente a la especificación con objetivo logarítmico."
        ),
        highlight=(
            "La transformación logarítmica empeora la normalidad (W = 0.832 vs. 0.928 en nivel) "
            "y dispara el error fuera de muestra (MAPE > 93%), por lo que fue descartada."
        ),
    ),
    FigureSpec(
        filename="mod_02_comparativa_modelos_expA_expB.png",
        title="Comparativa de Modelos en Test (2021–2024): Experimentos A y B",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Resumen gráfico del desempeño en validación temporal estricta (MAPE % y R²) "
            "para los 7 modelos en ambos experimentos."
        ),
        highlight=(
            "En Experimento A (estructural) gana XGBoost (MAPE 10.75%); en Experimento B "
            "(predictivo con lag1) ganan Lasso (MAPE 2.51%) y Ridge (MAPE 3.31%, mejor MAE/RMSE)."
        ),
    ),
    FigureSpec(
        filename="mod_03_real_vs_predicho_expA.png",
        title="Real vs. Predicho en Test 2021–2024 (Experimento A — Estructural)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Ajuste fuera de muestra sin rezago autorregresivo para evaluar la capacidad "
            "explicativa pura de población, PIB, año y efectos fijos."
        ),
        highlight=(
            "Los modelos regularizados y árboles reducen drásticamente el error porcentual "
            "frente a OLS (27.25%) en departamentos de distinta escala."
        ),
    ),
    FigureSpec(
        filename="mod_04_real_vs_predicho_expB.png",
        title="Real vs. Predicho en Test 2021–2024 (Experimento B — Predictivo a 1 Año)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Proyección a un año vista incorporando el stock vehicular rezagado (vehiculos_lag1) "
            "en el conjunto de prueba temporal 2021–2024."
        ),
        highlight=(
            "Lasso y Ridge extrapolan limpiamente la tendencia creciente (R² = 1.000), mientras "
            "Random Forest y XGBoost quedan acotados por el techo observado en 2020."
        ),
    ),
    FigureSpec(
        filename="mod_05_residuos_vs_predichos_mejores.png",
        title="Residuos vs. Predichos de los Mejores Modelos (Test 2021–2024)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Inspección de dispersión, sesgo sistemático y heterocedasticidad en los "
            "errores de predicción de los modelos líderes de cada experimento."
        ),
        highlight=(
            "En el Experimento B los residuos se estrechan drásticamente en todo el rango "
            "de escala departamental (de Pando a Santa Cruz)."
        ),
    ),
    FigureSpec(
        filename="mod_06_error_por_departamento.png",
        title="Desglose de Error (MAE y MAPE %) por Departamento (2021–2024)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Evaluación granular del error absoluto y porcentual por departamento para "
            "auditar la equidad predictiva entre grandes y pequeños parques."
        ),
        highlight=(
            "Con Lasso (Exp. B), el MAPE es menor a 5.5% en los 9 departamentos: desde 0.42% "
            "en Santa Cruz y 0.47% en Tarija hasta 5.45% en Beni."
        ),
    ),
    FigureSpec(
        filename="mod_07_coeficientes_estandarizados.png",
        title="Interpretabilidad Lineal: Coeficientes Estandarizados (Ridge y Lasso)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Magnitud y signo de los coeficientes sobre variables estandarizadas en los "
            "modelos regularizados para cuantificar la influencia relativa de cada predictor."
        ),
        highlight=(
            "Confirma el protagonismo del PIB, la población y la tendencia temporal, además "
            "de la selección parsimoniosa de variables realizada por Lasso."
        ),
    ),
    FigureSpec(
        filename="mod_08_shap_summary_expA_expB.png",
        title="Interpretabilidad No Lineal: Valores SHAP (XGBoost, Experimentos A y B)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Importancia global y dirección de contribución de cada variable según valores "
            "SHAP en el mejor modelo basado en árboles."
        ),
        highlight=(
            "En Exp. A lideran pib_miles_usd (|SHAP| medio = 76,063 veh.) y poblacion "
            "(54,447 veh.), seguidos de anio (18,068 veh.)."
        ),
    ),
)


@st.cache_data(show_spinner=False)
def load_panel_data() -> pd.DataFrame:
    """Carga el panel procesado validado y agrega etiquetas auxiliares para visualización."""
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo procesado en {DATA_PATH}. Ejecuta primero `python src/etl.py`."
        )
    df = pd.read_csv(DATA_PATH, encoding="utf-8")
    df = df.sort_values(["departamento", "anio"]).reset_index(drop=True)
    df["region"] = np.where(df["es_eje_troncal"] == 1, "Eje Troncal", "Resto del País")
    df["pib_millones_usd"] = df["pib_miles_usd"] / 1000.0
    df["crecimiento_veh_pct"] = df.groupby("departamento")["vehiculos"].pct_change() * 100.0
    df["crecimiento_pib_pct"] = df.groupby("departamento")["pib_miles_usd"].pct_change() * 100.0
    return df


def compute_cagr_table(df: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    """Calcula la tabla de crecimiento compuesto (CAGR) por departamento entre dos años."""
    n_years = max(end_year - start_year, 1)
    d_start = df.loc[df["anio"] == start_year].set_index("departamento")
    d_end = df.loc[df["anio"] == end_year].set_index("departamento")
    common_depts = [d for d in d_end.index if d in d_start.index]

    rows: list[dict[str, Any]] = []
    total_end_veh = float(d_end.loc[common_depts, "vehiculos"].sum()) if common_depts else 1.0

    for dept in common_depts:
        v0 = float(d_start.loc[dept, "vehiculos"])
        v1 = float(d_end.loc[dept, "vehiculos"])
        m0 = float(d_start.loc[dept, "tasa_motorizacion"])
        m1 = float(d_end.loc[dept, "tasa_motorizacion"])
        p1 = float(d_end.loc[dept, "poblacion"])
        pib_pc1 = float(d_end.loc[dept, "pib_per_capita_usd"])
        pib_m1 = float(d_end.loc[dept, "pib_millones_usd"])
        region = str(d_end.loc[dept, "region"])

        cagr_veh = ((v1 / v0) ** (1.0 / n_years) - 1.0) * 100.0 if v0 > 0 else np.nan
        cagr_mot = ((m1 / m0) ** (1.0 / n_years) - 1.0) * 100.0 if m0 > 0 else np.nan

        rows.append(
            {
                "Departamento": dept,
                "Región": region,
                f"Vehículos ({start_year})": int(round(v0)),
                f"Vehículos ({end_year})": int(round(v1)),
                "Multiplicador (×)": v1 / v0 if v0 > 0 else np.nan,
                "CAGR Vehículos (%)": cagr_veh,
                "CAGR Motorización (%)": cagr_mot,
                f"Motorización ({end_year})": m1,
                f"Población ({end_year})": int(round(p1)),
                f"PIB ({end_year}, M USD)": pib_m1,
                f"PIB per Cápita ({end_year}, USD)": pib_pc1,
                "Participación (%)": (v1 / total_end_veh) * 100.0 if total_end_veh > 0 else 0.0,
            }
        )

    return pd.DataFrame(rows).sort_values(f"Vehículos ({end_year})", ascending=False).reset_index(drop=True)


def compute_national_series(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega la serie anual para el conjunto de departamentos presentes en ``df``."""
    agg = (
        df.groupby("anio", as_index=False)
        .agg(
            vehiculos=("vehiculos", "sum"),
            poblacion=("poblacion", "sum"),
            pib_miles_usd=("pib_miles_usd", "sum"),
        )
        .sort_values("anio")
        .reset_index(drop=True)
    )
    agg["tasa_motorizacion"] = (agg["vehiculos"] / agg["poblacion"]) * 1000.0
    agg["pib_per_capita_usd"] = (agg["pib_miles_usd"] * 1000.0) / agg["poblacion"]
    agg["pib_millones_usd"] = agg["pib_miles_usd"] / 1000.0
    agg["crecimiento_interanual_pct"] = agg["vehiculos"].pct_change() * 100.0
    agg["vehiculos_netos_anio"] = agg["vehiculos"].diff()
    return agg


def _train_and_save_benchmarks() -> dict[str, Any]:
    """Entrena los Experimentos A y B desde cero y persiste el caché en disco."""
    df = load_panel_data()

    train_a, test_a, cutoff_a = temporal_train_test_split(df, test_years=4, year_col="anio")
    res_a: ExperimentResult = run_regression_benchmark(
        df_train=train_a,
        df_test=test_a,
        numeric_features=NUMERIC_A,
        categorical_features=CAT_COLS,
        target_col="vehiculos",
        experiment_name="Experimento A (Estructural sin lag)",
        n_cv_splits=4,
    )

    df_b = df.dropna(subset=["vehiculos_lag1"]).reset_index(drop=True)
    train_b, test_b, cutoff_b = temporal_train_test_split(df_b, test_years=4, year_col="anio")
    res_b: ExperimentResult = run_regression_benchmark(
        df_train=train_b,
        df_test=test_b,
        numeric_features=NUMERIC_B,
        categorical_features=CAT_COLS,
        target_col="vehiculos",
        experiment_name="Experimento B (Predictivo a 1 año con lag1)",
        n_cv_splits=4,
    )

    payload: dict[str, Any] = {
        "data_mtime": DATA_PATH.stat().st_mtime,
        "exp_a": {
            "result": res_a,
            "train": train_a,
            "test": test_a,
            "cutoff": cutoff_a,
            "numeric_features": NUMERIC_A,
        },
        "exp_b": {
            "result": res_b,
            "train": train_b,
            "test": test_b,
            "cutoff": cutoff_b,
            "numeric_features": NUMERIC_B,
        },
    }
    BENCHMARKS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(payload, BENCHMARKS_CACHE_PATH, compress=3)
    return payload


@st.cache_resource(show_spinner="Cargando modelos validados (Experimentos A y B)...")
def load_modeling_benchmarks() -> dict[str, Any]:
    """Carga los Experimentos A y B desde caché en disco (o entrena si no existe/cambió el CSV)."""
    current_mtime = DATA_PATH.stat().st_mtime
    if BENCHMARKS_CACHE_PATH.exists():
        try:
            cached = joblib.load(BENCHMARKS_CACHE_PATH)
            if isinstance(cached, dict) and cached.get("data_mtime") == current_mtime:
                return cached
        except Exception:
            pass
    return _train_and_save_benchmarks()


def get_available_figures() -> list[FigureSpec]:
    """Retorna el catálogo de figuras cuya imagen existe físicamente en ``reports/figures/``."""
    return [fig for fig in FIGURES_CATALOG if fig.path.exists()]
