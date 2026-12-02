"""Reglas de negocio del panel: variables derivadas, validación de integridad y mapeo.

Estas reglas provienen del ETL original (``src/etl.py``) y se aplican de forma
idéntica sin importar si los datos vienen de Excel o de MongoDB.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd

from src.domain.entities.department import EJE_TRONCAL, OFFICIAL_DEPARTMENTS
from src.domain.entities.panel_record import NaturalKey, PanelRecord
from src.domain.exceptions import DataValidationError

KEY_COLUMNS: tuple[str, ...] = ("departamento", "anio")
BASE_COLUMNS: tuple[str, ...] = ("departamento", "anio", "vehiculos", "poblacion", "pib_miles_usd")
PANEL_COLUMNS: tuple[str, ...] = PanelRecord.field_names()

NATIONALIZATION_YEAR = 2011
PANDEMIC_YEAR = 2020


def derive_panel_variables(base_panel: pd.DataFrame) -> pd.DataFrame:
    """Calcula motorización, rezago, PIB per cápita y variables indicadoras."""
    missing = [c for c in BASE_COLUMNS if c not in base_panel.columns]
    if missing:
        raise DataValidationError("El panel base no tiene las columnas requeridas.", issues=missing)

    panel = base_panel.loc[:, list(BASE_COLUMNS)].copy()
    panel = panel.sort_values(list(KEY_COLUMNS)).reset_index(drop=True)
    panel["anio"] = panel["anio"].astype(int)

    # Vehículos y población son conteos enteros exactos.
    for col in ("vehiculos", "poblacion"):
        values = pd.to_numeric(panel[col], errors="coerce")
        if values.notna().all() and np.allclose(values, np.round(values)):
            panel[col] = np.round(values).astype("int64")
        else:
            panel[col] = values
    panel["pib_miles_usd"] = pd.to_numeric(panel["pib_miles_usd"], errors="coerce").astype(float)

    panel["tasa_motorizacion"] = (panel["vehiculos"] / panel["poblacion"]) * 1000.0
    panel["vehiculos_lag1"] = panel.groupby("departamento")["vehiculos"].shift(1).astype(float)
    # pib_miles_usd está en miles de USD corrientes -> ×1000 para USD por habitante.
    panel["pib_per_capita_usd"] = (panel["pib_miles_usd"] * 1000.0) / panel["poblacion"]

    panel["evento_nacionalizacion_2011"] = (panel["anio"] == NATIONALIZATION_YEAR).astype(int)
    panel["evento_pandemia_2020"] = (panel["anio"] == PANDEMIC_YEAR).astype(int)
    panel["es_eje_troncal"] = panel["departamento"].isin(EJE_TRONCAL).astype(int)

    return panel.loc[:, list(PANEL_COLUMNS)].reset_index(drop=True)


def validate_panel(panel: pd.DataFrame, national_totals: pd.DataFrame | None = None) -> dict[str, float]:
    """Valida la integridad del panel. Lanza ``DataValidationError`` con todos los problemas.

    Reglas (generalizadas desde el ETL original para admitir años nuevos):
    1. Exactamente los 9 departamentos oficiales.
    2. Sin duplicados en la clave natural ``(departamento, anio)``.
    3. Sin nulos y valores estrictamente positivos en variables base y derivadas.
    4. Años continuos e idénticos para todos los departamentos.
    5. Conciliación exacta con la fila ``TOTAL`` nacional (si se provee).
    6. ``vehiculos_lag1`` nulo solo en el primer año y positivo en el resto.
    7. Coherencia de variables indicadoras.

    Retorna un pequeño resumen de auditoría.
    """
    issues: list[str] = []

    if panel.empty:
        raise DataValidationError("El panel procesado está vacío.")

    depts = set(panel["departamento"].unique())
    if depts != set(OFFICIAL_DEPARTMENTS):
        issues.append(
            f"Departamentos inesperados. Faltan: {sorted(set(OFFICIAL_DEPARTMENTS) - depts)}; "
            f"sobran: {sorted(depts - set(OFFICIAL_DEPARTMENTS))}"
        )

    dup_mask = panel.duplicated(subset=list(KEY_COLUMNS), keep=False)
    if dup_mask.any():
        dups = panel.loc[dup_mask, list(KEY_COLUMNS)].drop_duplicates().to_records(index=False).tolist()
        issues.append(f"Claves duplicadas (departamento, anio): {dups[:10]}")

    for col in ("vehiculos", "poblacion", "pib_miles_usd", "tasa_motorizacion", "pib_per_capita_usd"):
        nulls = int(panel[col].isna().sum())
        if nulls:
            issues.append(f"{col} contiene {nulls} valores nulos")
        elif not (panel[col] > 0).all():
            issues.append(f"{col} contiene valores <= 0")

    min_year, max_year = int(panel["anio"].min()), int(panel["anio"].max())
    expected_years = list(range(min_year, max_year + 1))
    if max_year - min_year < 1:
        issues.append("Se requieren al menos dos años consecutivos")
    for dept, grp in panel.groupby("departamento"):
        years = sorted(int(y) for y in grp["anio"].tolist())
        if years != expected_years:
            issues.append(f"Años no continuos en {dept}: {years[0]}–{years[-1]} ({len(years)} años)")

    max_diff = 0.0
    years_checked = 0
    if national_totals is not None and not national_totals.empty:
        reconciliation = (
            panel.groupby("anio", as_index=False)["vehiculos"].sum()
            .rename(columns={"vehiculos": "suma_deptos"})
            .merge(national_totals, on="anio", how="inner")
        )
        years_checked = len(reconciliation)
        if years_checked:
            max_diff = float((reconciliation["suma_deptos"] - reconciliation["total_nacional_excel"]).abs().max())
            if max_diff != 0.0:
                issues.append(f"La suma departamental difiere del TOTAL nacional (máx. {max_diff:,.0f} veh.)")

    lag = panel["vehiculos_lag1"]
    lag_null_years = sorted(panel.loc[lag.isna(), "anio"].unique().tolist())
    if lag_null_years != [min_year]:
        issues.append(f"vehiculos_lag1 tiene nulos inesperados en los años {lag_null_years}")
    if not (lag.dropna() > 0).all():
        issues.append("vehiculos_lag1 contiene valores <= 0")

    n_depts = panel["departamento"].nunique()
    for col, year in (("evento_nacionalizacion_2011", NATIONALIZATION_YEAR), ("evento_pandemia_2020", PANDEMIC_YEAR)):
        expected = n_depts if min_year <= year <= max_year else 0
        if int(panel[col].sum()) != expected:
            issues.append(f"{col} inconsistente (esperado {expected}, obtenido {int(panel[col].sum())})")
    expected_eje = int(panel["departamento"].isin(EJE_TRONCAL).sum())
    if int(panel["es_eje_troncal"].sum()) != expected_eje:
        issues.append("es_eje_troncal inconsistente con el catálogo del Eje Troncal")

    if issues:
        raise DataValidationError("El panel no superó la validación de integridad.", issues=issues)

    return {
        "rows": float(len(panel)),
        "year_min": float(min_year),
        "year_max": float(max_year),
        "reconciliation_years": float(years_checked),
        "reconciliation_max_diff": max_diff,
    }


def dataset_version(content_hashes: Mapping[NaturalKey, str]) -> str:
    """Versión global del dataset: huella de todas las claves y sus huellas de contenido."""
    digest = hashlib.sha256()
    for (dept, year), content_hash in sorted(content_hashes.items()):
        digest.update(f"{dept}|{year}|{content_hash}\n".encode())
    return digest.hexdigest()


def panel_to_records(panel: pd.DataFrame) -> list[PanelRecord]:
    """Convierte el DataFrame del panel en entidades de dominio."""
    return [PanelRecord.from_mapping(row) for row in panel.to_dict(orient="records")]


def records_to_frame(records: Iterable[PanelRecord]) -> pd.DataFrame:
    """Convierte entidades en un DataFrame canónico (orden y tipos estables)."""
    frame = pd.DataFrame([r.to_dict() for r in records], columns=list(PANEL_COLUMNS))
    if frame.empty:
        return frame
    frame = frame.astype(
        {
            "anio": "int64",
            "vehiculos": "int64",
            "poblacion": "int64",
            "pib_miles_usd": "float64",
            "tasa_motorizacion": "float64",
            "vehiculos_lag1": "float64",
            "pib_per_capita_usd": "float64",
            "evento_nacionalizacion_2011": "int64",
            "evento_pandemia_2020": "int64",
            "es_eje_troncal": "int64",
        }
    )
    return frame.sort_values(list(KEY_COLUMNS)).reset_index(drop=True)
