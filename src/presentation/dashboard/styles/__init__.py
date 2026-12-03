"""Sistema visual editorial del dashboard (paleta, tipografía y hoja de estilos)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

# Señalética vial: verde de letrero, amarillo de vía (solo acentos de interfaz),
# naranja de cono para alertas/valores negativos y azul acero para "Resto del país".
COLOR_PRIMARY = "#0A5C44"
COLOR_SECONDARY = "#2E5E8C"
COLOR_ACCENT = "#B9471A"
COLOR_GOLD = "#9A6B00"
COLOR_INK = "#1D2329"
COLOR_MUTED = "#59626A"
COLOR_BORDER = "#D5D9D3"
COLOR_GRID = "#ECEEEA"
COLOR_REST = "#7F9DBB"
COLOR_SAND = COLOR_REST
COLOR_CLAY = COLOR_REST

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

# Divergente (polaridad): naranja ← gris neutro → azul. Par seguro para daltonismo;
# nunca un tono en el punto medio.
DIVERGING_SCALE: list[list[object]] = [
    [0.0, "#9C3A12"],
    [0.25, "#E0956F"],
    [0.5, "#F1F2EF"],
    [0.75, "#7FA6CC"],
    [1.0, "#1D4E7A"],
]
# Secuencial (magnitud): un solo tono verde, de claro a oscuro.
SEQUENTIAL_SCALE: list[list[object]] = [
    [0.0, "#F2F4F1"],
    [0.35, "#B9D4C8"],
    [0.7, "#4C8C74"],
    [1.0, "#07473A"],
]

_CSS_PATH = Path(__file__).with_name("editorial.css")


@lru_cache(maxsize=1)
def editorial_css() -> str:
    """Contenido de la hoja de estilos editorial (leída una sola vez por proceso)."""
    return _CSS_PATH.read_text(encoding="utf-8")
