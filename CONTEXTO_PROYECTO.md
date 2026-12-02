# Contexto Técnico y Proceso del Proyecto: Parque Automotor de Bolivia (2003–2024)

Documento de referencia rápida que resume el entorno de ejecución, las dependencias verificadas, la arquitectura y el flujo completo de trabajo (CRISP-DM) aplicado desde los datos crudos hasta el dashboard interactivo en Streamlit.

---

## 1. Entorno de Ejecución y Dependencias

* **Versión de Python utilizada:** **Python 3.13.1** (`MSC v.1942 64 bit (AMD64)` en Windows, dentro del entorno virtual `.venv`).
* **Compatibilidad mínima recomendada:** Python 3.10+.
* **Semilla de reproducibilidad:** `RANDOM_STATE = 42`.

### Librerías utilizadas y verificación frente a `requirements.txt`

Todas las dependencias directas importadas en `src/`, `notebooks/` y `dashboard/` están declaradas en `requirements.txt`:

| Librería (`requirements.txt`) | Versión verificada en `.venv` | Uso principal en el proyecto |
| :--- | :---: | :--- |
| `pandas` | `3.1.2` | ETL, manipulación del panel y agregaciones |
| `numpy` | `2.5.5` | Cálculo numérico, métricas y transformaciones |
| `openpyxl` | `3.1.5` | Lectura de archivos Excel originales del INE y CEPALSTAT |
| `joblib` | `1.6.0` | Persistencia en disco del caché de modelos del dashboard |
| `matplotlib` | `3.11.2` | Generación y exportación de gráficos estáticos a 300 DPI |
| `seaborn` | `0.13.2` | Visualizaciones estadísticas y mapas de calor |
| `plotly` | `7.2.0` | Gráficos interactivos del dashboard Streamlit |
| `scipy` | `1.18.1` | Pruebas estadísticas (test de normalidad Shapiro-Wilk) |
| `scikit-learn` | `1.9.1` | Pipelines sin fuga, escalado, codificación, OLS/Ridge/Lasso/RF y CV |
| `statsmodels` | `0.15.0` | Diagnóstico econométrico de multicolinealidad (VIF) |
| `xgboost` | `3.4.1` | Modelo de gradient boosting sobre datos de panel |
| `shap` | `0.54.1` | Interpretabilidad global y dirección de impacto en XGBoost |
| `streamlit` | `1.67.0` | Aplicación web del dashboard analítico y galería de gráficos |
| `jupyter` / `nbconvert` / `ipykernel` | `7.4.0` (`ipykernel`) | Desarrollo y ejecución de los notebooks de EDA y modelado |

---

## 2. Estructura del Repositorio

```text
parque-automotor-bolivia/
├── data/
│   ├── raw/                              # Excel oficiales INE / CEPALSTAT (inmutables)
│   │   ├── ine_parque_automotor.xlsx
│   │   ├── ine_poblacion_depto.xlsx
│   │   └── cepalstat_pib_depto.xlsx
│   └── processed/                        # Panel consolidado y validado por código
│       └── panel_parque_automotor.csv
├── src/
│   ├── __init__.py
│   ├── inspect_raw.py                    # Fase 0: auditoría de hojas, encabezados y unidades
│   ├── etl.py                            # Fase 1: limpieza, merge, features y pruebas assert
│   └── modeling.py                       # Fase 3: split temporal, PanelTimeSeriesSplit y modelos
├── notebooks/
│   ├── 01_eda_parque_automotor.ipynb     # Fase 2: EDA, CAGR, quiebres, correlaciones y VIF
│   └── 02_modelado_regresion.ipynb       # Fase 3: Experimentos A/B, residuos y SHAP
├── reports/
│   └── figures/                          # 14 gráficos oficiales exportados en PNG a 300 DPI
├── dashboard/
│   ├── __init__.py
│   ├── data_loader.py                    # Carga cacheada, indicadores, modelos y catálogo de figuras
│   ├── app.py                            # Fase 4: dashboard interactivo en Streamlit (5 pestañas)
│   └── cache/
│       └── modeling_benchmarks.joblib    # Caché persistente de modelos entrenados (638.7 KB)
├── .streamlit/
│   └── config.toml                       # Configuración de tema visual y servidor Streamlit
├── requirements.txt                      # Dependencias completas del proyecto
├── README.md                             # Documentación principal del repositorio
└── CONTEXTO_PROYECTO.md                  # Este documento de contexto y trazabilidad
```

