"""Auditoría previa de archivos crudos en data/raw/.

Este módulo inspecciona todos los archivos Excel (o CSV) disponibles en
``data/raw/`` antes de construir el pipeline ETL definitivo, reportando:
- Nombres exactos de las hojas de cada archivo Excel.
- Dimensiones, primeras 15 filas y últimas 10 filas de cada hoja.
- Rango de años detectado (incluyendo etiquetas preliminares como ``2024(p)``).
- Indicadores de unidades y tipo de precios (especialmente para el PIB).
- Formatos numéricos y posibles separadores regionales.
- Ortografía exacta de los departamentos bolivianos y filas de totales.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"

YEAR_PATTERN: re.Pattern[str] = re.compile(r"(?<!\d)(199\d|20[0-3]\d)(?!\d)")
UNIT_KEYWORDS: tuple[str, ...] = (
    "dolar",
    "usd",
    "boliviano",
    "bs",
    "corriente",
    "constante",
    "millon",
    "mil",
    "unidad",
    "precio",
    "base",
    "habitante",
    "vehiculo",
    "porcentaje",
    "%",
)
DEPT_TOKENS: tuple[str, ...] = (
    "chuquisaca",
    "la paz",
    "cochabamba",
    "oruro",
    "potosi",
    "tarija",
    "santa cruz",
    "beni",
    "pando",
    "bolivia",
    "total",
)


def strip_accents(text: str) -> str:
    """Elimina tildes y normaliza a minúsculas para búsqueda flexible."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def extract_years_and_raw_labels(df: pd.DataFrame) -> tuple[list[int], list[str]]:
    """Extrae años de 4 dígitos y sus etiquetas originales desde encabezados o celdas."""
    years: set[int] = set()
    raw_labels: set[str] = set()

    for col in df.columns:
        col_str = str(col).strip()
        if YEAR_PATTERN.search(col_str):
            for match in YEAR_PATTERN.findall(col_str):
                years.add(int(match))
            raw_labels.add(col_str)

    # Revisar las primeras 15 filas y todas las columnas de texto/cortas para detectar años
    for row_idx in range(len(df)):
        for val in df.iloc[row_idx].tolist():
            if pd.isna(val):
                continue
            val_str = str(val).strip()
            # Evitar confundir cifras grandes (población/vehículos) con años
            if len(val_str) <= 15:
                if re.fullmatch(r"(199\d|20[0-3]\d)(\.0+)?(\s*[\(\[]?[a-zA-Z\*]+[\)\]]?)?", val_str):
                    year_match = YEAR_PATTERN.search(val_str)
                    if year_match:
                        years.add(int(year_match.group(1)))
                        raw_labels.add(val_str)
                elif row_idx < 15 and YEAR_PATTERN.search(val_str) and not re.search(r"\d{5,}", val_str):
                    # Puede ser título o encabezado con año
                    for match in YEAR_PATTERN.findall(val_str):
                        years.add(int(match))
                    if len(val_str) <= 12:
                        raw_labels.add(val_str)

    return sorted(years), sorted(raw_labels)


def detect_unit_clues(df: pd.DataFrame) -> list[str]:
    """Detecta celdas de texto con pistas sobre unidades, moneda o precios."""
    clues: list[str] = []
    seen: set[str] = set()
    # Buscar principalmente en primeras 20 filas y últimas 15 filas (títulos, subtítulos, notas)
    candidate_rows = sorted(set(range(min(20, len(df)))) | set(range(max(0, len(df) - 15), len(df))))
    for row_idx in candidate_rows:
        for val in df.iloc[row_idx].tolist():
            if pd.isna(val):
                continue
            text = str(val).strip()
            if not text or len(text) < 3:
                continue
            norm = strip_accents(text)
            if any(kw in norm for kw in UNIT_KEYWORDS):
                if text not in seen:
                    seen.add(text)
                    clues.append(f"[fila {row_idx}] {text}")
    return clues


def detect_departments(df: pd.DataFrame) -> list[str]:
    """Detecta la ortografía exacta de departamentos y filas de totales."""
    found: list[str] = []
    seen: set[str] = set()
    for row_idx in range(len(df)):
        for col_idx in range(min(6, df.shape[1])):
            val = df.iloc[row_idx, col_idx]
            if pd.isna(val):
                continue
            text = str(val).strip()
            norm = strip_accents(text)
            if any(token == norm or token in norm for token in DEPT_TOKENS):
                if len(text) <= 60 and text not in seen:
                    seen.add(text)
                    found.append(f"[fila {row_idx}, col {col_idx}] {text!r}")
    return found


