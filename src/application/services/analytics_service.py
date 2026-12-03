"""Indicadores estadísticos y agregaciones del panel (sin dependencias de UI)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd

from src.application.dto import KpiSummary
from src.domain.entities.department import REGION_EJE_TRONCAL, REGION_RESTO


def enrich_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Agrega columnas auxiliares de análisis (región, PIB en millones, crecimientos)."""
    df = panel.sort_values(["departamento", "anio"]).reset_index(drop=True).copy()
    df["region"] = np.where(df["es_eje_troncal"] == 1, REGION_EJE_TRONCAL, REGION_RESTO)
    df["pib_millones_usd"] = df["pib_miles_usd"] / 1000.0
    df["crecimiento_veh_pct"] = df.groupby("departamento")["vehiculos"].pct_change() * 100.0
    df["crecimiento_pib_pct"] = df.groupby("departamento")["pib_miles_usd"].pct_change() * 100.0
    return df


def filter_panel(df: pd.DataFrame, departments: Sequence[str], start_year: int, end_year: int) -> pd.DataFrame:
    """Subconjunto por departamentos y rango de años (inclusive)."""
    return df.loc[df["departamento"].isin(list(departments)) & df["anio"].between(start_year, end_year)].copy()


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


def compute_regional_series(df_full: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    """Vehículos por año y región (Eje Troncal vs. Resto) sobre el panel completo."""
    df_range = df_full.loc[df_full["anio"].between(start_year, end_year)]
    return (
        df_range.groupby(["anio", "region"], as_index=False)["vehiculos"]
        .sum()
        .sort_values(["anio", "region"])
        .reset_index(drop=True)
    )


def _eje_share(df_full: pd.DataFrame, year: int) -> float:
    snap = df_full.loc[df_full["anio"] == year]
    total = float(snap["vehiculos"].sum())
    if total <= 0:
        return float("nan")
    return float(snap.loc[snap["es_eje_troncal"] == 1, "vehiculos"].sum()) / total * 100.0


def compute_kpis(df_full: pd.DataFrame, df_filtered: pd.DataFrame, start_year: int, end_year: int) -> KpiSummary:
    """Calcula los KPI del periodo/territorio activos (concentración sobre el total nacional)."""
    agg = compute_national_series(df_filtered)
    row_start = agg.loc[agg["anio"] == start_year].iloc[0]
    row_end = agg.loc[agg["anio"] == end_year].iloc[0]

    n_years = end_year - start_year
    v0, v1 = float(row_start["vehiculos"]), float(row_end["vehiculos"])
    pib_pc0, pib_pc1 = float(row_start["pib_per_capita_usd"]), float(row_end["pib_per_capita_usd"])

    return KpiSummary(
        start_year=start_year,
        end_year=end_year,
        vehicles_start=v0,
        vehicles_end=v1,
        multiplier=v1 / v0 if v0 > 0 else float("nan"),
        cagr_pct=((v1 / v0) ** (1.0 / n_years) - 1.0) * 100.0 if n_years > 0 and v0 > 0 else float("nan"),
        motorization_start=float(row_start["tasa_motorizacion"]),
        motorization_end=float(row_end["tasa_motorizacion"]),
        gdp_pc_start=pib_pc0,
        gdp_pc_end=pib_pc1,
        gdp_pc_change_pct=((pib_pc1 / pib_pc0) - 1.0) * 100.0 if pib_pc0 > 0 else 0.0,
        eje_share_start_pct=_eje_share(df_full, start_year),
        eje_share_end_pct=_eje_share(df_full, end_year),
    )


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


def top_departments(df: pd.DataFrame, year: int, n: int = 3, column: str = "vehiculos") -> tuple[list[tuple[str, float]], float]:
    """Los ``n`` departamentos con mayor ``column`` en ``year`` y el total de ese año."""
    snap = df.loc[df["anio"] == year, ["departamento", column]].sort_values(column, ascending=False)
    top = [(str(d), float(v)) for d, v in snap.head(n).itertuples(index=False)]
    return top, float(snap[column].sum())
