"""Pestaña 5: Explorador del panel, descargas, trazabilidad y estado de persistencia."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.application.dto import DatasetStatus
from src.domain.services.panel_rules import PANEL_COLUMNS
from src.presentation.dashboard.components.html import section_heading, section_sub

COLS_TO_SHOW: list[str] = list(PANEL_COLUMNS)


def render(df_full: pd.DataFrame, df_filtered: pd.DataFrame, status: DatasetStatus | None) -> None:
    section_heading("Base de datos limpia y guía de columnas", kicker="Datos")
    section_sub(
        f"Mostrando {len(df_filtered)} registros activos ({df_filtered['departamento'].nunique()} departamentos, "
        f"{int(df_filtered['anio'].min())}–{int(df_filtered['anio'].max())}). Puedes ordenar cualquier columna "
        "haciendo clic en su encabezado."
    )

    st.dataframe(
        df_filtered[COLS_TO_SHOW],
        width="stretch",
        hide_index=True,
        placeholder="—",
        column_config={
            "departamento": st.column_config.TextColumn("Departamento"),
            "anio": st.column_config.NumberColumn("Año", format="%d"),
            "vehiculos": st.column_config.NumberColumn("Vehículos", format="%,d"),
            "poblacion": st.column_config.NumberColumn("Población", format="%,d"),
            "pib_miles_usd": st.column_config.NumberColumn("PIB (Miles USD)", format="%,.1f"),
            "tasa_motorizacion": st.column_config.NumberColumn("Motorización (/1,000 hab.)", format="%.2f"),
            "vehiculos_lag1": st.column_config.NumberColumn("Vehículos año previo", format="%,.0f"),
            "pib_per_capita_usd": st.column_config.NumberColumn("PIB per cápita (USD)", format="$%,.1f"),
            "evento_nacionalizacion_2011": st.column_config.NumberColumn("Evento 2011", format="%d"),
            "evento_pandemia_2020": st.column_config.NumberColumn("Evento 2020", format="%d"),
            "es_eje_troncal": st.column_config.NumberColumn("Eje Troncal", format="%d"),
        },
    )

    d_col1, d_col2, _ = st.columns([1.8, 1.8, 2.0], gap="medium")
    d_col1.download_button(
        label="Descargar vista filtrada (CSV)",
        data=df_filtered[COLS_TO_SHOW].to_csv(index=False).encode("utf-8"),
        file_name="panel_parque_automotor_filtrado.csv",
        mime="text/csv",
        width="stretch",
    )
    d_col2.download_button(
        label="Descargar panel completo (CSV)",
        data=df_full[COLS_TO_SHOW].to_csv(index=False).encode("utf-8"),
        file_name="panel_parque_automotor.csv",
        mime="text/csv",
        width="stretch",
    )

    y0, y1 = int(df_full["anio"].min()), int(df_full["anio"].max())
    n_years, n_depts = y1 - y0 + 1, int(df_full["departamento"].nunique())

    st.divider()
    section_heading("Fuentes oficiales y auditoría", kicker="Trazabilidad")
    st.markdown(
        f"""
| Archivo fuente (`data/raw/`) | Institución | Cobertura cruda | Rol en el estudio |
| :--- | :--- | :---: | :--- |
| `ine_parque_automotor.xlsx` | INE / RUAT (`PA_dep_serv`) | 2003–2025 | Variable objetivo ($Y$: vehículos totales) |
| `ine_poblacion_depto.xlsx` | INE Rev. 2014 (`Hoja1`) | 2000–2025 | Predictor demográfico ($X_1$: habitantes) |
| `cepalstat_pib_depto.xlsx` | CEPALSTAT / INE (`datos`) | 2000–2024 | Predictor económico ($X_2$: miles de USD) |

* **Intersección exacta:** {y0}–{y1} ({n_years} años × {n_depts} departamentos = **{len(df_full)} observaciones**).
* **Conciliación verificada:** Diferencia máxima de **0.0 vehículos** entre la suma de los 9 departamentos y el `TOTAL` nacional del INE en todos los años.
* **Persistencia:** MongoDB, con clave natural única `(departamento, anio)` y sincronización incremental (`upsert`).
"""
    )

    if status is not None and status.metadata is not None and status.metadata.history:
        with st.expander("Historial de sincronizaciones"):
            rows = [
                {
                    "Inicio (UTC)": run.started_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "Modo": run.mode,
                    "Origen": run.trigger,
                    "Nuevos": run.stats.inserted,
                    "Actualizados": run.stats.updated,
                    "Sin cambios": run.stats.unchanged,
                    "Eliminados": run.stats.deleted,
                    "Duración (s)": round(run.duration_seconds, 2),
                }
                for run in reversed(status.metadata.history)
            ]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.divider()
    section_heading("Qué significa cada columna", kicker="Diccionario")
    st.markdown(
        """
* **`vehiculos`**: Total de vehículos registrados en circulación en ese departamento y año.
* **`poblacion`**: Habitantes proyectados del departamento según el INE.
* **`pib_miles_usd`**: Valor de todo lo producido por la economía departamental (en miles de dólares corrientes).
* **`tasa_motorizacion`**: Cuántos vehículos existen por cada 1,000 habitantes.
* **`pib_per_capita_usd`**: Producción económica anual dividida por habitante (en dólares).
* **`vehiculos_lag1`**: Cuántos vehículos tenía ese mismo departamento el año anterior (en el primer año de la serie aparece como `—`).
* **`evento_nacionalizacion_2011` / `evento_pandemia_2020` / `es_eje_troncal`**: Valen `1` cuando aplica la condición y `0` cuando no aplica.
"""
    )
