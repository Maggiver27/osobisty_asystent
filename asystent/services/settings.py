"""Ustawienia użytkownika: znane klucze z walidacją, wartości domyślne, historia i cofanie."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Setting, SettingChange, utcnow

DASHBOARD_CARDS = (
    "briefing",
    "agenda",
    "tasks",
    "inbox",
    "next_meeting",
    "commitments",
    "shifts",
    "smart_planning",
    "activity",
)


def _text(max_len: int) -> Callable[[object], str]:
    def check(value: object) -> str:
        if not isinstance(value, str) or len(value) > max_len:
            raise ValueError(f"oczekiwano tekstu do {max_len} znaków")
        return value.strip()

    return check


def _choice(*options: str) -> Callable[[object], str]:
    def check(value: object) -> str:
        if value not in options:
            raise ValueError(f"dozwolone: {', '.join(options)}")
        return value

    return check


def _number(low: float, high: float) -> Callable[[object], float]:
    def check(value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise ValueError(f"oczekiwano liczby z zakresu {low}–{high}")
        return float(value)

    return check


def _timezone(value: object) -> str:
    try:
        ZoneInfo(str(value))
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError("nieznana strefa czasowa") from error
    return str(value)


def _cards(value: object) -> list[dict]:
    if not isinstance(value, list):
        raise ValueError("oczekiwano listy kart")
    seen: set[str] = set()
    cards = []
    for item in value:
        if not isinstance(item, dict) or item.get("id") not in DASHBOARD_CARDS or item["id"] in seen:
            raise ValueError("nieznana albo powtórzona karta")
        seen.add(item["id"])
        cards.append({"id": item["id"], "visible": bool(item.get("visible", True))})
    # Karty dodane w nowszych wersjach pojawiają się na końcu, żeby nie zniknęły.
    cards += [{"id": card, "visible": True} for card in DASHBOARD_CARDS if card not in seen]
    return cards


@dataclass(frozen=True)
class SettingDef:
    default: object
    validate: Callable[[object], object]


DEFINITIONS: dict[str, SettingDef] = {
    "profile.name": SettingDef("", _text(60)),
    "ui.language": SettingDef("pl", _choice("pl", "en")),
    "ui.theme": SettingDef("dark", _choice("dark", "light")),
    "ui.wallpaper": SettingDef("sunset", _choice("sunset", "night", "dawn", "plain")),
    "location.name": SettingDef("Newark, UK", _text(100)),
    "location.latitude": SettingDef(53.0765, _number(-90, 90)),
    "location.longitude": SettingDef(-0.8084, _number(-180, 180)),
    "location.timezone": SettingDef("Europe/London", _timezone),
    "ai.mode": SettingDef("local", _choice("local", "hybrid", "cloud")),
    "dashboard.cards": SettingDef([{"id": card, "visible": True} for card in DASHBOARD_CARDS], _cards),
}


class SettingsError(ValueError):
    pass


def get_all(db: Session) -> dict[str, object]:
    stored = {row.key: row.value for row in db.scalars(select(Setting))}
    return {key: stored.get(key, definition.default) for key, definition in DEFINITIONS.items()}


def get(db: Session, key: str) -> object:
    row = db.get(Setting, key)
    return row.value if row is not None else DEFINITIONS[key].default


def update(db: Session, changes: dict[str, object], source: str = "user") -> list[SettingChange]:
    """Zapisuje zmiany po walidacji wszystkich; każda zmiana trafia do historii."""
    normalized = {}
    for key, value in changes.items():
        definition = DEFINITIONS.get(key)
        if definition is None:
            raise SettingsError(f"{key}: nieznane ustawienie")
        try:
            normalized[key] = definition.validate(value)
        except ValueError as error:
            raise SettingsError(f"{key}: {error}") from error

    recorded = []
    for key, value in normalized.items():
        old = get(db, key)
        if old == value:
            continue
        recorded.append(_write(db, key, old, value, source))
    db.commit()
    return recorded


def _write(db: Session, key: str, old: object, value: object, source: str, reverts_id: int | None = None) -> SettingChange:
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value, updated_at=utcnow()))
    else:
        row.value = value
        row.updated_at = utcnow()
    change = SettingChange(key=key, old_value=old, new_value=value, source=source, reverts_id=reverts_id, changed_at=utcnow())
    db.add(change)
    db.flush()
    return change


def history(db: Session, limit: int = 100) -> list[SettingChange]:
    return list(db.scalars(select(SettingChange).order_by(SettingChange.id.desc()).limit(limit)))


def undo(db: Session, change_id: int) -> SettingChange:
    """Przywraca wartość sprzed wskazanej zmiany; samo cofnięcie też trafia do historii."""
    change = db.get(SettingChange, change_id)
    if change is None:
        raise SettingsError("nie ma takiej zmiany")
    if change.key not in DEFINITIONS:
        raise SettingsError("tego ustawienia już nie ma")
    restored = change.old_value if change.old_value is not None else DEFINITIONS[change.key].default
    current = get(db, change.key)
    result = _write(db, change.key, current, restored, "undo", reverts_id=change.id)
    db.commit()
    return result
