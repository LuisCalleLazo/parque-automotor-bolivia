"""Hallazgos narrativos calculados a partir de los datos filtrados.

Cada función recibe los mismos datos que dibuja un gráfico y devuelve una lista de
:class:`Insight` con cifras reales del periodo/territorio activos. Así las
explicaciones del dashboard nunca quedan desactualizadas al cambiar los filtros o al
sincronizar datos nuevos. No hay dependencias de Streamlit en este módulo.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.application.dto import (
    CorrelationAnalysis,
    GrowthClassificationReport,
    Insight,
    ProjectionResult,
)
from src.application.services.econometrics_service import (
    ElasticityModel,
    GrowthAssumptions,
    ScenarioResult,
)
from src.application.services.statistics_service import (
    correlation_strength,
    is_derived_pair,
    significance_stars,
)

NATIONALIZATION_YEAR = 2011
PANDEMIC_YEAR = 2020


# ------------------------------------------------------------------ utilidades
def _int(v: float) -> str:
    return f"{int(round(v)):,}"


def _num(v: float) -> str:
    """Cifras grandes sin decimales; pequeñas con uno."""
    return f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.1f}"


def _pct(v: float, decimals: int = 1) -> str:
    return f"{v:.{decimals}f}%"


def _people_per_vehicle(motorization: float) -> str:
    if motorization <= 0 or math.isnan(motorization):
        return "—"
    return f"{1000.0 / motorization:.1f}"


def _join(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " y " + names[-1]


# ------------------------------------------------------------------ Panorama
def evolution_insights(
    df: pd.DataFrame, metric_col: str, metric_label: str, start_year: int, end_year: int
) -> list[Insight]:
    data = df.loc[df["anio"].between(start_year, end_year), ["departamento", "anio", metric_col]].dropna()
    if data.empty:
        return []
    wide = data.pivot_table(index="anio", columns="departamento", values=metric_col).sort_index()
    first, last = wide.iloc[0], wide.iloc[-1]
    leader = str(last.idxmax())
    out = [
        Insight(
            f"{leader} lidera en {end_year}",
            f"Registra {_num(last.max())} en «{metric_label.split(' (')[0].lower()}», "
            f"{last.max() / last.min():.1f} veces el valor del departamento más bajo ({last.idxmin()}: {_num(last.min())}).",
        )
    ]

    if len(wide) >= 2:
        growth = (last / first.replace(0, np.nan)).dropna()
        if not growth.empty:
            fast = str(growth.idxmax())
            slow = str(growth.idxmin())
            out.append(
                Insight(
                    f"{fast} es el que más se multiplicó",
                    f"Pasó de {_num(first[fast])} a {_num(last[fast])} (×{growth.max():.1f}) entre {start_year} y {end_year}; "
                    f"en el otro extremo, {slow} creció ×{growth.min():.1f}.",
                    "positive",
                )
            )
        # Cambios de liderazgo (quién ocupa el primer lugar cada año).
        leaders = wide.idxmax(axis=1)
        changes = [(int(y), str(prev), str(cur)) for (y, cur), prev in zip(leaders.iloc[1:].items(), leaders.iloc[:-1]) if cur != prev]
        if changes:
            y, prev, cur = changes[-1]
            out.append(
                Insight(
                    f"Cambio de liderazgo en {y}",
                    f"{cur} superó a {prev} y desde entonces "
                    + ("se mantiene en el primer lugar." if leaders.iloc[-1] == cur else "el liderazgo volvió a cambiar."),
                    "warning",
                )
            )
    return out


def yoy_insights(national: pd.DataFrame) -> list[Insight]:
    agg = national.dropna(subset=["crecimiento_interanual_pct"])
    if agg.empty:
        return [Insight("Se necesitan al menos dos años", "Amplía el horizonte para calcular variaciones interanuales.")]
    g = agg.set_index("anio")["crecimiento_interanual_pct"]
    net = agg.set_index("anio")["vehiculos_netos_anio"]
    top_y, low_y = int(g.idxmax()), int(g.idxmin())
    out = [
        Insight(
            f"Mayor salto: {top_y} ({_pct(g.max())})",
            f"Ese año se sumaron {_int(net[top_y])} vehículos netos"
            + (" — coincide con la nacionalización de autos indocumentados (Ley 133)." if top_y == NATIONALIZATION_YEAR else "."),
            "positive",
        ),
        Insight(
            f"Menor ritmo: {low_y} ({_pct(g.min())})",
            ("Coincide con la pandemia: " if low_y == PANDEMIC_YEAR else "")
            + (
                "aun así el parque siguió creciendo, solo que más despacio."
                if g.min() > 0
                else "el parque se redujo en términos netos."
            ),
            "warning",
        ),
    ]
    mean_g = float(g.mean())
    recent = g.tail(3)
    trend = "por debajo" if recent.mean() < mean_g else "por encima"
    out.append(
        Insight(
            f"Ritmo medio: {_pct(mean_g)} anual",
            f"Los últimos {len(recent)} años promedian {_pct(float(recent.mean()))}, {trend} del promedio del periodo "
            f"({int(g.gt(mean_g).sum())} de {len(g)} años superaron la media).",
        )
    )
    return out


def regional_insights(regional: pd.DataFrame) -> list[Insight]:
    if regional.empty:
        return []
    wide = regional.pivot_table(index="anio", columns="region", values="vehiculos").sort_index()
    eje_col = next((c for c in wide.columns if "Eje" in str(c)), wide.columns[0])
    share = wide[eje_col] / wide.sum(axis=1) * 100.0
    y0, y1 = int(share.index[0]), int(share.index[-1])
    delta = float(share.iloc[-1] - share.iloc[0])
    out = [
        Insight(
            f"El Eje Troncal concentra {_pct(float(share.iloc[-1]))} en {y1}",
            f"Es decir, cerca de {round(share.iloc[-1] / 10)} de cada 10 vehículos del país circulan en Santa Cruz, La Paz y Cochabamba.",
        )
    ]
    if y1 > y0:
        direction = "ganó" if delta > 0 else "perdió"
        out.append(
            Insight(
                f"{direction.capitalize()} {abs(delta):.2f} pts desde {y0}",
                (
                    "La concentración es prácticamente estructural: el resto del país crece al mismo ritmo y no le quita peso al eje."
                    if abs(delta) < 1.5
                    else f"El resto del país {'pierde' if delta > 0 else 'gana'} participación de forma apreciable."
                ),
                "neutral" if abs(delta) < 1.5 else "warning",
            )
        )
        out.append(
            Insight(
                f"Rango de participación: {_pct(float(share.min()))} – {_pct(float(share.max()))}",
                f"Mínimo en {int(share.idxmin())} y máximo en {int(share.idxmax())}.",
            )
        )
    return out


def national_conclusion(national: pd.DataFrame, start_year: int, end_year: int) -> Insight | None:
    if national.empty:
        return None
    first, last = national.iloc[0], national.iloc[-1]
    mult = last["vehiculos"] / first["vehiculos"] if first["vehiculos"] else float("nan")
    return Insight(
        f"Conclusión del panorama ({start_year}–{end_year})",
        f"El territorio seleccionado pasó de {_int(first['vehiculos'])} a {_int(last['vehiculos'])} vehículos "
        f"(×{mult:.1f}). Hoy existe 1 vehículo por cada {_people_per_vehicle(float(last['tasa_motorizacion']))} habitantes "
        f"(frente a 1 por cada {_people_per_vehicle(float(first['tasa_motorizacion']))} en {start_year}), lo que implica más presión sobre "
        "vías, combustible subvencionado y transporte urbano.",
    )


# ------------------------------------------------------------------ Departamentos
def cagr_insights(cagr_df: pd.DataFrame, start_year: int, end_year: int) -> list[Insight]:
    if cagr_df.empty or cagr_df["CAGR Vehículos (%)"].isna().all():
        return []
    d = cagr_df.set_index("Departamento")
    fast, slow = str(d["CAGR Vehículos (%)"].idxmax()), str(d["CAGR Vehículos (%)"].idxmin())
    v0_col = f"Vehículos ({start_year})"
    total0 = float(d[v0_col].sum())
    share0 = float(d.loc[fast, v0_col]) / total0 * 100.0 if total0 else 0.0
    out = [
        Insight(
            f"{fast}: {_pct(float(d.loc[fast, 'CAGR Vehículos (%)']), 2)} anual",
            f"Es el crecimiento compuesto más rápido"
            + (
                f", pero parte de una base muy pequeña ({_int(d.loc[fast, v0_col])} vehículos, {share0:.1f}% del total en {start_year}): "
                "es un efecto base, no un parque grande."
                if share0 < 3
                else "."
            ),
            "positive",
        ),
        Insight(
            f"{slow}: {_pct(float(d.loc[slow, 'CAGR Vehículos (%)']), 2)} anual",
            "Es el ritmo más lento del grupo; aun así su parque se multiplicó "
            f"×{float(d.loc[slow, 'Multiplicador (×)']):.1f}.",
        ),
    ]
    added = (d[f"Vehículos ({end_year})"] - d[v0_col]).sort_values(ascending=False)
    if len(added) >= 1:
        out.append(
            Insight(
                f"{added.index[0]} aportó más vehículos nuevos",
                f"Sumó {_int(added.iloc[0])} unidades, el {added.iloc[0] / added.sum() * 100:.1f}% de todo el aumento del grupo: "
                "la tasa (%) y el volumen absoluto cuentan historias distintas.",
                "warning" if added.index[0] != fast else "neutral",
            )
        )
    return out


def motorization_insights(cagr_df: pd.DataFrame, end_year: int) -> list[Insight]:
    col = f"Motorización ({end_year})"
    if cagr_df.empty or col not in cagr_df:
        return []
    d = cagr_df.set_index("Departamento")[col]
    top, low = str(d.idxmax()), str(d.idxmin())
    out = [
        Insight(
            f"{top}: {d.max():.1f} por 1,000 hab.",
            f"Equivale a 1 vehículo por cada {_people_per_vehicle(float(d.max()))} personas, la mayor densidad vehicular del grupo.",
            "positive",
        ),
        Insight(
            f"{low}: {d.min():.1f} por 1,000 hab.",
            f"1 vehículo por cada {_people_per_vehicle(float(d.min()))} personas; la brecha entre extremos es de ×{d.max() / d.min():.1f}.",
            "warning",
        ),
    ]
    size_rank = cagr_df.set_index("Departamento")[f"Vehículos ({end_year})"].rank(ascending=False)
    mot_rank = d.rank(ascending=False)
    jump = (size_rank - mot_rank).sort_values(ascending=False)
    if len(jump) and jump.iloc[0] >= 2:
        name = str(jump.index[0])
        out.append(
            Insight(
                f"{name} sube {int(jump.iloc[0])} puestos al medir por habitante",
                f"Es #{int(size_rank[name])} en parque total pero #{int(mot_rank[name])} en motorización: "
                "tiene pocos autos en términos absolutos, pero muchos para su población.",
            )
        )
    return out


def bubble_insights(df_snap: pd.DataFrame, snap_year: int) -> list[Insight]:
    snap = df_snap.dropna(subset=["pib_per_capita_usd", "tasa_motorizacion"])
    if len(snap) < 3:
        return [Insight("Muy pocos departamentos", "Selecciona al menos tres para evaluar la relación ingreso–motorización.")]
    x, y = snap["pib_per_capita_usd"].to_numpy(float), snap["tasa_motorizacion"].to_numpy(float)
    r = float(np.corrcoef(x, y)[0, 1])
    slope, intercept = np.polyfit(x, y, 1)
    resid = pd.Series(y - (slope * x + intercept), index=snap["departamento"])
    out = [
        Insight(
            f"Correlación {correlation_strength(r)} (r = {r:.2f}) en {snap_year}",
            f"En promedio, cada USD 1,000 adicionales de PIB per cápita se asocian con {slope * 1000:+.1f} vehículos más por cada 1,000 habitantes "
            f"(ajuste lineal sobre {len(snap)} departamentos; asociación, no causalidad).",
            "positive" if r > 0.4 else "neutral",
        ),
        Insight(
            f"{resid.idxmax()} tiene más autos de los que su ingreso sugiere",
            f"Está {resid.max():+.0f} vehículos por 1,000 hab. por encima de la tendencia; factores como el contrabando, "
            "la extensión urbana o el transporte público también pesan.",
            "warning",
        ),
        Insight(
            f"{resid.idxmin()} queda por debajo de la tendencia",
            f"Registra {resid.min():+.0f} vehículos por 1,000 hab. respecto a lo esperado para su nivel de ingreso.",
        ),
    ]
    return out


# ------------------------------------------------------------------ Correlación
def correlation_insights(analysis: CorrelationAnalysis) -> list[Insight]:
    if not analysis.pairs:
        return [Insight("Datos insuficientes", "Amplía el horizonte o la selección de departamentos para estimar correlaciones.")]
    empirical = [p for p in analysis.pairs if not is_derived_pair(p.var_a, p.var_b)]
    derived = [p for p in analysis.pairs if is_derived_pair(p.var_a, p.var_b)]
    out: list[Insight] = []
    if empirical:
        top = empirical[0]
        out.append(
            Insight(
                f"{top.var_a} ↔ {top.var_b}: r = {top.coefficient:+.2f}{significance_stars(top.p_value)}",
                f"Es la relación {correlation_strength(top.coefficient)} más destacada "
                f"({'se mueven en la misma dirección' if top.coefficient > 0 else 'se mueven en direcciones opuestas'}; n = {top.n_obs}).",
                "positive",
            )
        )
        weak = min(empirical, key=lambda p: abs(p.coefficient))
        out.append(
            Insight(
                f"Relación más débil: {weak.var_a} ↔ {weak.var_b} (r = {weak.coefficient:+.2f})",
                "Conocer una de estas variables casi no ayuda a anticipar la otra"
                + (" (no significativa al 10%)." if weak.p_value >= 0.10 else "."),
            )
        )
    if analysis.perspective == "levels":
        out.append(
            Insight(
                "Cuidado con el efecto tamaño",
                "En niveles, los departamentos grandes tienen a la vez más población, PIB y vehículos; eso infla las correlaciones. "
                "Cambia a «Dentro de cada departamento» para aislar la co-variación en el tiempo.",
                "warning",
            )
        )
    elif analysis.perspective == "growth":
        out.append(
            Insight(
                "Las variaciones anuales son más exigentes",
                "Al quitar la tendencia común, las correlaciones caen: muestran si los años en que más crece la economía "
                "son también los años en que más crece el parque.",
                "warning",
            )
        )
    if derived:
        d = derived[0]
        out.append(
            Insight(
                f"{d.var_a} ↔ {d.var_b} es aritmética",
                "Una variable se calcula a partir de la otra, así que su correlación alta no es un hallazgo empírico.",
            )
        )
    return out


# ------------------------------------------------------------------ Modelado
def prediction_insights(pred_df: pd.DataFrame) -> list[Insight]:
    d = pred_df.copy()
    d["err_pct"] = (d["predicho"] - d["vehiculos"]) / d["vehiculos"] * 100.0
    within5 = float(d["err_pct"].abs().le(5).mean() * 100.0)
    bias = float(d["err_pct"].mean())
    over = d.loc[d["err_pct"].idxmax()]
    under = d.loc[d["err_pct"].idxmin()]
    out = [
        Insight(
            f"{within5:.0f}% de las estimaciones caen a ±5% del valor real",
            f"{int(d['err_pct'].abs().le(5).sum())} de {len(d)} observaciones de prueba (departamento × año).",
            "positive" if within5 >= 70 else "warning",
        ),
        Insight(
            f"Sesgo medio: {bias:+.1f}%",
            "El modelo tiende a " + ("sobreestimar" if bias > 0 else "subestimar") + " el parque"
            + (" de forma leve." if abs(bias) < 3 else " de forma sistemática: los puntos se alejan hacia un lado de la diagonal."),
            "neutral" if abs(bias) < 3 else "warning",
        ),
    ]
    worst = over if abs(over["err_pct"]) >= abs(under["err_pct"]) else under
    out.append(
        Insight(
            f"Mayor desvío: {worst['departamento']} {int(worst['anio'])}",
            f"Estimó {_int(worst['predicho'])} frente a {_int(worst['vehiculos'])} reales ({worst['err_pct']:+.1f}%).",
        )
    )
    return out


def department_error_insights(err_df: pd.DataFrame) -> list[Insight]:
    if err_df.empty:
        return []
    d = err_df.set_index("departamento")
    best, worst = str(d["MAPE_pct"].idxmin()), str(d["MAPE_pct"].idxmax())
    out = [
        Insight(
            f"Más preciso en {best} ({_pct(float(d.loc[best, 'MAPE_pct']), 2)})",
            f"Se equivoca en promedio por ~{_int(d.loc[best, 'MAE'])} vehículos, unos {d.loc[best, 'MAPE_pct'] * 10:.0f} por cada 1,000 reales.",
            "positive",
        ),
        Insight(
            f"Menos preciso en {worst} ({_pct(float(d.loc[worst, 'MAPE_pct']), 2)})",
            "Su sesgo medio es de "
            f"{d.loc[worst, 'sesgo_medio']:+,.0f} vehículos ("
            + ("sobreestima" if d.loc[worst, "sesgo_medio"] > 0 else "subestima")
            + "). Los departamentos pequeños o con crecimiento muy acelerado son más difíciles de anticipar.",
            "warning",
        ),
    ]
    spread = float(d["MAPE_pct"].max() / max(d["MAPE_pct"].min(), 1e-9))
    out.append(Insight(f"Brecha de precisión ×{spread:.0f}", "Entre el departamento mejor y peor estimado."))
    return out


def coefficient_insights(coef_df: pd.DataFrame, label_col: str = "variable_es") -> list[Insight]:
    if coef_df.empty:
        return []
    d = coef_df.set_index(label_col)["coeficiente"]
    nz = d[d.abs() > 1e-9]
    out = []
    if not nz.empty:
        top = nz.abs().idxmax()
        out.append(
            Insight(
                f"Factor dominante: {top}",
                f"Coeficiente estandarizado {d[top]:+,.0f}: cuando esta variable sube una desviación estándar, la estimación cambia en ese número de vehículos (manteniendo lo demás constante).",
                "positive",
            )
        )
    neg = d[d < 0]
    if not neg.empty:
        n = neg.idxmin()
        out.append(Insight(f"Mayor efecto negativo: {n}", f"Coeficiente {d[n]:+,.0f}: ajusta el nivel estimado hacia abajo."))
    zeros = d[d.abs() <= 1e-9]
    if not zeros.empty:
        out.append(
            Insight(
                f"{len(zeros)} variable(s) anuladas",
                f"La regularización las llevó a 0 por no aportar información adicional: {_join([str(z) for z in zeros.index[:4]])}.",
            )
        )
    return out


def confusion_insights(report: GrowthClassificationReport) -> list[Insight]:
    chance = 100.0 / len(report.classes)
    acc = report.accuracy * 100.0
    out = [
        Insight(
            f"Acierta la categoría en {report.n_correct} de {report.n_obs} casos ({acc:.0f}%)",
            f"Un clasificador al azar acertaría ~{chance:.0f}%. "
            + (
                "El modelo distingue bien qué departamentos crecen más."
                if acc >= chance + 20
                else "El modelo apenas supera al azar al anticipar el ritmo de crecimiento."
                if acc > chance + 5
                else "El modelo no logra anticipar el ritmo de crecimiento mejor que el azar."
            ),
            "positive" if acc >= chance + 20 else "warning",
        ),
        Insight(
            f"Sesgo en el ritmo: {report.mean_growth_bias_pp:+.1f} pts porcentuales",
            (
                "Estima crecimientos más altos que los reales: aprendió de años de expansión rápida y el periodo de prueba fue más moderado."
                if report.mean_growth_bias_pp > 0.5
                else "Estima crecimientos más bajos que los reales."
                if report.mean_growth_bias_pp < -0.5
                else "No hay sesgo apreciable en el ritmo estimado."
            ),
            "warning" if abs(report.mean_growth_bias_pp) > 0.5 else "positive",
        ),
        Insight(
            f"{report.severe_errors} confusiones graves (Bajo ↔ Alto)",
            f"Correlación de rangos entre crecimiento real y estimado: ρ = {report.growth_rank_correlation:+.2f}. "
            "Un MAPE bajo en niveles no garantiza acertar el ritmo: el parque del año previo explica casi todo el nivel, "
            "pero no las diferencias de crecimiento.",
            "warning" if report.severe_errors > report.n_obs * 0.15 else "neutral",
        ),
    ]
    return out


def simulator_insights(
    proj: ProjectionResult,
    scenario: ScenarioResult,
    model: ElasticityModel,
    assumed: GrowthAssumptions,
    gdp_coefficient: float | None,
    per_point: float,
) -> list[Insight]:
    """Hallazgos del simulador: escenario, descomposición, sensibilidad y por qué Lasso no responde."""
    out = [
        Insight(
            f"Tu escenario: {_int(scenario.scenario)} vehículos en {proj.target_year}",
            f"{scenario.adjustment_pct:+.2f}% frente al pronóstico central. Población: {scenario.population_effect_pct:+.2f}%; "
            f"ingreso por habitante ({assumed.per_capita_pct:+.2f}% supuesto): {scenario.income_effect_pct:+.2f}%. "
            f"Rango con el intervalo de β: {_int(scenario.low)} – {_int(scenario.high)}.",
            "positive",
        ),
        Insight(
            f"Cada punto extra de PIB suma ~{_int(per_point)} vehículos",
            f"Es la elasticidad β = {model.beta:.2f}: +1% de ingreso por habitante se asocia con +{model.beta:.2f}% "
            f"de vehículos por habitante (IC 95%: {model.ci_low:.2f} a {model.ci_high:.2f}; p {_p(model.p_value)}).",
        ),
    ]
    if gdp_coefficient is not None and abs(gdp_coefficient) < 1e-9:
        out.append(
            Insight(
                "El pronóstico central no depende del PIB",
                "La regresión Lasso dejó el coeficiente del PIB en 0: el parque del año previo ya explica casi todo. "
                "Por eso el ajuste por PIB y población se hace con el modelo de elasticidades.",
                "warning",
            )
        )
    out.append(
        Insight(
            f"Población sola: {1 - model.beta:+.2f}% de parque por cada +1% de habitantes",
            "Si crece la población y el PIB no, el ingreso por persona baja y compensa casi todo el aumento. "
            "El parque crece en proporción cuando PIB y población suben juntos.",
        )
    )
    return out


def _p(value: float) -> str:
    return "< 0.001" if value < 0.001 else f"= {value:.3f}"