---

## 3. Proceso Completo del Proyecto (Paso a Paso)

### Fase 0 — Auditoría de Fuentes Crudas (`src/inspect_raw.py`)
1. Se inspeccionaron las hojas, encabezados y unidades reales antes de escribir código de transformación:
   * `ine_parque_automotor.xlsx` (hoja `PA_dep_serv`, 2003–2025): totales departamentales y fila `TOTAL` nacional (excluyendo subtipos de servicio para evitar duplicación).
   * `ine_poblacion_depto.xlsx` (hoja `Hoja1`, 2000–2025): población departamental proyectada (habitantes).
   * `cepalstat_pib_depto.xlsx` (hoja `datos`, 2000–2024): PIB departamental expresado en **miles de USD corrientes**.
2. Se documentaron peculiaridades reales (celdas combinadas, superíndices Unicode como `Pando ⁽²⁾`, etiquetas de años preliminares y notas al pie).

### Fase 1 — Pipeline ETL y Validación Automática (`src/etl.py`)
1. Normalización estricta a los **9 departamentos oficiales** con tildes y extracción de años de 4 dígitos mediante regex.
2. Cruce exacto (*inner join*) en la intersección **2003–2024**: **198 observaciones** (22 años × 9 departamentos).
3. Ingeniería de variables:
   * `tasa_motorizacion = (vehiculos / poblacion) * 1000`
   * `vehiculos_lag1` (`shift(1)` agrupado por departamento)
   * `pib_per_capita_usd = (pib_miles_usd * 1000) / poblacion`
   * Dummies estructurales: `evento_nacionalizacion_2011`, `evento_pandemia_2020` y `es_eje_troncal`.
4. Validación automática con `assert`: 9 departamentos exactos, sin duplicados, sin nulos en variables base, exactamente 9 nulos en `vehiculos_lag1` (año 2003) y **conciliación exacta de 0.0 vehículos de diferencia** entre la suma departamental y la fila `TOTAL` del Excel en los 22 años.
5. Exportación de `data/processed/panel_parque_automotor.csv`.

