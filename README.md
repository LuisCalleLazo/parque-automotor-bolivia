# Análisis y Modelado del Crecimiento del Parque Automotor en Bolivia (2003–2024)

Proyecto de Ciencia de Datos enfocado en explicar y proyectar la evolución del parque automotor en los nueve departamentos de Bolivia mediante un enfoque de **datos de panel**, validación temporal estricta sin fuga de datos (*data leakage*) e interpretabilidad de modelos, integrando registros oficiales del Instituto Nacional de Estadística (**INE**) y **CEPALSTAT**.

---

## Planteamiento del Problema

El crecimiento sostenido del parque automotor en Bolivia —altamente concentrado en el eje troncal (Santa Cruz, La Paz y Cochabamba)— ejerce una presión creciente sobre la infraestructura vial y la movilidad urbana. Analizar las cifras totales de forma aislada impide aislar cuánto influyen realmente la población y el desempeño económico, y oculta fuertes contrastes de escala entre departamentos grandes y pequeños.

### Pregunta de Investigación e Hipótesis
* **Pregunta:** ¿En qué medida el crecimiento poblacional, el desempeño económico departamental y los eventos históricos excepcionales explican la evolución del parque automotor en los nueve departamentos de Bolivia y permiten anticipar su comportamiento a corto plazo?
* **Hipótesis inicial:** El crecimiento vehicular responde directamente al aumento poblacional y al desempeño económico (PIB), presenta quiebres estructurales en **2011** (nacionalización vehicular, Ley N° 133) y **2020** (pandemia COVID-19), y los modelos regularizados (Ridge/Lasso) y basados en árboles (Random Forest/XGBoost) logran menor error porcentual (**MAPE %**) que OLS al controlar la multicolinealidad.

---

## Fuentes de Datos (`data/raw/`)

| Archivo en `data/raw/` | Fuente y Hoja Auditada | Rango Crudo | Rol y Unidad en el Modelo |
| :--- | :--- | :---: | :--- |
| `ine_parque_automotor.xlsx` | INE Bolivia / RUAT — hoja `PA_dep_serv` | 2003–2025 | Variable objetivo ($Y$: `vehiculos` totales por departamento, sin duplicar subtipos de servicio) |
| `ine_poblacion_depto.xlsx` | INE Bolivia (Rev. 2014) — hoja `Hoja1` | 2000–2025 | Variable predictora ($X_1$: `poblacion` en habitantes) y denominador de `tasa_motorizacion` |
| `cepalstat_pib_depto.xlsx` | CEPALSTAT (base INE) — hoja `datos` | 2000–2024 | Variable predictora ($X_2$: `pib_miles_usd` en **miles de USD corrientes**; `pib_per_capita_usd` en USD/hab.) |

* **Intersección exacta (panel procesado):** **2003–2024** (**22 años × 9 departamentos = 198 observaciones**), con conciliación verificada de diferencia **0.0 vehículos** frente a la fila `TOTAL` nacional del archivo original en todos los años.

---

## Arquitectura (Clean Architecture)

El proyecto separa responsabilidades en capas con dependencias que apuntan **hacia adentro**: la presentación depende de la aplicación, la aplicación del dominio, y la infraestructura implementa los contratos (puertos) definidos por el dominio. La interfaz Streamlit **nunca** se conecta a MongoDB ni contiene lógica estadística.

```text
Presentation (Streamlit, CLI) ──► Application (casos de uso, servicios) ──► Domain (entidades, reglas, contratos)
                                                                              ▲
Infrastructure (MongoDB, Excel, joblib, CSV) ─────── implementa contratos ────┘
src/container.py ── raíz de composición: instancia la infraestructura y la inyecta en los casos de uso
```

