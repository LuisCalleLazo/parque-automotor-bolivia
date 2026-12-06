"""Sistema visual del dashboard: tema oscuro de herramienta de trabajo (paleta y hoja de estilos)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

# Colores pensados para superficies oscuras (#2B2B2B). Azul = Eje Troncal y acciones,
# gris = resto del país; ámbar y naranja quedan para quiebres y alertas.
COLOR_PRIMARY = "#4F9BE8"
COLOR_SECONDARY = "#9CCBF5"
COLOR_ACCENT = "#F7853C"
COLOR_GOLD = "#F2C744"
COLOR_INK = "#F0F0F0"
COLOR_MUTED = "#A8A8A8"
COLOR_BORDER = "#4A4A4A"
COLOR_GRID = "#383838"
COLOR_REST = "#8E8E8E"
COLOR_SURFACE = "#2B2B2B"
COLOR_SAND = COLOR_REST
COLOR_CLAY = COLOR_REST

# Una línea por departamento: tonos claros que se leen sobre fondo oscuro. El color
# sigue a la entidad (no al ranking), así que el mismo departamento conserva su tono.
DEPT_PALETTE: dict[str, str] = {
    "Santa Cruz": "#2DB3A0",
    "La Paz": "#4F8FE0",
    "Cochabamba": "#F2855A",
    "Tarija": "#B784D9",
    "Oruro": "#E8C547",
    "Chuquisaca": "#9AD0EC",
    "Potosí": "#A7A9AC",
    "Beni": "#7CC46A",
    "Pando": "#E36F9C",
}
# Avatares del directorio: el mismo tono en versión oscura, con texto blanco legible.
DEPT_AVATAR: dict[str, str] = {
    "Santa Cruz": "#0E6E61",
    "La Paz": "#1F5AA6",
    "Cochabamba": "#B24A1E",
    "Tarija": "#6B3F8F",
    "Oruro": "#8A6D00",
    "Chuquisaca": "#1D6F8F",
    "Potosí": "#5A5C60",
    "Beni": "#3D7A2C",
    "Pando": "#A3335F",
}

# Divergente (polaridad): naranja ← gris oscuro neutro → azul. Par seguro para daltonismo;
# el punto medio se funde con la superficie oscura. Los extremos no pasan de un tono
# medio para que el texto blanco de las celdas siga siendo legible.
DIVERGING_SCALE: list[list[object]] = [
    [0.0, "#C4581C"],
    [0.25, "#7A4A33"],
    [0.5, "#3A3A3A"],
    [0.75, "#2A5C8C"],
    [1.0, "#2F86DB"],
]
# Secuencial (magnitud): un solo tono azul; en tema oscuro, más valor = más claro (hasta un tono medio).
SEQUENTIAL_SCALE: list[list[object]] = [
    [0.0, "#2F2F2F"],
    [0.4, "#1D4A78"],
    [1.0, "#2F86DB"],
]

_CSS_PATH = Path(__file__).with_name("editorial.css")


@lru_cache(maxsize=1)
def editorial_css() -> str:
    """Contenido de la hoja de estilos (leída una sola vez por proceso)."""
    return _CSS_PATH.read_text(encoding="utf-8")