def inspect_numeric_formats(df: pd.DataFrame) -> dict[str, Any]:
    """Audita tipos de datos y formatos numéricos en celdas de valores."""
    type_counts: dict[str, int] = {}
    sample_numeric_strings: list[str] = []
    sample_floats: list[Any] = []
    sample_ints: list[Any] = []
    special_tokens: set[str] = set()

    for val in df.to_numpy().ravel():
        if pd.isna(val):
            continue
        tname = type(val).__name__
        type_counts[tname] = type_counts.get(tname, 0) + 1

        if isinstance(val, int) and not isinstance(val, bool):
            if len(sample_ints) < 6 and val not in sample_ints:
                sample_ints.append(val)
        elif isinstance(val, float):
            if len(sample_floats) < 6 and val not in sample_floats:
                sample_floats.append(val)
        elif isinstance(val, str):
            s = val.strip()
            if s in {"-", "--", "...", "n.d.", "N/D", "n.a.", "NA", ""}:
                special_tokens.add(s)
            elif re.fullmatch(r"[\d\.\,\s\-\+]+", s) and any(ch.isdigit() for ch in s):
                if len(sample_numeric_strings) < 10 and s not in sample_numeric_strings:
                    sample_numeric_strings.append(s)

    return {
        "type_counts": type_counts,
        "sample_ints": sample_ints,
        "sample_floats": sample_floats,
        "sample_numeric_strings": sample_numeric_strings,
        "special_tokens": sorted(special_tokens),
    }


def inspect_excel_file(path: Path) -> None:
    """Inspecciona en detalle todas las hojas de un archivo Excel."""
    print("=" * 100)
    print(f"ARCHIVO: {path.name} ({path.stat().st_size:,} bytes)")
    print("=" * 100)

    wb = openpyxl.load_workbook(path, data_only=True)
    sheet_names = wb.sheetnames
    print(f"Hojas exactas ({len(sheet_names)}): {sheet_names}")

    for sheet_name in sheet_names:
        ws = wb[sheet_name]
        merged_count = len(ws.merged_cells.ranges)
        print("\n" + "-" * 90)
        print(
            f"HOJA: {sheet_name!r} | Dimensión openpyxl: {ws.max_row} filas x {ws.max_column} cols "
            f"| Celdas combinadas: {merged_count}"
        )
        print("-" * 90)

        df = pd.read_excel(path, sheet_name=sheet_name, header=None, engine="openpyxl")
        print(f"Dimensión pandas (header=None): {df.shape[0]} filas x {df.shape[1]} columnas")

        # Mostrar primeras 15 filas
        print("\n>>> PRIMERAS 15 FILAS (header=None):")
        pd.set_option("display.max_columns", 40)
        pd.set_option("display.width", 220)
        pd.set_option("display.max_colwidth", 45)
        print(df.head(15).to_string())

        # Mostrar últimas 10 filas
        print("\n>>> ÚLTIMAS 10 FILAS (header=None):")
        print(df.tail(10).to_string())

        # Años detectados
        years, raw_labels = extract_years_and_raw_labels(df)
        if years:
            print(f"\n>>> AÑOS DETECTADOS ({len(years)}): {min(years)}–{max(years)}")
            print(f"    Lista completa: {years}")
            print(f"    Etiquetas crudas detectadas: {raw_labels}")
        else:
            print("\n>>> AÑOS DETECTADOS: Ninguno")

        # Unidades / pistas
        clues = detect_unit_clues(df)
        print("\n>>> PISTAS DE UNIDADES / MONEDA / METADATOS:")
        if clues:
            for clue in clues:
                print(f"    - {clue}")
        else:
            print("    - Ninguna detectada en títulos/notas.")

        # Departamentos
        depts = detect_departments(df)
        print("\n>>> DEPARTAMENTOS / TOTALES DETECTADOS (ortografía exacta):")
        if depts:
            for d in depts:
                print(f"    - {d}")
        else:
            print("    - Ninguno detectado en las primeras 6 columnas.")

        # Formatos numéricos
        num_info = inspect_numeric_formats(df)
        print("\n>>> AUDITORÍA DE FORMATOS NUMÉRICOS:")
        print(f"    - Conteo de tipos Python: {num_info['type_counts']}")
        print(f"    - Muestra ints: {num_info['sample_ints']}")
        print(f"    - Muestra floats: {num_info['sample_floats']}")
        print(f"    - Muestra strings numéricos: {num_info['sample_numeric_strings']}")
        print(f"    - Tokens especiales: {num_info['special_tokens']}")

        # Resumen de valores únicos en columnas clave si parece formato largo
        if df.shape[0] > 40 and df.shape[1] <= 15:
            print("\n>>> RESUMEN DE COLUMNAS (posible tabla en formato largo):")
            for col_idx in range(df.shape[1]):
                col_vals = df.iloc[:, col_idx].dropna().unique()
                preview = col_vals[:12].tolist()
                print(f"    - Col {col_idx} ({len(col_vals)} únicos): {preview}")

    wb.close()


def main() -> None:
    """Punto de entrada principal para auditar todos los archivos en data/raw/."""
    if not RAW_DIR.exists():
        raise FileNotFoundError(f"No existe el directorio de datos crudos: {RAW_DIR}")

    files = sorted(p for p in RAW_DIR.iterdir() if p.is_file() and not p.name.startswith("~$"))
    print(f"Directorio auditado: {RAW_DIR}")
    print(f"Archivos encontrados ({len(files)}): {[f.name for f in files]}\n")

    for file_path in files:
        suffix = file_path.suffix.lower()
        if suffix in {".xlsx", ".xlsm"}:
            inspect_excel_file(file_path)
        elif suffix == ".csv":
            print("=" * 100)
            print(f"ARCHIVO CSV: {file_path.name}")
            df_csv = pd.read_csv(file_path)
            print(df_csv.head(15).to_string())
            print(df_csv.tail(10).to_string())
        else:
            print(f"Archivo omitido (formato no esperado): {file_path.name}")


if __name__ == "__main__":
    main()
