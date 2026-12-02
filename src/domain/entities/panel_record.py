"""Entidad central: observación anual del parque automotor de un departamento."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from typing import Any, ClassVar

from src.core.constants import CONTENT_HASH_DECIMALS
from src.domain.entities.department import OFFICIAL_DEPARTMENTS
from src.domain.exceptions import InvalidRecordError

NaturalKey = tuple[str, int]


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


@dataclass(frozen=True, slots=True)
class PanelRecord:
    """Fila del panel ``(departamento, anio)`` con variables base y derivadas.

    La identidad del registro es su **clave natural** ``(departamento, anio)``: dos
    registros con la misma clave representan la misma observación aunque cambien
    sus valores. La huella ``content_hash`` solo se usa para detectar cambios en los
    valores, nunca como identificador.
    """

    departamento: str
    anio: int
    vehiculos: int
    poblacion: int
    pib_miles_usd: float
    tasa_motorizacion: float
    vehiculos_lag1: float | None
    pib_per_capita_usd: float
    evento_nacionalizacion_2011: int
    evento_pandemia_2020: int
    es_eje_troncal: int

    KEY_FIELDS: ClassVar[tuple[str, ...]] = ("departamento", "anio")

    def __post_init__(self) -> None:
        if self.departamento not in OFFICIAL_DEPARTMENTS:
            raise InvalidRecordError(f"Departamento no oficial: {self.departamento!r}")
        if not 1900 <= self.anio <= 2100:
            raise InvalidRecordError(f"Año fuera de rango: {self.anio}")
        for name in ("vehiculos", "poblacion", "pib_miles_usd"):
            value = getattr(self, name)
            if _is_missing(value) or value <= 0:
                raise InvalidRecordError(
                    f"{name} debe ser positivo en {self.departamento} {self.anio} (valor={value})"
                )

    # ------------------------------------------------------------------ Identidad
    @property
    def natural_key(self) -> NaturalKey:
        return (self.departamento, self.anio)

    @classmethod
    def value_field_names(cls) -> tuple[str, ...]:
        return tuple(f.name for f in fields(cls) if f.name not in cls.KEY_FIELDS)

    @classmethod
    def field_names(cls) -> tuple[str, ...]:
        return tuple(f.name for f in fields(cls))

    # ------------------------------------------------------------ Representación
    def values(self) -> dict[str, Any]:
        """Valores no clave (los únicos que pueden cambiar entre sincronizaciones)."""
        data = asdict(self)
        return {name: data[name] for name in self.value_field_names()}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def content_hash(self) -> str:
        """Huella SHA-256 de los valores (redondeados) para detectar modificaciones."""
        canonical: dict[str, Any] = {}
        for name, value in self.values().items():
            if _is_missing(value):
                canonical[name] = None
            elif isinstance(value, float):
                canonical[name] = round(value, CONTENT_HASH_DECIMALS)
            else:
                canonical[name] = value
        payload = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> PanelRecord:
        """Construye la entidad desde un dict/fila, normalizando tipos numéricos."""
        try:
            lag = data.get("vehiculos_lag1")
            return cls(
                departamento=str(data["departamento"]),
                anio=int(data["anio"]),
                vehiculos=int(round(float(data["vehiculos"]))),
                poblacion=int(round(float(data["poblacion"]))),
                pib_miles_usd=float(data["pib_miles_usd"]),
                tasa_motorizacion=float(data["tasa_motorizacion"]),
                vehiculos_lag1=None if _is_missing(lag) else float(lag),
                pib_per_capita_usd=float(data["pib_per_capita_usd"]),
                evento_nacionalizacion_2011=int(data["evento_nacionalizacion_2011"]),
                evento_pandemia_2020=int(data["evento_pandemia_2020"]),
                es_eje_troncal=int(data["es_eje_troncal"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidRecordError(f"Registro con estructura inválida: {exc}") from exc
