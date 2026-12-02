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
    "Santa Cruz": "#114B47",
    "La Paz": "#2B5B84",
    "Cochabamba": "#C2572D",
    "Tarija": "#7D4E7A",
    "Oruro": "#B88628",
    "Chuquisaca": "#3B827B",
    "Potosí": "#64748B",
    "Beni": "#5E8B42",
    "Pando": "#B4536E",
}

MODEL_LABELS_ES: dict[str, str] = {
    "OLS": "Regresión Lineal (OLS)",
    "OLS (Log-Target)": "Regresión Lineal (Objetivo Logarítmico)",
    "Ridge": "Regresión Ridge",
    "Ridge (Log-Target)": "Regresión Ridge (Objetivo Logarítmico)",
    "Lasso": "Regresión Lasso",
    "RandomForest": "Bosque Aleatorio (Random Forest)",
    "XGBoost": "XGBoost",
}


def format_model_name(raw_name: str) -> str:
    """Devuelve el nombre técnico legible en español de un modelo del benchmark."""
    return MODEL_LABELS_ES.get(raw_name, raw_name)


FEATURE_LABELS_ES: dict[str, str] = {
    "vehiculos_lag1": "Parque del año previo",
    "pib_miles_usd": "PIB departamental",
    "poblacion": "Población",
    "anio": "Tendencia anual (Año)",
    "evento_nacionalizacion_2011": "Nacionalización 2011 (Ley 133)",
    "evento_pandemia_2020": "Pandemia COVID-19 (2020)",
}


def format_feature_name(raw_var: str) -> str:
    """Traduce nombres internos de variables y dummies a español claro para todo público."""
    if raw_var in FEATURE_LABELS_ES:
        return FEATURE_LABELS_ES[raw_var]
    if raw_var.startswith("departamento_"):
        dept = raw_var.replace("departamento_", "", 1)
        return f"Efecto fijo: {dept}"
    return raw_var


