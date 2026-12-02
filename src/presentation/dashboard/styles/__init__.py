"""Sistema visual editorial del dashboard (paleta, tipografía y hoja de estilos)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

COLOR_PRIMARY = "#114B47"
COLOR_SECONDARY = "#2B5B84"
COLOR_ACCENT = "#C2572D"
COLOR_GOLD = "#B88628"
COLOR_INK = "#1A2428"
COLOR_MUTED = "#5A676E"
COLOR_BORDER = "#E4DFD3"
COLOR_GRID = "#EFECE4"
COLOR_SAND = "#C9B99B"
COLOR_CLAY = "#C28B5B"

DEPT_PALETTE: dict[str, str] = {
    "Santa Cruz": "#114B47",
    "La Paz": "#2B5B84",
    "Cochabamba": "#C2572D",
    "Tarija": "#7D4E7A",
    "Oruro": "#B88628",
    "Chuquisaca": "#3B827B",
    "Potosí": "#64748B",
    "Beni": "#5E8B42",
    "Pando": "#B4536E",
}

# Divergente (polaridad): terracota ← gris neutro → verde petróleo. Nunca un tono en el punto medio.
DIVERGING_SCALE: list[list[object]] = [
    [0.0, "#9E3F1D"],
    [0.25, "#D98A68"],
    [0.5, "#F2F0EB"],
    [0.75, "#6FA39C"],
    [1.0, "#0D3835"],
]
# Secuencial (magnitud): un solo tono, de claro a oscuro.
SEQUENTIAL_SCALE: list[list[object]] = [
    [0.0, "#F4F1EA"],
    [0.35, "#BFD7D3"],
    [0.7, "#4F8C85"],
    [1.0, "#0D3835"],
]

_CSS_PATH = Path(__file__).with_name("editorial.css")


@lru_cache(maxsize=1)
def editorial_css() -> str:
    """Contenido de la hoja de estilos editorial (leída una sola vez por proceso)."""
    return _CSS_PATH.read_text(encoding="utf-8")
