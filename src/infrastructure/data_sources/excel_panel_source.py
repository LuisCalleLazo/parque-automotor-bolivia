"""Adaptador de las tres fuentes Excel oficiales hacia el panel base del dominio.

Fuentes (verificadas en la Fase 0 del proyecto):
1. ``ine_parque_automotor.xlsx`` — hoja ``PA_dep_serv`` (INE / RUAT).
2. ``ine_poblacion_depto.xlsx`` — hoja ``Hoja1`` (INE Rev. 2014).
3. ``cepalstat_pib_depto.xlsx`` — hoja ``datos`` (miles de USD corrientes).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from src.core.exceptions import DataSourceError
from src.core.logging import get_logger
from src.domain.entities.department import OFFICIAL_DEPARTMENTS, canonical_department
from src.domain.repositories.data_source import PanelDataSource, RawPanelExtraction
from src.infrastructure.data_sources.excel_parsers import extract_year, parse_numeric

logger = get_logger(__name__)


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_parque_automotor(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga el parque automotor por departamento (formato tidy) y la fila ``TOTAL`` nacional."""
    raw = pd.read_excel(path, sheet_name="PA_dep_serv", skiprows=5, engine="openpyxl")
    raw = raw.dropna(axis=1, how="all").copy()

    label_col = raw.columns[0]
    year_col_map: dict[object, int] = {}
    for col in raw.columns[1:]:
        year = extract_year(col)
        if year is not None:
            year_col_map[col] = year
    if not year_col_map:
        raise DataSourceError(f"No se detectaron columnas de años en {path.name}")

    total_mask = raw[label_col].astype(str).str.strip().str.upper() == "TOTAL"
    total_rows = raw.loc[total_mask, list(year_col_map.keys())].rename(columns=year_col_map)
    if len(total_rows) != 1:
        raise DataSourceError(f"Se esperaba exactamente 1 fila 'TOTAL' en {path.name}, encontradas: {len(total_rows)}")

    national_totals = (
        total_rows.melt(var_name="anio", value_name="total_nacional_excel")
        .assign(
            anio=lambda d: d["anio"].astype(int),
            total_nacional_excel=lambda d: parse_numeric(d["total_nacional_excel"]),
        )
        .sort_values("anio")
        .reset_index(drop=True)
    )

    raw["departamento"] = raw[label_col].apply(canonical_department)
    dept_rows = raw.loc[raw["departamento"].notna(), ["departamento", *year_col_map.keys()]].copy()
    dept_rows = dept_rows.rename(columns=year_col_map)
    if dept_rows["departamento"].duplicated().any():
        dups = dept_rows.loc[dept_rows["departamento"].duplicated(), "departamento"].tolist()
        raise DataSourceError(f"Departamentos duplicados en {path.name}: {dups}")

    parque = (
        dept_rows.melt(id_vars="departamento", var_name="anio", value_name="vehiculos")
        .assign(anio=lambda d: d["anio"].astype(int), vehiculos=lambda d: parse_numeric(d["vehiculos"]))
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )
    return parque, national_totals


def load_poblacion(path: Path) -> pd.DataFrame:
    """Carga la población departamental (formato tidy)."""
    raw = pd.read_excel(path, sheet_name="Hoja1", skiprows=2, engine="openpyxl")
    raw = raw.dropna(axis=1, how="all").copy()

    year_col = raw.columns[0]
    raw["anio"] = raw[year_col].apply(extract_year)
    raw = raw.loc[raw["anio"].notna()].copy()
    raw["anio"] = raw["anio"].astype(int)

    dept_col_map: dict[object, str] = {}
    for col in raw.columns[1:]:
        if col == "anio":
            continue
        dept = canonical_department(col)
        if dept is not None:
            dept_col_map[col] = dept
    if len(dept_col_map) != len(OFFICIAL_DEPARTMENTS):
        raise DataSourceError(
            f"Se esperaban {len(OFFICIAL_DEPARTMENTS)} columnas departamentales en {path.name}, "
            f"encontradas: {sorted(dept_col_map.values())}"
        )

    subset = raw[["anio", *dept_col_map.keys()]].rename(columns=dept_col_map)
    return (
        subset.melt(id_vars="anio", var_name="departamento", value_name="poblacion")
        .assign(poblacion=lambda d: parse_numeric(d["poblacion"]))
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )


def load_pib_cepalstat(path: Path) -> pd.DataFrame:
    """Carga el PIB departamental de CEPALSTAT en miles de USD corrientes."""
    raw = pd.read_excel(path, sheet_name="datos", engine="openpyxl")

    units = raw["unit"].dropna().unique().tolist()
    if units != ["Miles de dólares"]:
        raise DataSourceError(f"Unidad inesperada en {path.name}: {units}")
    activities = raw["Actividad Económica"].dropna().unique().tolist()
    if len(activities) != 1 or "PIB" not in activities[0]:
        raise DataSourceError(f"Actividad económica inesperada en {path.name}: {activities}")

    pib = pd.DataFrame(
        {
            "departamento": raw["División administrativa subnacional__ESTANDAR"].apply(canonical_department),
            "anio": raw["Años__ESTANDAR"].apply(extract_year),
            "pib_miles_usd": parse_numeric(raw["value"]),
        }
    )
    return (
        pib.loc[pib["departamento"].notna() & pib["anio"].notna()]
        .assign(anio=lambda d: d["anio"].astype(int))
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )


class ExcelPanelDataSource(PanelDataSource):
    """Lee y cruza (inner join por ``departamento, anio``) las tres fuentes Excel."""

    def __init__(self, parque_path: Path, poblacion_path: Path, pib_path: Path) -> None:
        self._paths = {"parque": parque_path, "poblacion": poblacion_path, "pib": pib_path}

    def describe(self) -> str:
        return "excel:" + ",".join(p.name for p in self._paths.values())

    def _check_files(self) -> None:
        missing = [str(p) for p in self._paths.values() if not p.is_file()]
        if missing:
            raise DataSourceError("No se encontraron las fuentes originales.", details=", ".join(missing))

    def fingerprints(self) -> dict[str, str]:
        self._check_files()
        return {p.name: _file_sha256(p) for p in self._paths.values()}

    def extract(self) -> RawPanelExtraction:
        self._check_files()
        try:
            parque, totals = load_parque_automotor(self._paths["parque"])
            poblacion = load_poblacion(self._paths["poblacion"])
            pib = load_pib_cepalstat(self._paths["pib"])
            base = (
                parque.merge(poblacion, on=["departamento", "anio"], how="inner", validate="one_to_one")
                .merge(pib, on=["departamento", "anio"], how="inner", validate="one_to_one")
                .sort_values(["departamento", "anio"])
                .reset_index(drop=True)
            )
        except DataSourceError:
            raise
        except (KeyError, ValueError, OSError) as exc:
            raise DataSourceError("Las fuentes Excel tienen un formato inesperado.", details=str(exc)) from exc

        logger.info(
            "Fuentes Excel procesadas: %d filas (%d–%d)", len(base), int(base["anio"].min()), int(base["anio"].max())
        )
        return RawPanelExtraction(base_panel=base, national_totals=totals, source_fingerprints=self.fingerprints())