```text
parque-automotor-bolivia/
├── src/
│   ├── core/                         # Transversal: configuración (.env), excepciones, constantes, logging
│   │   ├── config.py                 # Settings tipados y validados con pydantic-settings
│   │   ├── constants.py
│   │   ├── exceptions.py
│   │   └── logging.py
│   ├── domain/                       # Sin dependencias de infraestructura
│   │   ├── entities/                 # PanelRecord (clave natural departamento+año), metadatos, figuras, departamentos
│   │   ├── repositories/             # Contratos: PanelRepository, MetadataRepository, PanelDataSource, ...
│   │   ├── services/panel_rules.py   # Variables derivadas, validación de integridad, versión de datos
│   │   └── exceptions/
│   ├── application/
│   │   ├── use_cases/                # InitializeData, SyncPanelData, GetPanelData, GetDatasetStatus
│   │   ├── services/                 # Analítica (KPIs, CAGR), modelado (Exp. A/B, simulador), catálogo de figuras
│   │   └── dto/                      # SyncReport, KpiSummary, ProjectionResult, ...
│   ├── infrastructure/
│   │   ├── database/mongodb/         # Conexión (local, Docker o Atlas)
│   │   ├── database/repositories/    # Repositorios MongoDB (índice único + upserts masivos)
│   │   ├── data_sources/             # Lectura y limpieza de los Excel INE / CEPALSTAT
│   │   └── persistence/              # Caché de modelos (joblib) y exportación CSV
│   ├── presentation/
│   │   ├── dashboard/
│   │   │   ├── pages/                # Una pestaña por módulo (panorama, departamentos, modelado, galería, datos)
│   │   │   ├── components/           # HTML editorial, filtros, KPIs, panel de sincronización
│   │   │   ├── charts/               # Constructores de figuras Plotly + estilo editorial
│   │   │   ├── styles/               # Paleta y hoja de estilos (editorial.css)
│   │   │   └── state.py              # Caché de Streamlit sobre los casos de uso
│   │   ├── streamlit_app.py          # Punto de entrada del dashboard
│   │   └── cli.py                    # init | sync | status | train
│   ├── container.py                  # Inyección de dependencias
│   ├── etl.py                        # (compatibilidad) Excel → CSV procesado sin MongoDB
│   ├── modeling.py                   # (compatibilidad) alias usado por los notebooks
│   └── inspect_raw.py                # Auditoría previa de hojas y encabezados
├── dashboard/app.py                  # (compatibilidad) `streamlit run dashboard/app.py`
├── data/
│   ├── raw/                          # Excel originales INE / CEPALSTAT (intocables)
│   └── processed/                    # CSV regenerado tras cada sincronización (lo usan los notebooks)
├── models/                           # Caché de modelos entrenados (se regenera solo; ignorado por git)
├── notebooks/                        # 01 EDA · 02 Modelado
├── reports/figures/                  # 14 figuras PNG a 300 DPI
├── tests/                            # pytest (MongoDB simulado con mongomock)
├── .streamlit/config.toml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── requirements-dev.txt
```

---

## Persistencia y sincronización con MongoDB

**Primera ejecución** (`InitializeDataUseCase`):
1. Verifica la conexión con MongoDB (`ping`) y crea los índices.
2. Si la colección `MONGO_COLLECTION_DATA` está vacía y `AUTO_SYNC_DATA=true`, lee los Excel originales.
3. Normaliza, deriva variables y **valida** (9 departamentos, sin duplicados, años continuos, valores positivos y conciliación exacta contra la fila `TOTAL` nacional del INE). Si algo falla, no se escribe nada.
4. Persiste los registros y los metadatos de la carga.
5. El dashboard trabaja exclusivamente con los datos almacenados en MongoDB.

**Ejecuciones posteriores:** si la colección ya tiene datos, **no se recarga nada al iniciar**. La sincronización se ejecuta solo bajo demanda (botón *Sincronizar ahora* en el panel lateral, o `python -m src.presentation.cli sync`). El panel lateral avisa cuando los archivos Excel cambiaron desde la última sincronización (comparando huellas SHA-256 de los archivos).

**Estrategia incremental** (`SyncPanelDataUseCase`):

