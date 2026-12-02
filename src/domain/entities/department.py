"""Catálogo oficial de departamentos de Bolivia y reglas de normalización de nombres."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

OFFICIAL_DEPARTMENTS: Final[tuple[str, ...]] = (
    "Chuquisaca",
    "La Paz",
    "Cochabamba",
    "Oruro",
    "Potosí",
    "Tarija",
    "Santa Cruz",
    "Beni",
    "Pando",
)

EJE_TRONCAL: Final[frozenset[str]] = frozenset({"La Paz", "Cochabamba", "Santa Cruz"})

REGION_EJE_TRONCAL: Final[str] = "Eje Troncal"
REGION_RESTO: Final[str] = "Resto del País"

_LOOKUP: Final[dict[str, str]] = {
    "chuquisaca": "Chuquisaca",
    "la paz": "La Paz",
    "cochabamba": "Cochabamba",
    "oruro": "Oruro",
    "potosi": "Potosí",
    "tarija": "Tarija",
    "santa cruz": "Santa Cruz",
    "beni": "Beni",
    "pando": "Pando",
}


def canonical_department(raw_value: object) -> str | None:
    """Normaliza una etiqueta cruda a uno de los 9 departamentos oficiales (con tilde).

    Limpia espacios, mayúsculas y notas/superíndices Unicode (como ``Pando ⁽²⁾``).
    Retorna ``None`` para totales nacionales, tipos de servicio, notas al pie o nulos.
    """
    if raw_value is None:
        return None
    if isinstance(raw_value, float) and raw_value != raw_value:  # NaN
        return None
    text = str(raw_value).strip()
    if not text or text.lower() == "nan":
        return None
    text = re.sub(r"[⁽⁾⁰¹²³⁴⁵⁶⁷⁸⁹\*]+", "", text)
    text = re.sub(r"\(\s*\d+\s*\)", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    normalized = unicodedata.normalize("NFKD", text)
    ascii_lower = "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()
    return _LOOKUP.get(ascii_lower)


def is_eje_troncal(department: str) -> bool:
    return department in EJE_TRONCAL


def region_of(department: str) -> str:
    return REGION_EJE_TRONCAL if is_eje_troncal(department) else REGION_RESTO
