"""Utilidades de limpieza de celdas provenientes de los Excel oficiales (INE / CEPALSTAT)."""

from __future__ import annotations

import re

import pandas as pd

YEAR_STRICT_REGEX: re.Pattern[str] = re.compile(
    r"^(199\d|20[0-3]\d)(?:\.0+)?(?:\s*[\(\[]?[a-zA-Z\*]+[\)\]]?)?$"
)


def extract_year(raw_value: object) -> int | None:
    """Extrae el año de 4 dígitos desde etiquetas como ``2024.0`` o ``2024(p)``.

    Rechaza notas al pie o textos largos que solo mencionen un año (ej. ``Revisión 2014``).
    """
    if raw_value is None or (not isinstance(raw_value, str) and pd.isna(raw_value)):
        return None
    match = YEAR_STRICT_REGEX.fullmatch(str(raw_value).strip())
    return int(match.group(1)) if match else None


def parse_numeric(series: pd.Series) -> pd.Series:
    """Convierte a numérico limpiando separadores regionales de miles/decimales."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")

    cleaned = series.astype(str).str.strip()
    # Varios puntos (ej. '10.030.501') -> separadores de miles.
    multi_dot_mask = cleaned.str.count(r"\.") > 1
    cleaned = cleaned.where(~multi_dot_mask, cleaned.str.replace(".", "", regex=False))
    cleaned = cleaned.str.replace(" ", "", regex=False)
    # Coma sin punto -> coma decimal.
    comma_decimal_mask = cleaned.str.contains(",", regex=False) & ~cleaned.str.contains(r"\.", regex=True)
    cleaned = cleaned.where(~comma_decimal_mask, cleaned.str.replace(",", ".", regex=False))
    # Punto y coma -> punto de miles y coma decimal.
    both_mask = cleaned.str.contains(",", regex=False) & cleaned.str.contains(r"\.", regex=True)
    cleaned = cleaned.where(
        ~both_mask,
        cleaned.str.replace(".", "", regex=False).str.replace(",", ".", regex=False),
    )
    return pd.to_numeric(cleaned, errors="coerce")