| Concepto | Implementación |
| :--- | :--- |
| Identidad del registro | Clave natural **`(departamento, anio)`** con **índice único compuesto** `uq_departamento_anio`. |
| Detección de cambios | `content_hash` = SHA-256 solo de los **valores** (no de la clave), redondeados a 9 decimales. Se usa para saber *si cambió*, nunca para identificar. |
| Registros nuevos | Clave inexistente → `upsert` con `$setOnInsert: {created_at}`. |
| Registros modificados | Misma clave, distinto `content_hash` → `$set` de los valores y `updated_at`; `created_at` se conserva. |
| Sin cambios | Misma clave y huella → no se envía ninguna escritura. |
| Eficiencia | Una sola consulta con proyección para leer las huellas existentes + un único `bulk_write(ordered=False)` con lo nuevo/modificado. |
| Modo `full` | Igual que `incremental` y, además, elimina las claves que ya no existen en la fuente. |
| Trazabilidad | Colección `MONGO_COLLECTION_METADATA`: versión de datos, huellas de las fuentes, cobertura y las últimas 20 ejecuciones. |

**Caché:** el dashboard consulta un único documento de metadatos (con TTL `CACHE_TTL_SECONDS`) para conocer la versión de datos; la colección completa solo se vuelve a leer cuando esa versión cambia. Los modelos entrenados se guardan en `models/` indexados por una huella de los datos, de modo que solo se reentrenan si los datos cambian.

---

## Configuración (`.env`)

Toda la configuración se lee de variables de entorno (o de un archivo `.env` en la raíz) y se valida con `pydantic-settings` al arrancar; un valor inválido produce un mensaje claro en el dashboard o en la CLI.

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

Variables principales (ver `.env.example` para la lista completa y documentada):

| Variable | Descripción |
| :--- | :--- |
| `MONGO_HOST`, `MONGO_PORT`, `MONGO_DATABASE`, `MONGO_USERNAME`, `MONGO_PASSWORD`, `MONGO_AUTH_SOURCE` | Conexión de la aplicación a MongoDB (en Docker, host `mongodb` y puerto interno `27017`). |
| `MONGO_PUBLISHED_PORT` | Puerto del host publicado para Compass; no cambia el puerto interno usado por la aplicación. |
| `MONGO_URI` | URI completa (p. ej. MongoDB Atlas). Si se define, tiene prioridad. |
| `MONGO_COLLECTION_DATA`, `MONGO_COLLECTION_METADATA` | Colecciones de datos y metadatos. |
| `DATA_SOURCE_PATH` | Carpeta con los Excel originales (por defecto `data/raw/`). |
| `AUTO_SYNC_DATA` | Carga automática **solo** si la base está vacía. |
| `DATA_SYNC_MODE` | `incremental` o `full`. |
| `ENABLE_MANUAL_SYNC` | Muestra el botón de sincronización en el dashboard. |
| `APP_CONTAINER_PORT` / `APP_SERVER_PORT` | Puerto de Streamlit en el contenedor / puerto publicado en el servidor. |
| `LOG_LEVEL`, `DEBUG` | Nivel de logs y trazas detalladas. |

---

## Instalación y Uso

### Opción A — Docker (recomendado para servidores)
```bash
cp .env.example .env              # cambia MONGO_PASSWORD
docker compose up -d --build
```
Abre `http://<servidor>:<APP_SERVER_PORT>`. Compose levanta MongoDB 7 (con volumen persistente `mongo_data`) y el dashboard, que espera a que MongoDB esté sano y hace la carga inicial automáticamente. El caché de modelos se conserva en el volumen `models_cache`. El puerto `MONGO_PUBLISHED_PORT` se publica para Compass; restringe su acceso mediante el firewall del servidor.

**Con MongoDB Atlas:** define `MONGO_URI` en `.env` y levanta solo la aplicación:
```bash
docker compose up -d --build --no-deps app
```

### Opción B — Local
```bash
python -m venv .venv
.venv\Scripts\activate          # En Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # ajusta MONGO_HOST=localhost y credenciales de tu MongoDB
streamlit run src/presentation/streamlit_app.py
```
`streamlit run dashboard/app.py` sigue funcionando como alias.