### Fase 2 — Análisis Exploratorio y Diagnóstico Econométrico (`notebooks/01_eda_parque_automotor.ipynb`)
1. **Expansión y concentración:** el parque creció **5.82×** (443,888 → 2,583,283 vehículos; CAGR nacional **8.75%**). El Eje Troncal mantuvo ~**79.7%** del parque nacional, con Santa Cruz (937,799 veh.) superando a La Paz (579,504 veh.).
2. **Escala vs. motorización (2024):** Santa Cruz (256.4 veh./1,000 hab.) y Cochabamba (252.8) lideran la densidad, seguidos por Tarija (237.8, #1 en PIB per cápita con \$4,535 USD/hab.) y Oruro (214.6), ambos por encima de La Paz (192.1).
3. **Quiebres históricos:** salto interanual en **2011 (+12.67%, +121,756 veh.)** por la Ley N° 133 de nacionalización vehicular y desaceleración en **2020 (+4.75%)** por la pandemia COVID-19.
4. **Multicolinealidad:** correlación fuerte entre población y PIB ($r = 0.87$) y **VIF máximo de 23.94** en predictores macro (y **194.69** con efectos fijos departamentales), justificando formalmente la regularización Ridge/Lasso.
5. Exportación de 6 gráficos en 300 DPI (`eda_01` a `eda_06`) en `reports/figures/`.

### Fase 3 — Modelado, Validación Temporal e Interpretabilidad (`src/modeling.py` y `notebooks/02_modelado_regresion.ipynb`)
1. **Cero fuga de datos (*data leakage*):** división temporal estricta (Train hasta **2020** vs. Test **2021–2024**, 36 observaciones), preprocesamiento (`StandardScaler` + `OneHotEncoder`) encapsulado en `Pipeline` / `ColumnTransformer` y validación cruzada `PanelTimeSeriesSplit` por años completos optimizando `MAPE (%)`.
2. **Doble experimento con 7 modelos** (`OLS`, `OLS Log`, `Ridge`, `Ridge Log`, `Lasso`, `RandomForest`, `XGBoost`):
   * **Experimento A (Estructural, sin lag):** ganador en MAPE = **XGBoost (10.75%)**, seguido de Lasso (16.10%), RandomForest (18.86%) y Ridge (20.93%), todos superando a OLS (27.25%).
   * **Experimento B (Predictivo a 1 año, con `vehiculos_lag1`):** ganador en MAPE = **Lasso (2.51%)** y mejor MAE/RMSE = **Ridge (MAE 2,671; RMSE 3,431; MAPE 3.31%)**, superando a OLS (4.27%), XGBoost (5.60%) y RandomForest (9.23%, limitados para extrapolar más allá del máximo de 2020).
   * **Transformación logarítmica descartada:** empeora la normalidad de residuos (Shapiro-Wilk $W=0.832$ vs. $0.928$) y dispara el MAPE fuera de muestra (> 93%).
3. **Interpretabilidad:** coeficientes estandarizados (Ridge/Lasso) y valores **SHAP** (XGBoost) confirman el liderazgo de `pib_miles_usd` (|SHAP| medio = 76,063 veh.) y `poblacion` (54,447 veh.), seguidos de `anio` (18,068 veh.).
4. Exportación de 8 gráficos en 300 DPI (`mod_01` a `mod_08`) en `reports/figures/`.

### Fase 4 — Dashboard Interactivo en Streamlit (`dashboard/` y `.streamlit/`)
1. **Arquitectura y estética editorial:** separación de lógica/datos (`dashboard/data_loader.py`) e interfaz (`dashboard/app.py`), usando la API vigente de Streamlit 1.67 (`width="stretch"`), paleta editorial cálida (marfil `#F5F2EB`, verde petróleo `#114B47` y terracota `#C2572D`), tipografía `DM Serif Display` + `Plus Jakarta Sans`, interfaz 100% en español y eliminación de controles genéricos (`Deploy`, menú técnico, franja superior y pie de Streamlit mediante `toolbarMode = "minimal"` en `.streamlit/config.toml` y CSS).
2. **Secciones implementadas:**
   * Barra lateral con filtros globales por bloque regional, departamentos, rango de años y descarga del CSV.
   * Franja superior con 5 KPIs dinámicos.
   * **5 pestañas:** (1) *Resumen y Evolución*, (2) *Análisis Departamental*, (3) *Modelado y Simulador 2025*, (4) *Galería de Gráficos (14 figuras oficiales en 300 DPI con buscador, filtro por fase y descarga PNG)* y (5) *Datos y Metodología*.
3. **Optimización de rendimiento:** al entrenar los 7 modelos × 2 experimentos en vivo, la carga inicial tardaba `102.20s`. Se incorporó persistencia con `joblib` (`dashboard/cache/modeling_benchmarks.joblib`, invalidado automáticamente si cambia la fecha de modificación del CSV), reduciendo el arranque completo a **`5.83s`** y dejando las interacciones en sub-segundos.
4. **Verificación automatizada:** pruebas integrales con `streamlit.testing.v1.AppTest` sobre carga inicial, filtros regionales, galería de 14 figuras y cambio entre Experimentos A y B completadas con **0 excepciones**.

---

## 4. Comandos Rápidos para Reproducir Todo

```powershell
# 1. Activar entorno virtual (Python 3.13.1) e instalar dependencias
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Auditar fuentes crudas y regenerar el panel limpio validado
python src/inspect_raw.py
python src/etl.py

# 3. Ejecutar el dashboard interactivo de Streamlit
streamlit run dashboard/app.py
```

---

## 5. Reglas de Continuidad para Futuros Cambios

* **No modificar `data/raw/`:** tratar los archivos originales del INE y CEPALSTAT como fuente inmutable.
* **Respetar el orden temporal:** nunca usar particiones aleatorias (`train_test_split`) ni ajustar transformadores fuera del `Pipeline` de entrenamiento.
* **Sincronización del caché del dashboard:** si se actualiza `data/processed/panel_parque_automotor.csv`, `dashboard/data_loader.py` detecta el cambio de `mtime` y recalcula automáticamente `dashboard/cache/modeling_benchmarks.joblib`.
* **Mantener el idioma español técnico** en código visible, gráficos, notebooks y documentación.
