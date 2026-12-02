from __future__ import annotations

import math

from src.application.services.analytics_service import (
    compute_cagr_table,
    compute_kpis,
    compute_national_series,
    enrich_panel,
    filter_panel,
)
from src.application.services.figure_catalog import FigureCatalogService
from src.core.config import Settings
from src.domain.services.panel_rules import derive_panel_variables
from tests.test_domain import make_base


def panel():
    return enrich_panel(derive_panel_variables(make_base()))


def test_national_series_and_kpis() -> None:
    df = panel()
    nat = compute_national_series(df)
    assert list(nat["anio"]) == [2010, 2011, 2012]
    assert math.isnan(nat.loc[0, "crecimiento_interanual_pct"])

    kpi = compute_kpis(df, filter_panel(df, ["La Paz", "Pando"], 2010, 2012), 2010, 2012)
    assert kpi.n_years == 2
    assert kpi.vehicles_start == 2000 + 9000
    assert kpi.cagr_pct > 0
    assert 0 < kpi.eje_share_end_pct < 100


def test_cagr_table_has_one_row_per_department() -> None:
    table = compute_cagr_table(panel(), 2010, 2012)
    assert len(table) == 9
    assert abs(table["Participación (%)"].sum() - 100.0) < 1e-9


def test_figure_catalog_finds_project_figures() -> None:
    catalog = FigureCatalogService(Settings(_env_file=None).figures_path)
    available = catalog.available()
    assert len(available) == 14
    assert FigureCatalogService.filter(available, query="SHAP")
