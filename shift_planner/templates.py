"""Gotowe wzorce rotacji. Kody: D = zmiana dzienna, N = nocna, O = wolne.

Dowolny inny układ można podać wprost, np. "3D 2N 4O" albo "DDDNNOOOO".
"""

from __future__ import annotations

from .models import RotationPattern

TEMPLATES: dict[str, tuple[str, str]] = {
    "4na4": ("4 na 4 (same dni)", "4D 4O"),
    "4na4-dn": ("4 na 4: 2 dni, 2 noce, 4 wolne", "2D 2N 4O"),
    "4na4-rot": ("4 na 4 rotacyjny: 4 dni, 4 wolne, 4 noce, 4 wolne", "4D 4O 4N 4O"),
    "3na3": ("3 na 3", "3D 3O"),
    "2na2": ("2 na 2", "2D 2O"),
    "pitman": ("Pitman 2-2-3 (14 dni)", "2D 2O 3D 2O 2D 3O"),
    "dupont": ("DuPont (28 dni)", "4N 3O 3D 1O 3N 3O 4D 7O"),
    "5na2": ("Tydzień 5/2 (kotwica w poniedziałek)", "5D 2O"),
}


def resolve(spec: str) -> RotationPattern:
    """Zwraca gotowy wzorzec po kluczu albo czyta własny zapis cyklu."""
    if spec in TEMPLATES:
        name, cycle = TEMPLATES[spec]
        return RotationPattern.parse(name, cycle)
    return RotationPattern.parse(f"Własny: {spec}", spec)
