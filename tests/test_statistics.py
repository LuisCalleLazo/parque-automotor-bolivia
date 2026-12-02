"""Matriz de correlación, matriz de confusión del crecimiento y hallazgos narrativos."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.application.dto import ExperimentBundle
from src.application.services import insights_service
from src.application.services.analytics_service import (
    compute_cagr_table,
    compute_national_series,
    compute_regional_series,
    enrich_panel,
)
from src.application.services.statistics_service import (
    GROWTH_CLASSES,
    classify_growth_predictions,
    compute_correlation_matrix,
    is_derived_pair,
    significance_stars,
)
from src.domain.services.panel_rules import derive_panel_variables
from tests.test_domain import make_base


def panel(years=range(2010, 2016)) -> pd.DataFrame:
    base = make_base(years)
    # Crecimientos heterogéneos para que las correlaciones y clases no sean triviales.
    rng = np.random.default_rng(7)
    base["vehiculos"] = (base["vehiculos"] * (1 + rng.uniform(0, 0.3, len(base)))).round()
    return enrich_panel(derive_panel_variables(base))


@pytest.mark.parametrize("perspective", ["levels", "within", "growth"])
@pytest.mark.parametrize("method", ["pearson", "spearman"])
def test_correlation_matrix_is_symmetric_and_bounded(method: str, perspective: str) -> None:
    analysis = compute_correlation_matrix(panel(), method=method, perspective=perspective)
    m = analysis.matrix.to_numpy()
    assert np.allclose(m, m.T, equal_nan=True)
    assert np.nanmax(np.abs(m)) <= 1.0 + 1e-9
    assert np.allclose(np.diag(m), 1.0)
    assert analysis.pairs == sorted(analysis.pairs, key=lambda p: abs(p.coefficient), reverse=True)
    assert all(0.0 <= p.p_value <= 1.0 for p in analysis.pairs)


def test_correlation_drops_constant_columns() -> None:
    one_year = panel().query("anio == 2012")
    analysis = compute_correlation_matrix(one_year, perspective="levels")
    assert "Año (tendencia)" not in analysis.labels


def test_correlation_rejects_unknown_options() -> None:
    with pytest.raises(ValueError):
        compute_correlation_matrix(panel(), method="kendall")
    with pytest.raises(ValueError):
        compute_correlation_matrix(panel(), perspective="otra")


def test_helpers() -> None:
    assert significance_stars(0.001) == "***" and significance_stars(0.2) == ""
    assert is_derived_pair("Crec. vehículos", "Crec. motorización")
    assert not is_derived_pair("Vehículos", "PIB departamental")


def _bundle(pred_factor: np.ndarray) -> ExperimentBundle:
    df = panel()
    test = df.loc[df["anio"] >= 2013].reset_index(drop=True)
    preds = test["vehiculos"].to_numpy(float) * pred_factor
    result = type("R", (), {"test_predictions": {"M": preds}})()
    return ExperimentBundle(result, df.loc[df["anio"] < 2013], test, 2012, [])


def test_confusion_matrix_perfect_predictions() -> None:
    bundle = _bundle(np.ones(27))
    for criterion in ("relative", "absolute"):
        rep = classify_growth_predictions(bundle, "M", criterion=criterion)
        assert rep.accuracy == 1.0 and rep.severe_errors == 0
        assert rep.n_obs == 27 and rep.n_correct == 27
        assert list(rep.matrix.index) == GROWTH_CLASSES == list(rep.matrix.columns)
        assert abs(rep.mean_growth_bias_pp) < 1e-9


def test_confusion_matrix_relative_ignores_uniform_bias() -> None:
    bundle = _bundle(np.full(27, 1.03))  # sobreestima un 3% todo
    absolute = classify_growth_predictions(bundle, "M", criterion="absolute")
    relative = classify_growth_predictions(bundle, "M", criterion="relative")
    assert absolute.mean_growth_bias_pp > 0
    assert relative.accuracy >= absolute.accuracy
    assert int(absolute.matrix.to_numpy().sum()) == 27


def test_insights_are_generated_for_every_chart() -> None:
    df = panel()
    national = compute_national_series(df)
    cagr = compute_cagr_table(df, 2010, 2015)
    analysis = compute_correlation_matrix(df)
    bundle = _bundle(np.full(27, 1.01))
    report = classify_growth_predictions(bundle, "M")
    pred_df = bundle.test[["departamento", "anio", "vehiculos"]].assign(predicho=bundle.result.test_predictions["M"])

    groups = [
        insights_service.evolution_insights(df, "vehiculos", "Vehículos (u)", 2010, 2015),
        insights_service.yoy_insights(national),
        insights_service.regional_insights(compute_regional_series(df, 2010, 2015)),
        insights_service.cagr_insights(cagr, 2010, 2015),
        insights_service.motorization_insights(cagr, 2015),
        insights_service.bubble_insights(df.query("anio == 2015"), 2015),
        insights_service.correlation_insights(analysis),
        insights_service.prediction_insights(pred_df),
        insights_service.confusion_insights(report),
    ]
    for insights in groups:
        assert insights, "cada gráfico debe tener al menos un hallazgo"
        assert all(i.headline and i.detail and i.tone in {"neutral", "positive", "warning"} for i in insights)
    assert insights_service.national_conclusion(national, 2010, 2015) is not None