### Operaciones de datos por línea de comandos
```bash
python -m src.presentation.cli init                 # verifica conexión y carga inicial si la base está vacía
python -m src.presentation.cli sync                 # sincronización incremental (o --mode full)
python -m src.presentation.cli status               # registros, cobertura, última sincronización
python -m src.presentation.cli train                # entrena/reutiliza los modelos de los Experimentos A y B
```
En Docker: `docker compose exec app python -m src.presentation.cli status`.

### Notebooks y ETL reproducible (sin MongoDB)
```bash
python src/inspect_raw.py
python src/etl.py               # regenera data/processed/panel_parque_automotor.csv con las mismas validaciones
```
1. `notebooks/01_eda_parque_automotor.ipynb`
2. `notebooks/02_modelado_regresion.ipynb`

Los notebooks siguen leyendo el CSV procesado y `from src.modeling import ...`; además, cada sincronización regenera ese CSV (`EXPORT_PROCESSED_CSV=true`).

### Pruebas
```bash
pip install -r requirements-dev.txt
pytest -q
```
Cubren configuración, reglas de dominio, sincronización incremental (nuevos / modificados / sin cambios / modo `full`), índice único, metadatos, arranque y una integración completa Excel → MongoDB → DataFrame idéntico al CSV histórico. Usan `mongomock`, por lo que no requieren un servidor MongoDB.

### Contenido del dashboard
Interfaz en tema oscuro con navegación lateral por vistas, barra de filtros horizontal (territorio, departamentos, años y quiebres), descarga de los datos filtrados y botón para restablecer filtros.

* **Panorama:** KPIs dinámicos, evolución histórica por departamento con quiebres estructurales (2011 y 2020), crecimiento interanual y participación del Eje Troncal.
* **Departamentos:** Directorio de los 9 departamentos (vehículos, motorización y crecimiento), ranking CAGR, tasa de motorización, relación PIB per cápita vs. motorización, **matriz de correlación** (Pearson/Spearman; en niveles, dentro de cada departamento o en variaciones anuales, con significancia estadística) y tabla comparativa descargable.
* **Modelos:** Comparativa de los Experimentos A y B (validación temporal sin fuga), Real vs. Predicho, error por departamento, **matriz de confusión** del ritmo de crecimiento (Bajo / Moderado / Alto por terciles, con exactitud, F1 macro, sensibilidad y precisión) tabla de **variables dependiente (Y) e independientes (X)** de cada modelo con sus ecuaciones, y simulador de proyección al año siguiente: pronóstico central por inercia (Lasso) ajustado por PIB y población con un **modelo de elasticidades** de panel, ln(motorización) = α_i + β·ln(PIB per cápita), con β ≈ 1.16 (IC 95%: 0.58–1.74) y gráfico de sensibilidad.
* **Galería (14 figuras a 300 DPI):** Búsqueda, filtrado por fase (EDA vs. Modelado) y descarga directa.
* **Datos:** Explorador del panel, diccionario de variables, trazabilidad de fuentes e historial de sincronizaciones.
* **Explicaciones dinámicas:** bajo cada gráfico, un panel *«Lo que muestran los datos»* recalcula los hallazgos (líderes, saltos, sesgos, relaciones) con los filtros activos, junto a una guía plegable *«Cómo leer este gráfico»*.
* **Gestión de datos (panel lateral):** Estado de MongoDB, aviso de fuentes modificadas y sincronización manual.

---

## Resultados Principales

