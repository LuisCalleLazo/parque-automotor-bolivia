"""Entidad descriptiva de una figura oficial del estudio."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class FigureSpec:
    """Metadatos descriptivos y guía de lectura de una figura exportada por los notebooks."""

    filename: str
    title: str
    category: str
    phase: str
    description: str
    how_to_read: str
    highlight: str
    path: Path | None = None

    def matches(self, query: str) -> bool:
        """Búsqueda simple por texto en todos los campos descriptivos."""
        q = query.strip().lower()
        if not q:
            return True
        haystack = (self.title, self.description, self.how_to_read, self.highlight, self.filename)
        return any(q in text.lower() for text in haystack)
