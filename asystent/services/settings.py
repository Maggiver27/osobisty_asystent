"""Ustawienia użytkownika: znane klucze z walidacją, wartości domyślne, historia i cofanie."""

from __future__ import annotations

import re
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


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError("oczekiwano tak/nie")
    return value


def _clock(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("oczekiwano godziny GG:MM")
    return value


def _url(value: object) -> str:
    if not isinstance(value, str) or len(value) > 200 or not re.fullmatch(r"https?://[^\s/]+(/[^\s]*)?", value.strip()):
        raise ValueError("oczekiwano adresu http(s)://…")
    return value.strip().rstrip("/")


def _ntfy_topic(value: object) -> str:
    # Pusty temat = powiadomienia wyłączone. Temat w ntfy działa jak hasło, więc warto, by był długi i losowy.
    if not isinstance(value, str) or not re.fullmatch(r"[-_A-Za-z0-9]{0,64}", value.strip()):
        raise ValueError("temat ntfy: litery, cyfry, „-” i „_”, do 64 znaków")
    return value.strip()


def _integer(low: int, high: int) -> Callable[[object], int]:
    def check(value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value or not low <= value <= high:
            raise ValueError(f"oczekiwano liczby całkowitej {low}–{high}")
        return int(value)

    return check


def _folder(value: object) -> str:
    # Pusty = bez drugiej kopii. Inaczej pełna ścieżka, np. D:\Kopie albo folder OneDrive.
    if not isinstance(value, str) or len(value) > 260:
        raise ValueError("oczekiwano ścieżki do 260 znaków")
    value = value.strip()
    if value and not (re.match(r"^[A-Za-z]:[\\/]", value) or value.startswith(("/", "\\\\"))):
        raise ValueError("podaj pełną ścieżkę folderu, np. D:\\Kopie")
    return value


def _optional_timezone(value: object) -> str:
    return "" if value in ("", None) else _timezone(value)


def _window(value: object) -> str:
    # Okno snu po nocce, np. „08:00-15:00”; pusty = wyłączone.
    if value in ("", None):
        return ""
    if not isinstance(value, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("oczekiwano okna GG:MM-GG:MM")
    return value


def _regions(value: object) -> list[str]:
    allowed = ("england-and-wales", "poland")
    if not isinstance(value, list) or any(v not in allowed for v in value):
        raise ValueError(f"dozwolone regiony świąt: {', '.join(allowed)}")
    return sorted(set(value))


AI_CATEGORIES = ("tasks", "calendar", "shifts", "planner", "reminders", "library", "delete")
AI_DEFAULT_PERMISSIONS = {"tasks": "ask", "calendar": "ask", "shifts": "ask", "planner": "ask", "reminders": "auto", "library": "ask", "delete": "ask"}


def _permissions(value: object) -> dict:
    # Wyłączone / Pytaj mnie / Rób sam dla każdego rodzaju działania asystenta (zmienia tylko użytkownik).
    if not isinstance(value, dict):
        raise ValueError("uprawnienia: słownik rodzaj → off | ask | auto")
    out = dict(AI_DEFAULT_PERMISSIONS)
    for key, mode in value.items():
        if key not in AI_CATEGORIES or mode not in ("off", "ask", "auto"):
            raise ValueError(f"uprawnienia: rodzaje {', '.join(AI_CATEGORIES)}, wartości off | ask | auto")
        out[key] = mode
    if out["delete"] == "auto":
        raise ValueError("usuwanie i operacje masowe zawsze wymagają zatwierdzenia")
    return out


def _model_name(value: object) -> str:
    if not isinstance(value, str) or len(value) > 100 or not re.fullmatch(r"[\w.:/@-]*", value.strip()):
        raise ValueError("nazwa modelu: litery, cyfry i . : / - _")
    return value.strip()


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
    secret: bool = False  # nie wraca do przeglądarki ani do historii w jawnej postaci


SECRET_MASK = "••••••••"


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
    "ai.model": SettingDef("", _model_name),  # pusty = pierwszy dostępny w Ollamie (najpierw qwen3, bielik, gemma3…)
    "ai.vision_model": SettingDef("", _model_name),  # do zdjęć (np. grafiku): gemma3, qwen2.5vl, llava
    "ai.protocol": SettingDef("auto", _choice("auto", "native", "json")),  # narzędzia: natywne w Ollamie albo przez JSON
    "ai.permissions": SettingDef(dict(AI_DEFAULT_PERMISSIONS), _permissions),
    "ai.style": SettingDef("short", _choice("short", "detailed")),
    "ai.briefing_ai": SettingDef(False, _flag),  # tekst briefingu pisany przez AI (liczby i tak liczy kod)
    "ai.cloud_key": SettingDef("", _text(300), secret=True),  # klucz API Anthropic (tylko tryb hybryda / chmura)
    "ai.cloud_model": SettingDef("claude-opus-5-5", _choice("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")),
    "ai.cloud_limit_usd": SettingDef(10, _integer(0, 1000)),  # miesięczny limit; po przekroczeniu tryb lokalny
    "dashboard.cards": SettingDef([{"id": card, "visible": True} for card in DASHBOARD_CARDS], _cards),
    "notify.ntfy_server": SettingDef("https://ntfy.sh", _url),
    "notify.ntfy_topic": SettingDef("", _ntfy_topic),
    "notify.ntfy_token": SettingDef("", _text(200), secret=True),
    "notify.shift_alarms": SettingDef(True, _flag),
    "notify.tomorrow": SettingDef(True, _flag),
    "notify.tomorrow_time": SettingDef("20:00", _clock),
    "notify.tomorrow_off_days": SettingDef(False, _flag),
    "notify.note_reminders": SettingDef(True, _flag),
    "notify.event_reminders": SettingDef(True, _flag),
    "calendar.week_start": SettingDef("monday", _choice("monday", "sunday")),
    "calendar.default_view": SettingDef("week", _choice("day", "3days", "week", "workweek", "month", "year", "agenda")),
    "calendar.second_timezone": SettingDef("", _optional_timezone),
    "calendar.sleep_after_night": SettingDef("08:00-15:00", _window),
    "calendar.show_shifts": SettingDef(True, _flag),
    "calendar.holidays": SettingDef(["england-and-wales"], _regions),
    "calendar.week_numbers": SettingDef(False, _flag),
    "calendar.days_count": SettingDef(3, _integer(2, 14)),  # widok „N dni”
    "notify.task_reminders": SettingDef(True, _flag),
    "tasks.default_time": SettingDef("09:00", _clock),  # godzina przypomnień dla zadań z samą datą
    "tasks.quiet_on_shift": SettingDef(True, _flag),  # przypomnienia zadań czekają do końca zmiany i snu po nocce
    "tasks.default_view": SettingDef("today", _choice("today", "upcoming", "inbox", "my_day", "next")),
    "planner.day_start": SettingDef("08:00", _clock),
    "planner.day_end": SettingDef("22:00", _clock),
    "planner.max_minutes_workday": SettingDef(60, _integer(0, 720)),  # ile pracy własnej w dzień ze zmianą
    "planner.max_minutes_offday": SettingDef(360, _integer(0, 960)),  # w dzień wolny
    "planner.commute_minutes": SettingDef(0, _integer(0, 240)),  # dojazd przed i po zmianie
    "planner.min_block": SettingDef(30, _integer(5, 240)),
    "planner.focus": SettingDef("morning", _choice("morning", "afternoon", "evening", "any")),
    "backup.keep": SettingDef(14, _integer(1, 365)),
    "backup.copy_to": SettingDef("", _folder),
}


class SettingsError(ValueError):
    pass


def masked(key: str, value: object) -> object:
    """Wartość do pokazania w panelu: sekrety tylko jako „ustawione / puste”."""
    definition = DEFINITIONS.get(key)
    if definition is not None and definition.secret and value:
        return SECRET_MASK
    return value


def get_all(db: Session) -> dict[str, object]:
    """Wszystkie ustawienia do pokazania w panelu (sekrety zamaskowane)."""
    stored = {row.key: row.value for row in db.scalars(select(Setting))}
    return {key: masked(key, stored.get(key, definition.default)) for key, definition in DEFINITIONS.items()}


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
        if definition.secret and value == SECRET_MASK:
            continue  # panel odesłał maskę: sekret bez zmian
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