### 1. Hallazgos Clave del Análisis Exploratorio (EDA, 2003–2024)
* **Expansión nacional:** El parque automotor boliviano creció **5.82 veces** entre 2003 y 2024 (de **443,888** a **2,583,283** vehículos), con una **CAGR nacional de 8.75% anual** en vehículos y **7.09% anual** en tasa de motorización (alcanzando **210.2 vehículos por cada 1.000 habitantes** en 2024).
* **Concentración persistente del Eje Troncal:** Santa Cruz, La Paz y Cochabamba mantuvieron casi constante su peso sobre el parque nacional (**79.68%** en 2003 vs. **79.72%** en 2024), con **Santa Cruz (937,799 vehículos)** desplazando a **La Paz (579,504)** como el mayor parque del país.
* **Top departamentos en CAGR (2003–2024):**
  1. **Pando: 32.47%** (28 → 10,271 veh.; explicado por una base inicial diminuta bajo régimen de zona franca en Cobija y las regularizaciones de 2011 y Ley Municipal N° 10/2022).
  2. **Beni: 11.88%** (5,350 → 56,552 veh.).
  3. **Santa Cruz: 9.98%** (127,211 → 937,799 veh.).
  4. **Tarija: 8.81%** | **Cochabamba: 8.61%** (La Paz registró la menor CAGR con **7.34%**).
