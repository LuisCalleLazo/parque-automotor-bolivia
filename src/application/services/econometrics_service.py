"""Modelo econométrico de elasticidades y escenarios del simulador.

Por qué existe
--------------
El mejor modelo predictivo (Lasso del Experimento B) explica el parque de un año casi
solo con el parque del año anterior: la regularización deja el coeficiente del PIB en 0.
Es un buen pronóstico de inercia, pero no sirve para preguntar "¿qué pasa si el PIB o la
población crecen más?". Para eso se estima un modelo econométrico clásico de tenencia
vehicular (Dargay y Gately) con datos de panel:

    ln(motorización_it) = α_i + β · ln(PIB per cápita_it) + ε_it

* ``motorización = vehículos / población`` ⇒ el parque responde 1 a 1 a la población
  si el ingreso por persona no cambia.
* ``β`` es la **elasticidad ingreso** de la motorización: +1% de PIB por habitante se
  asocia con +β% de vehículos por habitante.
* ``α_i`` (efecto fijo) absorbe lo propio de cada departamento (geografía, contrabando…).
* Errores estándar agrupados por departamento (las observaciones de un mismo
  departamento no son independientes).

Escenario del simulador
-----------------------
Se parte del pronóstico central (inercia) y se ajusta por la diferencia entre los
supuestos del usuario y el ritmo reciente del departamento (media de los últimos años):

    escenario = central × (1 + g_pob)/(1 + ḡ_pob) × [ (1+g_pc) / (1+ḡ_pc) ]^β,
    con 1 + g_pc = (1 + g_pib) / (1 + g_pob)

Si los supuestos coinciden con el ritmo reciente, el escenario es el pronóstico central.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

RECENT_YEARS = 3


@dataclass(frozen=True)
class ElasticityModel:
    beta: float
    std_error: float
    ci_low: float
    ci_high: float
    p_value: float
    r2: float
    n_obs: int
    n_groups: int


@dataclass(frozen=True)
class GrowthAssumptions:
    gdp_pct: float
    population_pct: float

    @property
    def per_capita_pct(self) -> float:
        return ((1 + self.gdp_pct / 100) / (1 + self.population_pct / 100) - 1) * 100


@dataclass(frozen=True)
class ScenarioResult:
    central: float  # pronóstico por inercia (ritmo reciente)
    scenario: float  # ajustado por los supuestos del usuario
    low: float  # con el extremo inferior del IC 95% de β
    high: float  # con el extremo superior del IC 95% de β
    population_effect_pct: float
    income_effect_pct: float

    @property
    def adjustment_pct(self) -> float:
        return (self.scenario / self.central - 1) * 100 if self.central else 0.0


def estimate_income_elasticity(panel: pd.DataFrame) -> ElasticityModel:
    """ln(motorización) = α_departamento + β·ln(PIB per cápita), SE agrupados por departamento."""
    data = panel.loc[(panel["tasa_motorizacion"] > 0) & (panel["pib_per_capita_usd"] > 0)].copy()
    data["ln_mot"] = np.log(data["tasa_motorizacion"])
    data["ln_pibpc"] = np.log(data["pib_per_capita_usd"])
    groups = data["departamento"].astype("category").cat.codes
    fit = smf.ols("ln_mot ~ ln_pibpc + C(departamento)", data=data).fit(
        cov_type="cluster", cov_kwds={"groups": groups}
    )
    low, high = (float(v) for v in fit.conf_int().loc["ln_pibpc"])
    return ElasticityModel(
        beta=float(fit.params["ln_pibpc"]),
        std_error=float(fit.bse["ln_pibpc"]),
        ci_low=low,
        ci_high=high,
        p_value=float(fit.pvalues["ln_pibpc"]),
        r2=float(fit.rsquared),
        n_obs=int(fit.nobs),
        n_groups=int(data["departamento"].nunique()),
    )


def recent_growth(panel: pd.DataFrame, department: str, years: int = RECENT_YEARS) -> GrowthAssumptions:
    """Crecimiento anual medio (compuesto) del PIB y la población en los últimos ``years`` años."""
    d = panel.loc[panel["departamento"] == department].sort_values("anio")
    span = d.tail(years + 1)
    n = len(span) - 1
    if n < 1:
        return GrowthAssumptions(0.0, 0.0)

    def cagr(col: str) -> float:
        first, last = float(span[col].iloc[0]), float(span[col].iloc[-1])
        return ((last / first) ** (1 / n) - 1) * 100 if first > 0 else 0.0

    return GrowthAssumptions(cagr("pib_miles_usd"), cagr("poblacion"))


def project_scenario(
    central: float, baseline: GrowthAssumptions, assumed: GrowthAssumptions, model: ElasticityModel
) -> ScenarioResult:
    """Ajusta el pronóstico central por la desviación de los supuestos respecto al ritmo reciente."""
    pop_factor = (1 + assumed.population_pct / 100) / (1 + baseline.population_pct / 100)
    pc_ratio = (1 + assumed.per_capita_pct / 100) / (1 + baseline.per_capita_pct / 100)

    def apply(beta: float) -> float:
        return central * pop_factor * pc_ratio**beta

    return ScenarioResult(
        central=central,
        scenario=apply(model.beta),
        low=apply(model.ci_low) if pc_ratio >= 1 else apply(model.ci_high),
        high=apply(model.ci_high) if pc_ratio >= 1 else apply(model.ci_low),
        population_effect_pct=(pop_factor - 1) * 100,
        income_effect_pct=(pc_ratio**model.beta - 1) * 100,
    )


def sensitivity_curve(
    central: float,
    baseline: GrowthAssumptions,
    population_pct: float,
    model: ElasticityModel,
    gdp_range: tuple[float, float] = (-10.0, 15.0),
    step: float = 0.5,
) -> pd.DataFrame:
    """Escenario para cada crecimiento del PIB del rango (con la población fija)."""
    values = np.arange(gdp_range[0], gdp_range[1] + step / 2, step)
    rows = []
    for g in values:
        res = project_scenario(central, baseline, GrowthAssumptions(float(g), population_pct), model)
        rows.append({"pib_pct": float(g), "escenario": res.scenario, "bajo": res.low, "alto": res.high})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- Variables del estudio
MODEL_VARIABLES: list[dict[str, str]] = [
    {
        "Rol": "Dependiente (Y)",
        "Variable": "Vehículos registrados",
        "Columna": "vehiculos",
        "Qué mide": "Parque automotor del departamento en el año (RUAT, INE).",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "—",
    },
    {
        "Rol": "Dependiente (Y)",
        "Variable": "ln(motorización)",
        "Columna": "tasa_motorizacion",
        "Qué mide": "Vehículos por cada 1,000 habitantes, en logaritmo.",
        "Modelos": "Elasticidades",
        "Efecto esperado": "—",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "Parque del año previo",
        "Columna": "vehiculos_lag1",
        "Qué mide": "Vehículos del mismo departamento el año anterior (inercia).",
        "Modelos": "Experimento B",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "Población",
        "Columna": "poblacion",
        "Qué mide": "Habitantes proyectados por el INE.",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "PIB departamental",
        "Columna": "pib_miles_usd",
        "Qué mide": "Producción del departamento en miles de USD (CEPALSTAT).",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "ln(PIB per cápita)",
        "Columna": "pib_per_capita_usd",
        "Qué mide": "Ingreso por habitante en USD, en logaritmo.",
        "Modelos": "Elasticidades",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "Año (tendencia)",
        "Columna": "anio",
        "Qué mide": "Captura el crecimiento común en el tiempo.",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "Nacionalización 2011",
        "Columna": "evento_nacionalizacion_2011",
        "Qué mide": "Vale 1 en 2011 (Ley 133, regularización de vehículos).",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "Positivo",
    },
    {
        "Rol": "Independiente (X)",
        "Variable": "Pandemia 2020",
        "Columna": "evento_pandemia_2020",
        "Qué mide": "Vale 1 en 2020 (COVID-19).",
        "Modelos": "Experimentos A y B",
        "Efecto esperado": "Negativo",
    },
    {
        "Rol": "Control",
        "Variable": "Departamento (efecto fijo)",
        "Columna": "departamento",
        "Qué mide": "Diferencias permanentes entre departamentos.",
        "Modelos": "Todos",
        "Efecto esperado": "Según el departamento",
    },
]


def model_variables() -> pd.DataFrame:
    return pd.DataFrame(MODEL_VARIABLES)
