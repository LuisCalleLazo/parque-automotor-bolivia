"""Análisis estadístico complementario: matriz de correlación y matriz de confusión.

* **Correlación:** Pearson (lineal) o Spearman (por rangos, robusta a valores extremos)
  sobre tres perspectivas del panel:

  - ``levels``  → niveles en bruto (mezcla diferencias de tamaño entre departamentos);
  - ``within``  → desviaciones respecto a la media de cada departamento (transformación
    *within* de datos de panel: elimina el efecto tamaño y deja la co-variación temporal);
  - ``growth``  → variaciones anuales (%), que eliminan la tendencia común.

* **Matriz de confusión:** los modelos son de regresión, así que se convierte el
  problema en una clasificación interpretable: el crecimiento anual real de cada
  departamento en el periodo de prueba se clasifica en *Bajo / Moderado / Alto* según
  los terciles del propio periodo de prueba, y se compara con la categoría que implica
  la estimación del modelo (``predicho / parque_previo - 1``).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import balanced_accuracy_score, f1_score, precision_score, recall_score

from src.application.dto import (
    CorrelationAnalysis,
    CorrelationPair,
    ExperimentBundle,
    GrowthClassificationReport,
)

CORRELATION_VARIABLES: dict[str, str] = {
    "vehiculos": "Vehículos",
    "poblacion": "Población",
    "pib_millones_usd": "PIB departamental",
    "pib_per_capita_usd": "PIB per cápita",
    "tasa_motorizacion": "Motorización",
    "anio": "Año (tendencia)",
}
GROWTH_VARIABLES: dict[str, str] = {
    "vehiculos": "Crec. vehículos",
    "poblacion": "Crec. población",
    "pib_millones_usd": "Crec. PIB",
    "pib_per_capita_usd": "Crec. PIB per cápita",
    "tasa_motorizacion": "Crec. motorización",
}
PERSPECTIVES = ("levels", "within", "growth")
METHODS = ("pearson", "spearman")
GROWTH_CLASSES = ["Bajo", "Moderado", "Alto"]
MIN_OBS = 4


def _prepare_frame(df: pd.DataFrame, perspective: str) -> pd.DataFrame:
    data = df.sort_values(["departamento", "anio"])
    if perspective == "growth":
        cols = list(GROWTH_VARIABLES)
        out = data.groupby("departamento")[cols].pct_change() * 100.0
        return out.rename(columns=GROWTH_VARIABLES)

    cols = list(CORRELATION_VARIABLES)
    out = data[cols].astype(float)
    if perspective == "within":
        out = out - data.groupby("departamento")[cols].transform("mean")
    return out.rename(columns=CORRELATION_VARIABLES)


def compute_correlation_matrix(
    df: pd.DataFrame, *, method: str = "pearson", perspective: str = "levels"
) -> CorrelationAnalysis:
    """Matriz de correlación con p-valores por pares (observaciones completas por par)."""
    if method not in METHODS:
        raise ValueError(f"Método de correlación no soportado: {method}")
    if perspective not in PERSPECTIVES:
        raise ValueError(f"Perspectiva no soportada: {perspective}")

    frame = _prepare_frame(df, perspective)
    # Variables constantes (p. ej. el año con un solo corte) no tienen correlación definida.
    frame = frame.loc[:, frame.nunique(dropna=True) > 1]
    labels = list(frame.columns)
    k = len(labels)

    coef = np.full((k, k), np.nan)
    pval = np.full((k, k), np.nan)
    nobs = np.zeros((k, k), dtype=int)
    test = stats.pearsonr if method == "pearson" else stats.spearmanr

    for i in range(k):
        for j in range(i, k):
            pair = frame[[labels[i], labels[j]]].dropna() if i != j else frame[[labels[i]]].dropna()
            n = len(pair)
            nobs[i, j] = nobs[j, i] = n
            if i == j:
                coef[i, i], pval[i, i] = (1.0, 0.0) if n >= MIN_OBS else (np.nan, np.nan)
                continue
            a, b = pair.iloc[:, 0].to_numpy(), pair.iloc[:, 1].to_numpy()
            if n < MIN_OBS or np.ptp(a) == 0 or np.ptp(b) == 0:
                continue
            res = test(a, b)
            coef[i, j] = coef[j, i] = float(res.statistic)
            pval[i, j] = pval[j, i] = float(res.pvalue)

    matrix = pd.DataFrame(coef, index=labels, columns=labels)
    p_values = pd.DataFrame(pval, index=labels, columns=labels)
    n_obs = pd.DataFrame(nobs, index=labels, columns=labels)

    pairs = [
        CorrelationPair(labels[i], labels[j], float(coef[i, j]), float(pval[i, j]), int(nobs[i, j]))
        for i in range(k)
        for j in range(i + 1, k)
        if not np.isnan(coef[i, j])
    ]
    pairs.sort(key=lambda p: abs(p.coefficient), reverse=True)
    return CorrelationAnalysis(method, perspective, matrix, p_values, n_obs, pairs)


# Pares relacionados por construcción (una variable se calcula a partir de la otra):
# su correlación alta es aritmética, no un hallazgo empírico.
_DERIVED_PAIRS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"Vehículos", "Motorización"}),
        frozenset({"Población", "Motorización"}),
        frozenset({"PIB departamental", "PIB per cápita"}),
        frozenset({"Población", "PIB per cápita"}),
    }
)


def _base_label(label: str) -> str:
    base = label.removeprefix("Crec. ")
    return {"vehículos": "Vehículos", "población": "Población", "PIB": "PIB departamental",
            "PIB per cápita": "PIB per cápita", "motorización": "Motorización"}.get(base, base)


def is_derived_pair(var_a: str, var_b: str) -> bool:
    """True si una variable se construye aritméticamente a partir de la otra."""
    return frozenset({_base_label(var_a), _base_label(var_b)}) in _DERIVED_PAIRS


def significance_stars(p_value: float) -> str:
    if np.isnan(p_value):
        return ""
    if p_value < 0.01:
        return "***"
    if p_value < 0.05:
        return "**"
    if p_value < 0.10:
        return "*"
    return ""


def correlation_strength(r: float) -> str:
    """Escala verbal convencional (Cohen / Evans) para |r|."""
    a = abs(r)
    if a >= 0.8:
        return "muy fuerte"
    if a >= 0.6:
        return "fuerte"
    if a >= 0.4:
        return "moderada"
    if a >= 0.2:
        return "débil"
    return "prácticamente nula"


# ---------------------------------------------------------------- Matriz de confusión
def _classify(values: pd.Series, thresholds: tuple[float, float]) -> pd.Series:
    bins = [-np.inf, thresholds[0], thresholds[1], np.inf]
    return pd.cut(values, bins=bins, labels=GROWTH_CLASSES, right=False).astype(str)


CLASSIFICATION_CRITERIA = ("relative", "absolute")


def _tercile_thresholds(values: pd.Series) -> tuple[float, float]:
    q1, q2 = (float(v) for v in values.quantile([1 / 3, 2 / 3]))
    if not q1 < q2:  # valores idénticos: separa mínimamente para mantener 3 clases ordenadas
        q2 = q1 + 1e-9
    return q1, q2


def classify_growth_predictions(
    bundle: ExperimentBundle, model_name: str, *, criterion: str = "relative"
) -> GrowthClassificationReport:
    """Matriz de confusión del crecimiento anual (real vs. estimado) en el periodo de prueba.

    ``criterion="absolute"``: ambas series se clasifican con los terciles del crecimiento
    *real* → evalúa si el modelo acierta el ritmo (y revela sesgos de nivel).
    ``criterion="relative"``: cada serie se clasifica con sus propios terciles → evalúa si
    el modelo ordena bien qué departamentos/años crecen más, aunque tenga sesgo.
    """
    if criterion not in CLASSIFICATION_CRITERIA:
        raise ValueError(f"Criterio de clasificación no soportado: {criterion}")
    test = bundle.test.reset_index(drop=True)
    detail = test[["departamento", "anio", "vehiculos", "vehiculos_lag1"]].copy()
    detail["predicho"] = np.asarray(bundle.result.test_predictions[model_name], dtype=float)
    detail = detail.dropna(subset=["vehiculos_lag1"])
    detail = detail.loc[detail["vehiculos_lag1"] > 0].reset_index(drop=True)
    if len(detail) < len(GROWTH_CLASSES):
        raise ValueError("No hay suficientes observaciones de prueba para construir la matriz de confusión.")

    detail["crec_real_pct"] = (detail["vehiculos"] / detail["vehiculos_lag1"] - 1.0) * 100.0
    detail["crec_estimado_pct"] = (detail["predicho"] / detail["vehiculos_lag1"] - 1.0) * 100.0

    thresholds = _tercile_thresholds(detail["crec_real_pct"])
    pred_thresholds = thresholds if criterion == "absolute" else _tercile_thresholds(detail["crec_estimado_pct"])

    detail["clase_real"] = _classify(detail["crec_real_pct"], thresholds)
    detail["clase_estimada"] = _classify(detail["crec_estimado_pct"], pred_thresholds)
    detail["acierto"] = detail["clase_real"] == detail["clase_estimada"]

    matrix = (
        pd.crosstab(detail["clase_real"], detail["clase_estimada"])
        .reindex(index=GROWTH_CLASSES, columns=GROWTH_CLASSES, fill_value=0)
        .astype(int)
    )
    matrix.index.name, matrix.columns.name = "Real", "Estimado"

    y_true, y_pred = detail["clase_real"], detail["clase_estimada"]
    kwargs = {"labels": GROWTH_CLASSES, "average": None, "zero_division": 0}
    recall = recall_score(y_true, y_pred, **kwargs)
    precision = precision_score(y_true, y_pred, **kwargs)
    rank = {c: i for i, c in enumerate(GROWTH_CLASSES)}
    severe = int((y_true.map(rank) - y_pred.map(rank)).abs().ge(2).sum())

    return GrowthClassificationReport(
        criterion=criterion,
        classes=list(GROWTH_CLASSES),
        thresholds_pct=thresholds,
        predicted_thresholds_pct=pred_thresholds,
        matrix=matrix,
        detail=detail,
        accuracy=float(detail["acierto"].mean()),
        balanced_accuracy=float(balanced_accuracy_score(y_true, y_pred)),
        macro_f1=float(f1_score(y_true, y_pred, labels=GROWTH_CLASSES, average="macro", zero_division=0)),
        severe_errors=severe,
        recall_by_class={c: float(v) for c, v in zip(GROWTH_CLASSES, recall)},
        precision_by_class={c: float(v) for c, v in zip(GROWTH_CLASSES, precision)},
        mean_abs_growth_error_pp=float((detail["crec_estimado_pct"] - detail["crec_real_pct"]).abs().mean()),
        mean_growth_bias_pp=float((detail["crec_estimado_pct"] - detail["crec_real_pct"]).mean()),
        growth_rank_correlation=float(
            stats.spearmanr(detail["crec_real_pct"], detail["crec_estimado_pct"]).statistic
        ),
    )