@dataclass(frozen=True)
class FigureSpec:
    """Metadatos descriptivos y guía de lectura de una figura en ``reports/figures/``."""

    filename: str
    title: str
    category: str
    phase: str
    description: str
    how_to_read: str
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
            "Muestra cuántos vehículos circularon cada año separando el Eje Troncal "
            "(Santa Cruz, La Paz y Cochabamba) de los otros seis departamentos."
        ),
        how_to_read=(
            "Si la franja del Eje Troncal es mucho más ancha y empinada que la del resto, significa que "
            "casi 8 de cada 10 autos nuevos siguen concentrándose en esas tres ciudades año tras año."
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
            "Mide qué porcentaje aumentó el total de vehículos cada año respecto al año inmediato anterior."
        ),
        how_to_read=(
            "Si ves un pico muy alto (como en 2011), significa que hubo una entrada extraordinaria de autos "
            "en un solo año; si la línea baja (como en 2020), significa que entraron menos autos nuevos, "
            "aunque mientras esté por encima de 0% el total acumulado siguió subiendo."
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
            "Resume la velocidad promedio anual a la que creció el parque automotor de cada departamento "
            "entre 2003 y 2024."
        ),
        how_to_read=(
            "Si un departamento tiene una barra muy larga (como Pando con 32.5%), no significa que tenga más "
            "autos en total, sino que empezó desde casi cero (28 vehículos en 2003) y se multiplicó muy rápido."
        ),
        highlight=(
            "Pando lidera en ritmo relativo (32.47% por efecto base), seguido de Beni (11.88%) "
            "y Santa Cruz (9.98%); el promedio nacional compuesto es 8.75%."
        ),
    ),
    FigureSpec(
        filename="eda_04_volumen_vs_motorizacion_2024.png",
        title="Escala Absoluta vs. Tasa de Motorización Departamental (2024)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Compara la cantidad bruta de vehículos (izquierda) frente a cuántos vehículos existen por cada "
            "1,000 habitantes (derecha)."
        ),
        how_to_read=(
            "Si un departamento baja de puesto al pasar del gráfico izquierdo al derecho (como La Paz), "
            "significa que tiene muchos autos en total por su gran población, pero menos autos por persona "
            "que departamentos más pequeños pero con mayor ingreso per cápita (como Tarija)."
        ),
        highlight=(
            "Santa Cruz (256.4) y Cochabamba (252.8) lideran la motorización; Tarija (237.8) y "
            "Oruro (214.6) superan en densidad por habitante a La Paz (192.1)."
        ),
    ),
    FigureSpec(
        filename="eda_05_correlaciones_pearson_spearman.png",
        title="Matrices de Correlación de Pearson y Spearman",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Mide qué tan conectadas se mueven dos variables entre sí (de -1 a +1)."
        ),
        how_to_read=(
            "Si una casilla se acerca a +1.00 (color intenso), significa que cuando una variable sube la otra "
            "también sube casi al mismo ritmo. Como Población y PIB tienen 0.87 entre sí, meter ambas en un "
            "modelo simple confunde el peso individual de cada una."
        ),
        highlight=(
            "Fuerte colinealidad estructural entre población y PIB (r = 0.87), anticipando "
            "inestabilidad en una regresión lineal ordinaria sin regularización."
        ),
    ),
    FigureSpec(
        filename="eda_06_diagnostico_vif.png",
        title="Diagnóstico Formal de Multicolinealidad mediante VIF",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "El VIF (Factor de Inflación de la Varianza) detecta si las variables explicativas repiten "
            "información entre ellas."
        ),
        how_to_read=(
            "En estadística, si el VIF supera 10 se considera alerta roja de redundancia. Ver barras que "
            "pasan de 23 o llegan a 194 significa que es indispensable usar modelos regularizados (Ridge o Lasso) "
            "para estabilizar las estimaciones."
        ),
        highlight=(
            "El VIF alcanza 23.94 en predictores macro y 194.69 con efectos fijos (población), "
            "justificando formalmente la regularización Ridge y Lasso."
        ),
    ),
    FigureSpec(
        filename="mod_01_ols_diagnostico_residuos_expA.png",
        title="Diagnóstico de Supuestos OLS y Transformación Logarítmica (Experimento A)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Comprueba si los errores del modelo lineal básico siguen una distribución equilibrada en escala "
            "normal frente a escala logarítmica."
        ),
        how_to_read=(
            "En los gráficos Q-Q, si los puntos se despegan mucho de la línea diagonal significa que los errores "
            "están deformados. Como en escala logarítmica se desvían aún más, significa que transformar a logaritmo "
            "empeora el pronóstico y exagera los valores grandes al volver a unidades reales."
        ),
        highlight=(
            "La transformación logarítmica empeora la normalidad (W = 0.832 vs. 0.928 en nivel) "
            "y dispara el error fuera de muestra (MAPE > 93%), por lo que fue descartada."
        ),
    ),
    FigureSpec(
        filename="mod_02_comparativa_modelos_expA_expB.png",
        title="Comparativa de Modelos en Prueba (2021–2024): Experimentos A y B",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Compara qué porcentaje se equivoca cada modelo (MAPE %) al predecir los años 2021–2024 que nunca "
            "vio durante su entrenamiento."
        ),
        how_to_read=(
            "Aquí menos es mejor: cuanto más corta es la barra de MAPE (%), más preciso es el modelo. "
            "Si comparas A contra B, verás que conocer cuántos autos había el año anterior (Experimento B) "
            "reduce el error de ~10.8% a solo 2.5%."
        ),
        highlight=(
            "En el Experimento A (estructural) lidera XGBoost (MAPE 10.75%); en el Experimento B "
            "(predictivo con año previo) lideran Lasso (MAPE 2.51%) y Ridge (MAPE 3.31%, mejor MAE/RMSE)."
        ),
    ),
    FigureSpec(
        filename="mod_03_real_vs_predicho_expA.png",
        title="Real frente a Predicho en Prueba 2021–2024 (Experimento A — Estructural)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Compara el número real de vehículos contra lo que estimó el modelo usando solo población, PIB y año."
        ),
        how_to_read=(
            "La diagonal punteada es el acierto exacto. Si los puntos caen cerca de esa línea, significa que "
            "la población y el PIB por sí solos explican bien el tamaño del parque; si se alejan abajo o arriba, "
            "el modelo subestimó o sobreestimó ese año."
        ),
        highlight=(
            "Los modelos regularizados y árboles reducen drásticamente el error porcentual "
            "frente a la regresión lineal ordinaria (27.25%) en departamentos de distinta escala."
        ),
    ),
    FigureSpec(
        filename="mod_04_real_vs_predicho_expB.png",
        title="Real frente a Predicho en Prueba 2021–2024 (Experimento B — Predictivo a 1 Año)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Muestra la precisión al proyectar un año hacia adelante apoyándose en el parque del año previo."
        ),
        how_to_read=(
            "En Lasso y Ridge los puntos quedan prácticamente pegados a la diagonal (acierto casi exacto). "
            "En cambio, si miras XGBoost en valores altos (Santa Cruz), los puntos se quedan planos debajo de la "
            "línea: eso significa que los árboles no pueden proyectar cifras mayores al récord visto hasta 2020."
        ),
        highlight=(
            "Lasso y Ridge extrapolan limpiamente la tendencia creciente (R² = 1.000), mientras "
            "Bosque Aleatorio y XGBoost quedan acotados por el techo observado en 2020."
        ),
    ),
    FigureSpec(
        filename="mod_05_residuos_vs_predichos_mejores.png",
        title="Residuos frente a Predichos de los Mejores Modelos (Prueba 2021–2024)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Grafica el error en unidades de vehículos (residuo) según el tamaño estimado del departamento."
        ),
        how_to_read=(
            "La línea horizontal en 0 significa cero error. Si los puntos se reparten cerca del 0 sin formar "
            "un embudo gigante ni curvarse hacia un solo lado, significa que el modelo es confiable tanto en "
            "departamentos pequeños como en grandes."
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
            "Muestra en qué departamentos acierta más o se equivoca más el mejor modelo predictivo."
        ),
        how_to_read=(
            "Si miras el MAE (en vehículos), Santa Cruz parece tener más error solo porque mueve casi un millón "
            "de autos; por eso debes mirar el MAPE (%): si es menor a 5%, significa que proporcionalmente el "
            "modelo es muy exacto en todos los departamentos."
        ),
        highlight=(
            "Con Lasso (Experimento B), el MAPE es menor a 5.5% en los 9 departamentos: desde 0.42% "
            "en Santa Cruz y 0.47% en Tarija hasta 5.45% en Beni."
        ),
    ),
    FigureSpec(
        filename="mod_07_coeficientes_estandarizados.png",
        title="Interpretabilidad Lineal: Coeficientes Estandarizados (Ridge y Lasso)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Pone todas las variables en la misma escala para ver cuál pesa más en la ecuación lineal."
        ),
        how_to_read=(
            "Si la barra apunta a la derecha (positiva), significa que al subir esa variable aumenta el número "
            "de vehículos; si una variable aparece en 0 en Lasso, significa que el modelo la descartó "
            "automáticamente por aportar información redundante."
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
            "Desglosa cuántos vehículos suma o resta cada factor en las decisiones internas de XGBoost."
        ),
        how_to_read=(
            "Las variables de más arriba son las más importantes. En los puntos de colores: si los puntos rojos "
            "(valores altos de PIB o población) están hacia la derecha, significa que tener mayor PIB o mayor "
            "población empuja fuertemente hacia arriba la cantidad estimada de vehículos."
        ),
        highlight=(
            "En el Experimento A lideran el PIB departamental (|SHAP| medio = 76,063 veh.) y la "
            "población (54,447 veh.), seguidos de la tendencia temporal anual (18,068 veh.)."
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
