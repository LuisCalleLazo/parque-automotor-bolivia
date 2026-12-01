"""Pipeline ETL reproducible para el panel del Parque Automotor en Bolivia.

Integra las tres fuentes crudas verificadas en la Fase 0:
1. ``data/raw/ine_parque_automotor.xlsx`` (hoja ``PA_dep_serv``, 2003–2025).
2. ``data/raw/ine_poblacion_depto.xlsx`` (hoja ``Hoja1``, 2000–2025).
3. ``data/raw/cepalstat_pib_depto.xlsx`` (hoja ``datos``, 2000–2024, miles de USD corrientes).

Genera ``data/processed/panel_parque_automotor.csv`` para la intersección exacta
2003–2024 (198 observaciones = 9 departamentos × 22 años) y ejecuta pruebas de
validación automáticas (``assert``), incluyendo la conciliación exacta de la suma
de los 9 departamentos contra la fila ``TOTAL`` nacional del archivo original.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR: Path = PROJECT_ROOT / "data" / "processed"
OUTPUT_PATH: Path = PROCESSED_DIR / "panel_parque_automotor.csv"

PARQUE_FILE: Path = RAW_DIR / "ine_parque_automotor.xlsx"
POBLACION_FILE: Path = RAW_DIR / "ine_poblacion_depto.xlsx"
PIB_FILE: Path = RAW_DIR / "cepalstat_pib_depto.xlsx"

OFFICIAL_DEPARTMENTS: tuple[str, ...] = (
    "Chuquisaca",
    "La Paz",
    "Cochabamba",
    "Oruro",
    "Potosí",
    "Tarija",
    "Santa Cruz",
    "Beni",
    "Pando",
)
EJE_TRONCAL: frozenset[str] = frozenset({"La Paz", "Cochabamba", "Santa Cruz"})

DEPT_LOOKUP: dict[str, str] = {
    "chuquisaca": "Chuquisaca",
    "la paz": "La Paz",
    "cochabamba": "Cochabamba",
    "oruro": "Oruro",
    "potosi": "Potosí",
    "tarija": "Tarija",
    "santa cruz": "Santa Cruz",
    "beni": "Beni",
    "pando": "Pando",
}

YEAR_STRICT_REGEX: re.Pattern[str] = re.compile(
    r"^(199\d|20[0-3]\d)(?:\.0+)?(?:\s*[\(\[]?[a-zA-Z\*]+[\)\]]?)?$"
)


def normalize_department(raw_value: object) -> str | None:
    """Normaliza etiquetas crudas a los 9 departamentos oficiales con tilde.

    Limpia espacios, mayúsculas y notas/superíndices Unicode (como ``Pando ⁽²⁾``).
    Retorna ``None`` para totales nacionales, tipos de servicio o notas al pie.
    """
    if pd.isna(raw_value):
        return None
    text = str(raw_value).strip()
    # Remover superíndices Unicode y anotaciones entre paréntesis al final
    text = re.sub(r"[⁽⁾⁰¹²³⁴⁵⁶⁷⁸⁹\*]+", "", text)
    text = re.sub(r"\(\s*\d+\s*\)", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    normalized = unicodedata.normalize("NFKD", text)
    ascii_lower = "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()
    return DEPT_LOOKUP.get(ascii_lower)


def extract_year(raw_value: object) -> int | None:
    """Extrae el año calendario de 4 dígitos desde etiquetas de año (ej. ``2024.0``, ``2024(p)``).

    Rechaza notas al pie o textos largos que solo mencionen un año (ej. ``Revisión 2014``).
    """
    if pd.isna(raw_value):
        return None
    text = str(raw_value).strip()
    match = YEAR_STRICT_REGEX.fullmatch(text)
    if not match:
        return None
    return int(match.group(1))


def parse_numeric(series: pd.Series) -> pd.Series:
    """Convierte valores numéricos limpiando separadores regionales de miles si existieran."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")

    cleaned = series.astype(str).str.strip()
    # Si hay múltiples puntos (ej. '10.030.501'), son separadores de miles
    multi_dot_mask = cleaned.str.count(r"\.") > 1
    cleaned = cleaned.where(~multi_dot_mask, cleaned.str.replace(".", "", regex=False))
    cleaned = cleaned.str.replace(" ", "", regex=False)
    # Si hay coma y no punto, tratar coma como decimal
    comma_decimal_mask = cleaned.str.contains(",", regex=False) & ~cleaned.str.contains(r"\.", regex=True)
    cleaned = cleaned.where(~comma_decimal_mask, cleaned.str.replace(",", ".", regex=False))
    # Si hay ambos (punto y coma), asumir punto de miles y coma decimal
    both_mask = cleaned.str.contains(",", regex=False) & cleaned.str.contains(r"\.", regex=True)
    cleaned = cleaned.where(
        ~both_mask,
        cleaned.str.replace(".", "", regex=False).str.replace(",", ".", regex=False),
    )
    return pd.to_numeric(cleaned, errors="coerce")


