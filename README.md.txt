# Análisis y Modelado del Crecimiento del Parque Automotor en Bolivia (2003–2024)

Proyecto de ciencia de datos enfocado en modelar, explicar y proyectar la evolución del parque automotor en los nueve departamentos de Bolivia mediante un enfoque de datos de panel y validación temporal estricta, integrando registros oficiales del Instituto Nacional de Estadística (INE) y CEPALSTAT.

---

## Planteamiento del Problema

El crecimiento sostenido del parque automotor en Bolivia —especialmente concentrado en el eje troncal (Santa Cruz, La Paz y Cochabamba)— ejerce una presión constante sobre la infraestructura vial y la movilidad urbana. Analizar la cantidad total de vehículos de forma aislada impide medir cuánto influyen realmente la población o la economía en esta tendencia y dificulta comparar regiones con escalas demográficas muy distintas.

### Objetivos
1. Explicar el impacto del crecimiento poblacional, el desempeño económico departamental y eventos históricos excepcionales (nacionalización vehicular de 2011 y pandemia de 2020) sobre la motorización por departamento.
2. Predecir la evolución a corto plazo del parque automotor comparando modelos de regresión lineal regularizada y algoritmos basados en árboles bajo validación temporal sin fuga de datos (data leakage).

---

## Fuentes de Datos

 Archivo en `dataraw`  Fuente y Cuadro Estadístico  Rol en el Modelo 
 ---  ---  --- 
 `ine_parque_automotor.xlsx`  INE Bolivia Parque automotor, según departamento  Variable objetivo ($Y$ total de vehículos y tasa de motorización) 
 `ine_poblacion_depto.xlsx`  INE Bolivia Población total proyectada, por año calendario, según departamento  Variable predictora ($X_1$) y denominador de tasa por 1.000 hab. 
 `cepalstat_pib_depto.xlsx`  CEPALSTAT (base INE) PIB departamental a precios corrientes en dólares (2000–2024)  Variable predictora ($X_2$ actividad económica departamental) 

---

## Metodología (CRISP-DM)

1. Comprensión del Negocio Definición de hipótesis sobre saturación vial, tasa de motorización y choques exógenos (2011 y 2020).
2. Comprensión de los Datos Auditoría automatizada (`srcinspect_raw.py`) de hojas, encabezados, unidades y rango común de años en los archivos crudos.
3. Preparación de los Datos (ETL) Pipeline reproducible (`srcetl.py`) que normaliza los 9 departamentos, transforma a formato tidy, une las fuentes y genera variables derivadas (`tasa_motorizacion`, `vehiculos_lag1`, `pib_per_capita` y variables dummy de eventos).
4. Análisis Exploratorio (EDA) Cálculo de CAGR por departamento, participación del eje troncal, matrices de correlación (PearsonSpearman) y diagnóstico de multicolinealidad mediante VIF.
5. Modelado Split temporal estricto (entrenamiento histórico vs. prueba reciente) con doble experimento
    Experimento A (Explicativo  Estructural) Sin rezago (`lag`), para aislar el peso de población, PIB y eventos históricos.
    Experimento B (Predictivo a 1 año) Con `vehiculos_lag1`, orientado a maximizar la precisión de proyección.
    Modelos comparados OLS, Ridge, Lasso, Random Forest y XGBoost.
6. Evaluación e Interpretabilidad Evaluación multimétrica ($R^2$ Ajustado, MAE, RMSE y MAPE), desglose de error por departamento, análisis de residuos, coeficientes estandarizados y SHAP values.

---

## Estructura del Repositorio

```text
parque-automotor-bolivia
├── data
│   ├── raw                        # Archivos originales INE  CEPALSTAT (intocables)
│   │   ├── ine_parque_automotor.xlsx
│   │   ├── ine_poblacion_depto.xlsx
│   │   └── cepalstat_pib_depto.xlsx
│   └── processed                  # Dataset limpio en formato panel
│       └── panel_parque_automotor.csv
├── notebooks
│   ├── 01_eda_parque_automotor.ipynb
│   └── 02_modelado_regresion.ipynb
├── src
│   ├── __init__.py
│   ├── inspect_raw.py              # Auditoría previa de archivos crudos
│   ├── etl.py                      # Pipeline de limpieza y cruce de datos
│   └── modeling.py                 # Funciones de split temporal, pipelines y métricas
├── reports
│   └── figures                    # Gráficos exportados a 300 DPI
├── GEMINI.md                       # Contexto y reglas técnicas para el agente
├── requirements.txt                # Dependencias del entorno Python
└── README.md
```

---

## Instalación y Uso

### 1. Crear entorno e instalar dependencias
```bash
python -m venv .venv
.venvScriptsactivate          # En LinuxmacOS source .venvbinactivate
pip install -r requirements.txt
```

### 2. Inspeccionar y procesar los datos
Coloca los tres archivos descargados dentro de `dataraw` y ejecuta
```bash
python srcinspect_raw.py
python srcetl.py
```

### 3. Ejecutar los notebooks
Abre y ejecuta en orden
1. `notebooks01_eda_parque_automotor.ipynb`
2. `notebooks02_modelado_regresion.ipynb`

---

## Resultados Principales

 Sección completada automáticamente al finalizar la Fase 4 con los hallazgos reales del EDA, el diagnóstico VIF y la tabla comparativa final de modelos.

---

## Stack Tecnológico

 Lenguaje Python 3.10+
 Datos `pandas`, `numpy`, `openpyxl`
 Visualización `matplotlib`, `seaborn`
 Estadística y Machine Learning `scikit-learn`, `statsmodels`, `xgboost`, `shap`