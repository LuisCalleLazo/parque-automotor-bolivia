"""Pipeline ETL reproducible (Excel → CSV procesado), sin requerir MongoDB.

Conserva el comportamiento original de ``python src/etl.py``: integra las tres
fuentes de ``data/raw/``, aplica las reglas de negocio, valida la integridad
(incluida la conciliación exacta con la fila ``TOTAL`` nacional) y exporta
``data/processed/panel_parque_automotor.csv`` para los notebooks.

La lógica vive ahora en las capas de dominio e infraestructura; para persistir
en MongoDB usa ``python -m src.presentation.cli sync``.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from src.core.config import get_settings  # noqa: E402
from src.domain.services.panel_rules import derive_panel_variables, validate_panel  # noqa: E402
from src.infrastructure.data_sources import ExcelPanelDataSource  # noqa: E402
from src.infrastructure.persistence import CsvPanelExporter  # noqa: E402


def build_panel() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extrae las fuentes Excel y genera el panel con todas sus variables derivadas."""
    files = get_settings().source_files
    extraction = ExcelPanelDataSource(files["parque"], files["poblacion"], files["pib"]).extract()
    return derive_panel_variables(extraction.base_panel), extraction.national_totals


def main() -> None:
    settings = get_settings()
    panel, national_totals = build_panel()
    audit = validate_panel(panel, national_totals)
    output = CsvPanelExporter(settings.processed_data_path).export(panel)

    print("VALIDACIÓN CRUZADA CON TOTAL NACIONAL DEL EXCEL:")
    print(f"  - Años verificados: {int(audit['reconciliation_years'])} ({int(audit['year_min'])}–{int(audit['year_max'])})")
    print(f"  - Diferencia máxima absoluta (suma 9 deptos vs. fila TOTAL): {audit['reconciliation_max_diff']:.1f} vehículos")
    print("\nETL COMPLETADO Y VALIDADO CON ÉXITO")
    print(f"  - Archivo generado: {output}")
    print(f"  - Dimensiones: {panel.shape[0]} filas × {panel.shape[1]} columnas")
    print(f"  - Columnas: {panel.columns.tolist()}")
    last_year = int(panel["anio"].max())
    print(f"\nResumen {last_year} por departamento:")
    print(
        panel.loc[
            panel["anio"] == last_year,
            ["departamento", "vehiculos", "poblacion", "pib_miles_usd", "tasa_motorizacion", "pib_per_capita_usd"],
        ]
        .sort_values("vehiculos", ascending=False)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