def load_parque_automotor(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga ``ine_parque_automotor.xlsx`` (hoja ``PA_dep_serv``) en formato tidy.

    Extrae exclusivamente las filas de total por departamento (excluyendo los
    desgloses ``Particular``, ``Público`` y ``Oficial``) y devuelve además la
    serie nacional de la fila ``TOTAL`` para auditoría cruzada.
    """
    raw = pd.read_excel(path, sheet_name="PA_dep_serv", skiprows=5, engine="openpyxl")
    # Descartar columna 0 vacía (Unnamed: 0)
    raw = raw.dropna(axis=1, how="all").copy()

    label_col = raw.columns[0]
    year_col_map: dict[object, int] = {}
    for col in raw.columns[1:]:
        year = extract_year(col)
        if year is not None:
            year_col_map[col] = year

    if not year_col_map:
        raise ValueError("No se detectaron columnas de años en ine_parque_automotor.xlsx")

    # 1. Extraer fila TOTAL nacional para verificación cruzada
    total_mask = raw[label_col].astype(str).str.strip().str.upper() == "TOTAL"
    total_rows = raw.loc[total_mask, list(year_col_map.keys())].rename(columns=year_col_map)
    if len(total_rows) != 1:
        raise ValueError(f"Se esperaba exactamente 1 fila 'TOTAL', encontradas: {len(total_rows)}")

    df_total_nacional = (
        total_rows.melt(var_name="anio", value_name="total_nacional_excel")
        .assign(
            anio=lambda d: d["anio"].astype(int),
            total_nacional_excel=lambda d: parse_numeric(d["total_nacional_excel"]),
        )
        .sort_values("anio")
        .reset_index(drop=True)
    )

    # 2. Extraer exclusivamente las filas de total por departamento
    raw["departamento"] = raw[label_col].apply(normalize_department)
    dept_rows = raw.loc[raw["departamento"].notna(), ["departamento", *year_col_map.keys()]].copy()
    dept_rows = dept_rows.rename(columns=year_col_map)

    # Verificar que no existan departamentos duplicados antes del melt
    if dept_rows["departamento"].duplicated().any():
        dups = dept_rows.loc[dept_rows["departamento"].duplicated(), "departamento"].tolist()
        raise ValueError(f"Departamentos duplicados en ine_parque_automotor.xlsx: {dups}")

    df_parque = (
        dept_rows.melt(id_vars="departamento", var_name="anio", value_name="vehiculos")
        .assign(
            anio=lambda d: d["anio"].astype(int),
            vehiculos=lambda d: parse_numeric(d["vehiculos"]),
        )
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )

    return df_parque, df_total_nacional


def load_poblacion(path: Path) -> pd.DataFrame:
    """Carga ``ine_poblacion_depto.xlsx`` (hoja ``Hoja1``) en formato tidy."""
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
        dept = normalize_department(col)
        if dept is not None:
            dept_col_map[col] = dept

    if len(dept_col_map) != 9:
        raise ValueError(f"Se esperaban 9 columnas departamentales en población, encontradas: {dept_col_map}")

    subset = raw[["anio", *dept_col_map.keys()]].rename(columns=dept_col_map)
    df_pob = (
        subset.melt(id_vars="anio", var_name="departamento", value_name="poblacion")
        .assign(poblacion=lambda d: parse_numeric(d["poblacion"]))
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )
    return df_pob


def load_pib_cepalstat(path: Path) -> pd.DataFrame:
    """Carga ``cepalstat_pib_depto.xlsx`` (hoja ``datos``) en miles de USD corrientes."""
    raw = pd.read_excel(path, sheet_name="datos", engine="openpyxl")

    # Validar unidad y actividad económica única
    units = raw["unit"].dropna().unique().tolist()
    if units != ["Miles de dólares"]:
        raise ValueError(f"Unidad inesperada en CEPALSTAT PIB: {units}")

    activities = raw["Actividad Económica"].dropna().unique().tolist()
    if len(activities) != 1 or "PIB" not in activities[0]:
        raise ValueError(f"Actividad económica inesperada en CEPALSTAT PIB: {activities}")

    df_pib = pd.DataFrame(
        {
            "departamento": raw["División administrativa subnacional__ESTANDAR"].apply(normalize_department),
            "anio": raw["Años__ESTANDAR"].apply(extract_year),
            "pib_miles_usd": parse_numeric(raw["value"]),
        }
    )
    df_pib = (
        df_pib.loc[df_pib["departamento"].notna() & df_pib["anio"].notna()]
        .assign(anio=lambda d: d["anio"].astype(int))
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )
    return df_pib


def build_panel() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ejecuta el cruce (inner join) y genera todas las variables derivadas del panel."""
    df_parque, df_total_nacional = load_parque_automotor(PARQUE_FILE)
    df_pob = load_poblacion(POBLACION_FILE)
    df_pib = load_pib_cepalstat(PIB_FILE)

    # Cruce exacto por (departamento, anio)
    panel = (
        df_parque.merge(df_pob, on=["departamento", "anio"], how="inner", validate="one_to_one")
        .merge(df_pib, on=["departamento", "anio"], how="inner", validate="one_to_one")
        .sort_values(["departamento", "anio"])
        .reset_index(drop=True)
    )

    # Tipos numéricos limpios (vehículos y población son enteros exactos)
    if np.allclose(panel["vehiculos"], np.round(panel["vehiculos"])):
        panel["vehiculos"] = np.round(panel["vehiculos"]).astype(int)
    if np.allclose(panel["poblacion"], np.round(panel["poblacion"])):
        panel["poblacion"] = np.round(panel["poblacion"]).astype(int)

    # Variables derivadas (respetando unidades exactas verificadas en Fase 0)
    panel["tasa_motorizacion"] = (panel["vehiculos"] / panel["poblacion"]) * 1000.0
    panel["vehiculos_lag1"] = panel.groupby("departamento")["vehiculos"].shift(1)
    # pib_miles_usd está en miles de USD corrientes -> multiplicar por 1000 para USD exactos/hab.
    panel["pib_per_capita_usd"] = (panel["pib_miles_usd"] * 1000.0) / panel["poblacion"]

    # Variables indicadoras (dummies) de eventos históricos y eje troncal
    panel["evento_nacionalizacion_2011"] = (panel["anio"] == 2011).astype(int)
    panel["evento_pandemia_2020"] = (panel["anio"] == 2020).astype(int)
    panel["es_eje_troncal"] = panel["departamento"].isin(EJE_TRONCAL).astype(int)

    ordered_cols = [
        "departamento",
        "anio",
        "vehiculos",
        "poblacion",
        "pib_miles_usd",
        "tasa_motorizacion",
        "vehiculos_lag1",
        "pib_per_capita_usd",
        "evento_nacionalizacion_2011",
        "evento_pandemia_2020",
        "es_eje_troncal",
    ]
    panel = panel[ordered_cols].sort_values(["departamento", "anio"]).reset_index(drop=True)
    return panel, df_total_nacional


def validate_panel(panel: pd.DataFrame, df_total_nacional: pd.DataFrame) -> None:
    """Ejecuta pruebas de validación automáticas obligatorias sobre el panel procesado."""
    # 1. Exactamente 9 departamentos oficiales
    unique_depts = set(panel["departamento"].unique())
    assert unique_depts == set(OFFICIAL_DEPARTMENTS), (
        f"Departamentos no coinciden. Esperados: {set(OFFICIAL_DEPARTMENTS)}, obtenidos: {unique_depts}"
    )

    # 2. Sin duplicados en la clave primaria (departamento, anio)
    assert not panel.duplicated(subset=["departamento", "anio"]).any(), (
        "Se detectaron filas duplicadas en la clave (departamento, anio)."
    )

    # 3. Cero valores nulos en variables base y valores estrictamente positivos
    base_cols = ["vehiculos", "poblacion", "pib_miles_usd", "tasa_motorizacion", "pib_per_capita_usd"]
    for col in base_cols:
        null_count = int(panel[col].isna().sum())
        assert null_count == 0, f"La columna {col} contiene {null_count} valores nulos."
        assert (panel[col] > 0).all(), f"La columna {col} contiene valores <= 0."

    # 4. Rango de años continuo y consistente por departamento (2003–2024)
    min_year, max_year = int(panel["anio"].min()), int(panel["anio"].max())
    expected_years = list(range(min_year, max_year + 1))
    assert (min_year, max_year) == (2003, 2024), f"Rango inesperado: {min_year}–{max_year}"

    for dept, grp in panel.groupby("departamento"):
        dept_years = sorted(grp["anio"].tolist())
        assert dept_years == expected_years, (
            f"Años inconsistentes en {dept}: {dept_years} != {expected_years}"
        )

    assert len(panel) == 9 * len(expected_years) == 198, f"Número de filas inesperado: {len(panel)}"

    # 5. Conciliación exacta: suma de los 9 departamentos == fila TOTAL del Excel original
    sum_by_year = (
        panel.groupby("anio", as_index=False)["vehiculos"]
        .sum()
        .rename(columns={"vehiculos": "suma_9_deptos"})
    )
    reconciliation = sum_by_year.merge(df_total_nacional, on="anio", how="inner")
    reconciliation["diferencia"] = reconciliation["suma_9_deptos"] - reconciliation["total_nacional_excel"]
    max_diff = float(reconciliation["diferencia"].abs().max())
    assert max_diff == 0.0, (
        f"La suma de los 9 departamentos difiere de la fila TOTAL nacional (diff máx = {max_diff})."
    )

    # 6. Integridad de vehiculos_lag1 (exactamente 9 nulos en 2003 y >0 en 2004–2024)
    lag_null_years = panel.loc[panel["vehiculos_lag1"].isna(), "anio"].unique().tolist()
    assert lag_null_years == [min_year], f"Nulos inesperados en vehiculos_lag1: años {lag_null_years}"
    assert int(panel["vehiculos_lag1"].isna().sum()) == 9, "Debe haber exactamente 9 nulos en vehiculos_lag1."
    assert (panel["vehiculos_lag1"].dropna() > 0).all(), "vehiculos_lag1 tiene valores <= 0."

    # 7. Integridad de variables dummy
    assert int(panel["evento_nacionalizacion_2011"].sum()) == 9
    assert int(panel["evento_pandemia_2020"].sum()) == 9
    assert int(panel["es_eje_troncal"].sum()) == 3 * len(expected_years)

    print("VALIDACIÓN CRUZADA CON TOTAL NACIONAL DEL EXCEL (2003–2024):")
    print(f"  - Años verificados: {len(reconciliation)} ({min_year}–{max_year})")
    print(f"  - Diferencia máxima absoluta (suma 9 deptos vs. fila TOTAL): {max_diff:.1f} vehículos")
    print(
        f"  - Control 2003: suma={int(reconciliation.iloc[0]['suma_9_deptos']):,} | "
        f"TOTAL Excel={int(reconciliation.iloc[0]['total_nacional_excel']):,}"
    )
    print(
        f"  - Control 2024: suma={int(reconciliation.iloc[-1]['suma_9_deptos']):,} | "
        f"TOTAL Excel={int(reconciliation.iloc[-1]['total_nacional_excel']):,}"
    )


def main() -> None:
    """Ejecuta el pipeline ETL completo, valida y exporta el CSV procesado."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    panel, df_total_nacional = build_panel()
    validate_panel(panel, df_total_nacional)

    panel.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    print("\nETL COMPLETADO Y VALIDADO CON ÉXITO")
    print(f"  - Archivo generado: {OUTPUT_PATH}")
    print(f"  - Dimensiones: {panel.shape[0]} filas × {panel.shape[1]} columnas")
    print(f"  - Rango de años: {panel['anio'].min()}–{panel['anio'].max()}")
    print(f"  - Columnas: {panel.columns.tolist()}")
    print("\nMuestra (primeras 5 filas):")
    print(panel.head(5).to_string(index=False))
    print("\nResumen 2024 por departamento:")
    print(
        panel.loc[panel["anio"] == 2024, [
            "departamento",
            "vehiculos",
            "poblacion",
            "pib_miles_usd",
            "tasa_motorizacion",
            "pib_per_capita_usd",
        ]]
        .sort_values("vehiculos", ascending=False)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
