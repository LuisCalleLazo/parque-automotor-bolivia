# syntax=docker/dockerfile:1
# -----------------------------------------------------------------------------
#  Dashboard Parque Automotor de Bolivia — imagen de producción
# -----------------------------------------------------------------------------
FROM python:3.13.1-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    APP_CONTAINER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# libgomp1: runtime OpenMP requerido por XGBoost y scikit-learn.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN useradd --create-home --uid 1000 appuser

# Dependencias primero para aprovechar la caché de capas.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=appuser:appuser . .
RUN mkdir -p models data/processed && chown -R appuser:appuser models data/processed

USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('APP_CONTAINER_PORT', '8501') + '/_stcore/health', timeout=4)" || exit 1

# Forma shell para expandir APP_CONTAINER_PORT; `exec` deja a Streamlit como PID 1.
CMD ["sh", "-c", "exec streamlit run src/presentation/streamlit_app.py --server.port=${APP_CONTAINER_PORT}"]