* **Escala absoluta vs. Tasa de motorización (2024):** **Santa Cruz (256.4 veh./1.000 hab.)** y **Cochabamba (252.8)** lideran la densidad vehicular, pero **Tarija (237.8, #1 en PIB per cápita con \$4,535 USD/hab.)** y **Oruro (214.6)** superan a **La Paz (192.1, 5.º puesto)**; cierran **Beni (112.2)**, **Potosí (95.5)** y **Pando (58.6)**.
* **Quiebres históricos verificados:** En **2011** (nacionalización vehicular), el crecimiento interanual nacional se duplicó de **6.11% (2010)** a **12.67% (2011)** (+121,756 vehículos netos en un año). En **2020** (pandemia COVID-19), la expansión del stock acumulado se desaceleró a **4.75%** (mínimo de la década hasta entonces) antes de repuntar a **5.57% en 2021**.
* **Diagnóstico de multicolinealidad (VIF):** La fuerte correlación entre `poblacion` y `pib_miles_usd` ($r = 0.87$) produce un **VIF máximo de 23.94** en predictores macro-estructurales (`poblacion`: 23.94; `pib_miles_usd`: 12.14; `es_eje_troncal`: 9.62) y se eleva hasta **VIF = 194.69** (`poblacion`) al incluir efectos fijos departamentales (matriz del Experimento A), justificando formalmente la regularización.

---

### 2. Desempeño Comparativo de Modelos (Validación Temporal Estricta: Test 2021–2024)

#### Experimento A — Enfoque Explicativo / Estructural (sin `vehiculos_lag1`, Train 2003–2020 / Test 2021–2024)

| Modelo | CV MAPE (%) | Train $R^2$ | Test $R^2$ | Test $R^2$ Adj. | Test MAE (veh.) | Test RMSE (veh.) | **Test MAPE (%)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **XGBoost** *(ganador MAPE)* | **10.07%** | 1.000 | 0.952 | 0.920 | 33,271 | 61,422 | **10.75%** |
| **Lasso** (`alpha=500`) | 20.94% | 0.975 | 0.935 | 0.892 | 42,717 | 71,421 | **16.10%** |
| **RandomForest** | 13.42% | 0.995 | 0.922 | 0.870 | 45,200 | 78,393 | **18.86%** |
| **Ridge** (`alpha=0.1`) | 37.60% | 0.987 | 0.966 | 0.943 | 33,535 | 52,097 | **20.93%** |
| **OLS** | 45.31% | 0.992 | **0.985** | **0.975** | **25,854** | **34,858** | 27.25% |
| Ridge (Log-Target) | 50.34% | 0.828 | -3.229 | -6.049 | 323,299 | 576,870 | 93.16% |
| OLS (Log-Target) | 63.86% | 0.924 | -0.694 | -1.695 | 270,645 | 365,128 | 147.83% |

#### Experimento B — Enfoque Predictivo a 1 Año (con `vehiculos_lag1`, Train 2004–2020 / Test 2021–2024)

| Modelo | CV MAPE (%) | Train $R^2$ | Test $R^2$ | Test $R^2$ Adj. | Test MAE (veh.) | Test RMSE (veh.) | **Test MAPE (%)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Lasso** (`alpha=500`) *(ganador MAPE)* | **3.71%** | 0.999 | **1.000** | 0.999 | 3,991 | 5,634 | **2.51%** |
| **Ridge** (`alpha=0.01`) *(mejor MAE/RMSE)* | 3.97% | 0.999 | **1.000** | **1.000** | **2,671** | **3,431** | **3.31%** |
| **OLS** | 6.60% | 0.999 | 1.000 | 1.000 | 2,700 | 3,490 | 4.27% |
| **XGBoost** | 6.84% | 1.000 | 0.959 | 0.928 | 24,785 | 56,953 | 5.60% |
| **RandomForest** | 7.43% | 0.998 | 0.936 | 0.888 | 28,855 | 70,990 | 9.23% |
| Ridge (Log-Target) | 47.38% | 0.973 | 0.476 | 0.083 | 172,135 | 203,071 | 113.26% |
| OLS (Log-Target) | 60.70% | 0.929 | 0.632 | 0.387 | 145,213 | 170,116 | 122.09% |

* **Desglose departamental del mejor modelo predictivo (`Lasso`, Experimento B):** Error porcentual inferior al **5.5%** en los 9 departamentos durante 2021–2024 —liderado por **Santa Cruz (0.42%)**, **Tarija (0.47%)**, **Cochabamba (1.19%)**, **Oruro (2.20%)**, **La Paz (2.38%)** y **Pando (2.83%)**, con máximo en **Beni (5.45%)**.

---

### 3. Validación y Matices respecto a la Hipótesis Inicial
1. **Confirmado — Determinantes demográficos y económicos:** Tanto los coeficientes estandarizados (Ridge/Lasso) como los valores **SHAP** de `XGBoost` confirman que **`pib_miles_usd`** (|SHAP| medio = 76,063 veh.) y **`poblacion`** (|SHAP| medio = 54,447 veh.), seguidos de la tendencia temporal (`anio`, 18,068 veh.), explican la evolución estructural del parque automotor.
2. **Confirmado — Superioridad sobre OLS en MAPE (%) bajo multicolinealidad:**
   * En el **Experimento A**, los cuatro modelos alternativos (`XGBoost` 10.75%, `Lasso` 16.10%, `RandomForest` 18.86%, `Ridge` 20.93%) superan claramente a `OLS` (27.25%).
   * En el **Experimento B**, los modelos lineales regularizados `Lasso` (**2.51%**) y `Ridge` (**3.31%**, además menor MAE/RMSE) superan a `OLS` (**4.27%**).
3. **Matiz importante — Límite de extrapolación en árboles y transformación logarítmica:**
   * En el Experimento B, **Random Forest y XGBoost no superan a los modelos lineales regularizados** porque los ensambles de árboles son constantes por tramos y no extrapolan tendencias crecientes más allá del máximo observado en Train (`2020`).
   * La transformación logarítmica (`Log-Target`) fue evaluada formalmente y **descartada** porque empeora la normalidad de residuos (Shapiro-Wilk $W=0.832$ vs. $W=0.928$ en nivel) y genera proyecciones exponenciales explosivas fuera de muestra (MAPE > 93%).
   * Los quiebres de **2011** y **2020** son claramente visibles en la tasa de variación interanual (+12.67% y +4.75%), aunque en regresiones sobre el **stock acumulado** su efecto puntual en dummy es moderado porque el salto de 2011 se incorpora de manera permanente al nivel base y el choque de 2020 se canaliza parcialmente vía contracción del PIB.

---

## Stack Tecnológico
* **Lenguaje:** Python 3.13.1
* **Datos:** `pandas`, `numpy`, `openpyxl`
* **Persistencia y configuración:** MongoDB 7 (`pymongo`), `pydantic-settings` (variables de entorno / `.env`)
* **Visualización y Dashboard:** `matplotlib`, `seaborn` (exportación a 300 DPI), `plotly`, `streamlit`
* **Econometría y Machine Learning:** `scikit-learn`, `statsmodels`, `xgboost`, `shap`
* **Despliegue y calidad:** Docker / Docker Compose, `pytest`, `mongomock`
