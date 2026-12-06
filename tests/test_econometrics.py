"""Modelo de elasticidades y escenarios del simulador."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.application.services.econometrics_service import (
    ElasticityModel,
    GrowthAssumptions,
    estimate_income_elasticity,
    model_variables,
    project_scenario,
    recent_growth,
    sensitivity_curve,
)
from src.domain.services.panel_rules import derive_panel_variables
from tests.test_domain import make_base

MODEL = ElasticityModel(beta=1.2, std_error=0.3, ci_low=0.6, ci_high=1.8, p_value=0.001, r2=0.7, n_obs=100, n_groups=9)


def synthetic_panel(beta: float = 1.5) -> pd.DataFrame:
    """Panel donde ln(motorización) = α_i + β·ln(PIB per cápita) + ruido pequeño."""
    rng = np.random.default_rng(3)
    base = make_base(range(2010, 2020))
    base["pib_miles_usd"] = base["pib_miles_usd"] * np.exp(rng.normal(0.05, 0.08, len(base))).cumprod() ** 0.1
    base["poblacion"] = (base["poblacion"] * (1 + 0.01 * (base["anio"] - 2010))).round()
    pib_pc = base["pib_miles_usd"] * 1000 / base["poblacion"]
    alpha = base.groupby("departamento").ngroup() * 0.1
    motor = np.exp(alpha + beta * np.log(pib_pc) - 3 + rng.normal(0, 0.005, len(base)))
    base["vehiculos"] = (motor * base["poblacion"] / 1000).round().clip(lower=1)
    return derive_panel_variables(base)


def test_elasticity_recovers_true_beta() -> None:
    model = estimate_income_elasticity(synthetic_panel(beta=1.5))
    assert model.beta == pytest.approx(1.5, abs=0.1)
    assert model.ci_low < model.beta < model.ci_high
    assert model.p_value < 0.01 and model.n_groups == 9


def test_scenario_equals_central_at_recent_pace() -> None:
    baseline = GrowthAssumptions(4.0, 1.5)
    res = project_scenario(1000.0, baseline, baseline, MODEL)
    assert res.scenario == pytest.approx(1000.0)
    assert res.adjustment_pct == pytest.approx(0.0)


def test_scenario_responds_to_gdp_and_population() -> None:
    baseline = GrowthAssumptions(4.0, 1.5)
    higher_gdp = project_scenario(1000.0, baseline, GrowthAssumptions(9.0, 1.5), MODEL)
    lower_gdp = project_scenario(1000.0, baseline, GrowthAssumptions(-1.0, 1.5), MODEL)
    assert higher_gdp.scenario > 1000.0 > lower_gdp.scenario
    assert higher_gdp.low <= higher_gdp.scenario <= higher_gdp.high
    assert lower_gdp.low <= lower_gdp.scenario <= lower_gdp.high

    # PIB y población suben juntos un 1% extra: el parque crece ~1% (ingreso por persona igual).
    together = project_scenario(1000.0, baseline, GrowthAssumptions(5.04, 2.515), MODEL)
    assert together.scenario == pytest.approx(1010.0, rel=1e-3)


def test_sensitivity_curve_is_increasing_in_gdp() -> None:
    curve = sensitivity_curve(1000.0, GrowthAssumptions(4.0, 1.5), 1.5, MODEL)
    assert curve["escenario"].is_monotonic_increasing
    assert (curve["bajo"] <= curve["alto"]).all()


def test_recent_growth_and_variable_catalog() -> None:
    panel = derive_panel_variables(make_base(range(2010, 2016)))
    growth = recent_growth(panel, "La Paz", years=3)
    assert growth.population_pct == pytest.approx(0.0)
    assert growth.gdp_pct > 0
    roles = set(model_variables()["Rol"])
    assert {"Dependiente (Y)", "Independiente (X)"} <= roles
