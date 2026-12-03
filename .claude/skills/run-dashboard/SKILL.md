---
name: run-dashboard
description: Levantar y revisar el dashboard Streamlit del parque automotor sin MongoDB real (MongoDB simulado en memoria), o con Docker. Usar para ver un cambio funcionando, tomar capturas o probar la sincronización.
---

# Ejecutar el dashboard

## Revisión local sin MongoDB (recomendado para cambios de interfaz)

1. Dependencias de desarrollo: `.venv\Scripts\python -m pip install -r requirements-dev.txt`.
2. Configuración de vista previa en `.claude/launch.json` (nombre `dashboard-mock`, puerto 8765), que ejecuta:

   ```
   .venv/Scripts/python.exe -m streamlit run scripts/dev_dashboard_mock.py --server.port 8765 --server.headless true
   ```

   Con las herramientas del navegador integrado: `preview_start` con `name: "dashboard-mock"`.
3. El primer arranque carga los Excel de `data/raw` en el MongoDB simulado. Si `models/` no tiene
   caché, el entrenamiento de los modelos tarda 1–2 minutos (la pestaña de Modelado espera).
4. Streamlit no recarga los módulos de `src/` al editarlos: **reiniciar el servidor** tras cambiar Python.
   Los cambios de `editorial.css` también requieren reinicio (se leen una vez por proceso).
5. Revisar con una ventana de 1440×900: cabecera, franja de indicadores y las cinco pestañas.
   Comprobar en consola que no hay errores y en el servidor que no hay trazas.

## Con MongoDB real

- Docker: `copy .env.example .env`, ajustar `MONGO_PASSWORD`, `docker compose up -d --build`.
- Local: `MONGO_HOST=localhost` en `.env` y `streamlit run src/presentation/streamlit_app.py`.

## Pruebas

`.venv\Scripts\python -m pytest -q` (usan `mongomock`, no requieren servidor).
