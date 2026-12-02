"""Etiquetas en español claro para modelos y variables (solo presentación)."""

from __future__ import annotations

MODEL_LABELS_ES: dict[str, str] = {
    "OLS": "Regresión Lineal (OLS)",
    "OLS (Log-Target)": "Regresión Lineal (Objetivo Logarítmico)",
    "Ridge": "Regresión Ridge",
    "Ridge (Log-Target)": "Regresión Ridge (Objetivo Logarítmico)",
    "Lasso": "Regresión Lasso",
    "RandomForest": "Bosque Aleatorio (Random Forest)",
    "XGBoost": "XGBoost",
}

FEATURE_LABELS_ES: dict[str, str] = {
    "vehiculos_lag1": "Parque del año previo",
    "pib_miles_usd": "PIB departamental",
    "poblacion": "Población",
    "anio": "Tendencia anual (Año)",
    "evento_nacionalizacion_2011": "Nacionalización 2011 (Ley 133)",
    "evento_pandemia_2020": "Pandemia COVID-19 (2020)",
}


def format_model_name(raw_name: str) -> str:
    """Nombre técnico legible en español de un modelo del benchmark."""
    return MODEL_LABELS_ES.get(raw_name, raw_name)


def format_feature_name(raw_var: str) -> str:
    """Traduce nombres internos de variables y dummies a español claro."""
    if raw_var in FEATURE_LABELS_ES:
        return FEATURE_LABELS_ES[raw_var]
    if raw_var.startswith("departamento_"):
        return f"Efecto fijo: {raw_var.replace('departamento_', '', 1)}"
    return raw_var
