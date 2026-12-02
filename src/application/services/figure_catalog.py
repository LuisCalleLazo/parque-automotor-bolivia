"""Catálogo curado de las figuras oficiales del estudio (``reports/figures/``)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from src.domain.entities.figure import FigureSpec

CATEGORY_EDA = "EDA y Diagnóstico"
CATEGORY_MODELING = "Modelado e Interpretabilidad"

_CATALOG: tuple[FigureSpec, ...] = (
    FigureSpec(
        filename="eda_01_evolucion_temporal_eje_troncal.png",
        title="Evolución Temporal: Eje Troncal vs. Resto del País (2003–2024)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Muestra cuántos vehículos circularon cada año separando el Eje Troncal "
            "(Santa Cruz, La Paz y Cochabamba) de los otros seis departamentos."
        ),
        how_to_read=(
            "Si la franja del Eje Troncal es mucho más ancha y empinada que la del resto, significa que "
            "casi 8 de cada 10 autos nuevos siguen concentrándose en esas tres ciudades año tras año."
        ),
        highlight=(
            "El parque creció 5.82× (de 443,888 a 2,583,283 vehículos) manteniendo una concentración "
            "casi constante del Eje Troncal cercana al 79.7%."
        ),
    ),
    FigureSpec(
        filename="eda_02_crecimiento_interanual_quiebres.png",
        title="Crecimiento Interanual Nacional y Quiebres Estructurales (2011 y 2020)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Mide qué porcentaje aumentó el total de vehículos cada año respecto al año inmediato anterior."
        ),
        how_to_read=(
            "Si ves un pico muy alto (como en 2011), significa que hubo una entrada extraordinaria de autos "
            "en un solo año; si la línea baja (como en 2020), significa que entraron menos autos nuevos, "
            "aunque mientras esté por encima de 0% el total acumulado siguió subiendo."
        ),
        highlight=(
            "En 2011 (Ley N° 133 de nacionalización) el crecimiento saltó de 6.11% a 12.67% (+121,756 veh.); "
            "en 2020 (COVID-19) se desaceleró a 4.75%."
        ),
    ),
    FigureSpec(
        filename="eda_03_cagr_departamentos.png",
        title="Tasa de Crecimiento Anual Compuesto (CAGR) por Departamento",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Resume la velocidad promedio anual a la que creció el parque automotor de cada departamento "
            "entre 2003 y 2024."
        ),
        how_to_read=(
            "Si un departamento tiene una barra muy larga (como Pando con 32.5%), no significa que tenga más "
            "autos en total, sino que empezó desde casi cero (28 vehículos en 2003) y se multiplicó muy rápido."
        ),
        highlight=(
            "Pando lidera en ritmo relativo (32.47% por efecto base), seguido de Beni (11.88%) "
            "y Santa Cruz (9.98%); el promedio nacional compuesto es 8.75%."
        ),
    ),
    FigureSpec(
        filename="eda_04_volumen_vs_motorizacion_2024.png",
        title="Escala Absoluta vs. Tasa de Motorización Departamental (2024)",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Compara la cantidad bruta de vehículos (izquierda) frente a cuántos vehículos existen por cada "
            "1,000 habitantes (derecha)."
        ),
        how_to_read=(
            "Si un departamento baja de puesto al pasar del gráfico izquierdo al derecho (como La Paz), "
            "significa que tiene muchos autos en total por su gran población, pero menos autos por persona "
            "que departamentos más pequeños pero con mayor ingreso per cápita (como Tarija)."
        ),
        highlight=(
            "Santa Cruz (256.4) y Cochabamba (252.8) lideran la motorización; Tarija (237.8) y "
            "Oruro (214.6) superan en densidad por habitante a La Paz (192.1)."
        ),
    ),
    FigureSpec(
        filename="eda_05_correlaciones_pearson_spearman.png",
        title="Matrices de Correlación de Pearson y Spearman",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "Mide qué tan conectadas se mueven dos variables entre sí (de -1 a +1)."
        ),
        how_to_read=(
            "Si una casilla se acerca a +1.00 (color intenso), significa que cuando una variable sube la otra "
            "también sube casi al mismo ritmo. Como Población y PIB tienen 0.87 entre sí, meter ambas en un "
            "modelo simple confunde el peso individual de cada una."
        ),
        highlight=(
            "Fuerte colinealidad estructural entre población y PIB (r = 0.87), anticipando "
            "inestabilidad en una regresión lineal ordinaria sin regularización."
        ),
    ),
    FigureSpec(
        filename="eda_06_diagnostico_vif.png",
        title="Diagnóstico Formal de Multicolinealidad mediante VIF",
        category="EDA y Diagnóstico",
        phase="Fase 2 — EDA",
        description=(
            "El VIF (Factor de Inflación de la Varianza) detecta si las variables explicativas repiten "
            "información entre ellas."
        ),
        how_to_read=(
            "En estadística, si el VIF supera 10 se considera alerta roja de redundancia. Ver barras que "
            "pasan de 23 o llegan a 194 significa que es indispensable usar modelos regularizados (Ridge o Lasso) "
            "para estabilizar las estimaciones."
        ),
        highlight=(
            "El VIF alcanza 23.94 en predictores macro y 194.69 con efectos fijos (población), "
            "justificando formalmente la regularización Ridge y Lasso."
        ),
    ),
    FigureSpec(
        filename="mod_01_ols_diagnostico_residuos_expA.png",
        title="Diagnóstico de Supuestos OLS y Transformación Logarítmica (Experimento A)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Comprueba si los errores del modelo lineal básico siguen una distribución equilibrada en escala "
            "normal frente a escala logarítmica."
        ),
        how_to_read=(
            "En los gráficos Q-Q, si los puntos se despegan mucho de la línea diagonal significa que los errores "
            "están deformados. Como en escala logarítmica se desvían aún más, significa que transformar a logaritmo "
            "empeora el pronóstico y exagera los valores grandes al volver a unidades reales."
        ),
        highlight=(
            "La transformación logarítmica empeora la normalidad (W = 0.832 vs. 0.928 en nivel) "
            "y dispara el error fuera de muestra (MAPE > 93%), por lo que fue descartada."
        ),
    ),
    FigureSpec(
        filename="mod_02_comparativa_modelos_expA_expB.png",
        title="Comparativa de Modelos en Prueba (2021–2024): Experimentos A y B",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Compara qué porcentaje se equivoca cada modelo (MAPE %) al predecir los años 2021–2024 que nunca "
            "vio durante su entrenamiento."
        ),
        how_to_read=(
            "Aquí menos es mejor: cuanto más corta es la barra de MAPE (%), más preciso es el modelo. "
            "Si comparas A contra B, verás que conocer cuántos autos había el año anterior (Experimento B) "
            "reduce el error de ~10.8% a solo 2.5%."
        ),
        highlight=(
            "En el Experimento A (estructural) lidera XGBoost (MAPE 10.75%); en el Experimento B "
            "(predictivo con año previo) lideran Lasso (MAPE 2.51%) y Ridge (MAPE 3.31%, mejor MAE/RMSE)."
        ),
    ),
    FigureSpec(
        filename="mod_03_real_vs_predicho_expA.png",
        title="Real frente a Predicho en Prueba 2021–2024 (Experimento A — Estructural)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Compara el número real de vehículos contra lo que estimó el modelo usando solo población, PIB y año."
        ),
        how_to_read=(
            "La diagonal punteada es el acierto exacto. Si los puntos caen cerca de esa línea, significa que "
            "la población y el PIB por sí solos explican bien el tamaño del parque; si se alejan abajo o arriba, "
            "el modelo subestimó o sobreestimó ese año."
        ),
        highlight=(
            "Los modelos regularizados y árboles reducen drásticamente el error porcentual "
            "frente a la regresión lineal ordinaria (27.25%) en departamentos de distinta escala."
        ),
    ),
    FigureSpec(
        filename="mod_04_real_vs_predicho_expB.png",
        title="Real frente a Predicho en Prueba 2021–2024 (Experimento B — Predictivo a 1 Año)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Muestra la precisión al proyectar un año hacia adelante apoyándose en el parque del año previo."
        ),
        how_to_read=(
            "En Lasso y Ridge los puntos quedan prácticamente pegados a la diagonal (acierto casi exacto). "
            "En cambio, si miras XGBoost en valores altos (Santa Cruz), los puntos se quedan planos debajo de la "
            "línea: eso significa que los árboles no pueden proyectar cifras mayores al récord visto hasta 2020."
        ),
        highlight=(
            "Lasso y Ridge extrapolan limpiamente la tendencia creciente (R² = 1.000), mientras "
            "Bosque Aleatorio y XGBoost quedan acotados por el techo observado en 2020."
        ),
    ),
    FigureSpec(
        filename="mod_05_residuos_vs_predichos_mejores.png",
        title="Residuos frente a Predichos de los Mejores Modelos (Prueba 2021–2024)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Grafica el error en unidades de vehículos (residuo) según el tamaño estimado del departamento."
        ),
        how_to_read=(
            "La línea horizontal en 0 significa cero error. Si los puntos se reparten cerca del 0 sin formar "
            "un embudo gigante ni curvarse hacia un solo lado, significa que el modelo es confiable tanto en "
            "departamentos pequeños como en grandes."
        ),
        highlight=(
            "En el Experimento B los residuos se estrechan drásticamente en todo el rango "
            "de escala departamental (de Pando a Santa Cruz)."
        ),
    ),
    FigureSpec(
        filename="mod_06_error_por_departamento.png",
        title="Desglose de Error (MAE y MAPE %) por Departamento (2021–2024)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Muestra en qué departamentos acierta más o se equivoca más el mejor modelo predictivo."
        ),
        how_to_read=(
            "Si miras el MAE (en vehículos), Santa Cruz parece tener más error solo porque mueve casi un millón "
            "de autos; por eso debes mirar el MAPE (%): si es menor a 5%, significa que proporcionalmente el "
            "modelo es muy exacto en todos los departamentos."
        ),
        highlight=(
            "Con Lasso (Experimento B), el MAPE es menor a 5.5% en los 9 departamentos: desde 0.42% "
            "en Santa Cruz y 0.47% en Tarija hasta 5.45% en Beni."
        ),
    ),
    FigureSpec(
        filename="mod_07_coeficientes_estandarizados.png",
        title="Interpretabilidad Lineal: Coeficientes Estandarizados (Ridge y Lasso)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Pone todas las variables en la misma escala para ver cuál pesa más en la ecuación lineal."
        ),
        how_to_read=(
            "Si la barra apunta a la derecha (positiva), significa que al subir esa variable aumenta el número "
            "de vehículos; si una variable aparece en 0 en Lasso, significa que el modelo la descartó "
            "automáticamente por aportar información redundante."
        ),
        highlight=(
            "Confirma el protagonismo del PIB, la población y la tendencia temporal, además "
            "de la selección parsimoniosa de variables realizada por Lasso."
        ),
    ),
    FigureSpec(
        filename="mod_08_shap_summary_expA_expB.png",
        title="Interpretabilidad No Lineal: Valores SHAP (XGBoost, Experimentos A y B)",
        category="Modelado e Interpretabilidad",
        phase="Fase 3 — Modelado",
        description=(
            "Desglosa cuántos vehículos suma o resta cada factor en las decisiones internas de XGBoost."
        ),
        how_to_read=(
            "Las variables de más arriba son las más importantes. En los puntos de colores: si los puntos rojos "
            "(valores altos de PIB o población) están hacia la derecha, significa que tener mayor PIB o mayor "
            "población empuja fuertemente hacia arriba la cantidad estimada de vehículos."
        ),
        highlight=(
            "En el Experimento A lideran el PIB departamental (|SHAP| medio = 76,063 veh.) y la "
            "población (54,447 veh.), seguidos de la tendencia temporal anual (18,068 veh.)."
        ),
    ),
)


class FigureCatalogService:
    """Expone el catálogo de figuras resolviendo su ubicación física en disco."""

    def __init__(self, figures_dir: Path) -> None:
        self._figures_dir = figures_dir

    def all(self) -> list[FigureSpec]:
        return [replace(spec, path=self._figures_dir / spec.filename) for spec in _CATALOG]

    def available(self) -> list[FigureSpec]:
        """Figuras cuya imagen existe físicamente."""
        return [spec for spec in self.all() if spec.path is not None and spec.path.exists()]

    @staticmethod
    def filter(figures: list[FigureSpec], *, category: str | None = None, query: str = "") -> list[FigureSpec]:
        selected = [f for f in figures if category is None or f.category == category]
        return [f for f in selected if f.matches(query)]
