"""Kalendarz: kalendarze, wydarzenia, serie z wyjątkami, kosz, historia i zakres do wyświetlenia.

Wyjątek w serii („to wystąpienie”) to osobny wiersz z parent_id i recurrence_id, jak RECURRENCE-ID w iCalendar.
Każda zmiana podbija numer wersji kalendarza (sync_token), z którego korzysta synchronizacja z telefonem.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Calendar, Event, EventCategory, EventTemplate, EventTombstone, ShiftCalendar, utcnow
from . import changes as _changes
from . import shifts
from .changes import ChangeError, Changes, register, to_dict
from .recurrence import (
    RecurrenceError,
    Series,
    aware,
    format_local,
    join_rrule,
    naive,
    normalize_rrule,
    parse_local,
    rrule_parts,
    to_local,
)

ENTITIES = {"cal.calendar": Calendar, "cal.event": Event, "cal.category": EventCategory, "cal.template": EventTemplate}
register(ENTITIES)

BUSY = ("busy", "free", "oof")
STATUS = ("confirmed", "tentative", "cancelled")
PRIVACY = ("default", "public", "private")
WORK_KINDS = {"work", "on_call", "training"}
TRASH_DAYS = 30
MAX_RANGE_DAYS = 800

# Pola, które przechodzą z serii na nowy wyjątek albo nową część serii.
COPY_FIELDS = (
    "calendar_id", "summary", "description", "location", "url", "category_id", "color", "status", "busy", "privacy",
    "all_day", "tz", "end_tz", "reminders", "attendees", "links", "countdown", "buffer_before", "buffer_after",
    "travel_minutes", "outdoor", "extra",
)  # fmt: skip
TIME_FIELDS = ("start", "end", "all_day", "tz", "end_tz")


class EventError(ValueError):
    pass


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise EventError(f"nieznana strefa czasowa: {name!r}") from error


# --- kalendarze ---------------------------------------------------------------------------------------


def calendars(db: Session) -> list[Calendar]:
    return list(db.scalars(select(Calendar).order_by(Calendar.sort_order, Calendar.id)))


def ensure_default(db: Session, tz: str) -> None:
    """Pierwsze wejście do kalendarza: jeden gotowy kalendarz, żeby od razu można było dodawać wydarzenia."""
    if db.scalar(select(Calendar.id).limit(1)) is None:
        db.add(Calendar(name="Mój kalendarz", color="#2f80ed", timezone=tz, created_at=utcnow()))
        db.commit()


def get_calendar(db: Session, calendar_id: int) -> Calendar:
    calendar = db.get(Calendar, calendar_id)
    if calendar is None:
        raise LookupError("nie ma takiego kalendarza")
    return calendar


def _check_calendar(values: dict) -> dict:
    out = {}
    if "name" in values:
        name = str(values["name"] or "").strip()
        if not name or len(name) > 80:
            raise EventError("nazwa kalendarza: 1–80 znaków")
        out["name"] = name
    if "timezone" in values:
        _zone(values["timezone"])
        out["timezone"] = values["timezone"]
    if "default_reminders" in values:
        out["default_reminders"] = _minutes_list(values["default_reminders"])
    if values.get("share_mode") is not None:
        if values["share_mode"] not in ("details", "busy"):
            raise EventError("link do kalendarza: details albo busy")
        out["share_mode"] = values["share_mode"]
    for key in ("color", "description", "visible", "sort_order", "caldav", "refresh_minutes"):
        if key in values and values[key] is not None:
            out[key] = values[key]
    if "group_name" in values and values["group_name"] is not None:
        group = str(values["group_name"]).strip()
        if len(group) > 40:
            raise EventError("grupa kalendarza: maks. 40 znaków")
        out["group_name"] = group
    return out


def create_calendar(db: Session, values: dict, source: str = "user") -> Calendar:
    data = _check_calendar({"name": "", **values})
    calendar = Changes(db, f"Nowy kalendarz: {data['name']}", source).create("cal.calendar", Calendar(**data, created_at=utcnow()))
    db.commit()
    return calendar


def update_calendar(db: Session, calendar_id: int, values: dict, source: str = "user") -> Calendar:
    calendar = get_calendar(db, calendar_id)
    data = _check_calendar(values)
    Changes(db, f"Zmiana kalendarza: {calendar.name}", source).update("cal.calendar", calendar, {**data, "sync_token": calendar.sync_token + 1})
    db.commit()
    return calendar


def delete_calendar(db: Session, calendar_id: int, source: str = "user") -> None:
    calendar = get_calendar(db, calendar_id)
    changes = Changes(db, f"Usunięto kalendarz: {calendar.name}", source)
    rows = db.scalars(select(Event).where(Event.calendar_id == calendar_id).order_by(Event.parent_id.is_(None), Event.id))
    for event in rows:  # najpierw wyjątki, potem serie: cofnięcie odtworzy je w dobrej kolejności
        changes.delete("cal.event", event)
    changes.delete("cal.calendar", calendar)
    db.commit()


def _bump(db: Session, calendar_id: int) -> int:
    calendar = get_calendar(db, calendar_id)
    calendar.sync_token += 1
    return calendar.sync_token


def _tombstone(db: Session, event: Event) -> None:
    if event.parent_id is None:
        token = _bump(db, event.calendar_id)
        db.add(EventTombstone(calendar_id=event.calendar_id, dav_name=dav_name(event), token=token, deleted_at=utcnow()))


def dav_name(event: Event) -> str:
    return event.dav_name or f"{re.sub(r'[^A-Za-z0-9._-]', '_', event.uid)}.ics"


# --- walidacja wydarzeń -------------------------------------------------------------------------------


def _minutes_list(value) -> list[int]:
    if not isinstance(value, list) or len(value) > 10:
        raise EventError("przypomnienia: lista do 10 pozycji")
    out = []
    for item in value:
        minutes = item.get("minutes") if isinstance(item, dict) else item
        if isinstance(minutes, bool) or not isinstance(minutes, int) or not 0 <= minutes <= 40320:
            raise EventError("przypomnienie: 0–40320 minut przed")
        out.append(minutes)
    return sorted(set(out))


def _text(values: dict, key: str, limit: int) -> str:
    value = values.get(key) or ""
    if not isinstance(value, str) or len(value) > limit:
        raise EventError(f"{key}: tekst do {limit} znaków")
    return value


def _choice(values: dict, key: str, options: tuple[str, ...]) -> str:
    value = values.get(key) or options[0]
    if value not in options:
        raise EventError(f"{key}: dozwolone {', '.join(options)}")
    return value


def _local(value, all_day: bool, what: str) -> str:
    if isinstance(value, (datetime, date)):
        value = format_local(value)
    if not isinstance(value, str):
        raise EventError(f"{what}: brak daty")
    try:
        parsed = parse_local(value[:19])
    except RecurrenceError as error:
        raise EventError(str(error)) from error
    if all_day:
        return (parsed.date() if isinstance(parsed, datetime) else parsed).isoformat()
    if not isinstance(parsed, datetime):
        raise EventError(f"{what}: podaj godzinę albo zaznacz „cały dzień”")
    return format_local(parsed)


def _shift_rule(db: Session, rule) -> dict | None:
    if rule in (None, {}):
        return None
    if not isinstance(rule, dict):
        raise EventError("cykl wg grafiku: nieprawidłowe dane")
    calendar_id = rule.get("calendar_id")
    if not isinstance(calendar_id, int) or db.get(ShiftCalendar, calendar_id) is None:
        raise EventError("cykl wg grafiku: wybierz grafik")
    on = rule.get("on")
    if on not in ("off", "codes", "after"):
        raise EventError("cykl wg grafiku: dni wolne, dni z wybranymi zmianami albo pierwszy dzień po nich")
    codes = rule.get("codes") or []
    if on != "off" and (not codes or not all(isinstance(c, str) and re.fullmatch(r"[A-Z]", c) for c in codes)):
        raise EventError("cykl wg grafiku: wybierz zmiany (np. N)")
    until = rule.get("until")
    if until is not None:
        try:
            date.fromisoformat(until)
        except (TypeError, ValueError) as error:
            raise EventError("cykl wg grafiku: nieprawidłowa data końca") from error
    return {"calendar_id": calendar_id, "on": on, "codes": sorted(set(codes)), "until": until}


def _people(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > 200:
        raise EventError("uczestnicy: lista do 200 osób")
    out = []
    for item in value:
        if not isinstance(item, dict):
            raise EventError("uczestnik: nieprawidłowe dane")
        status = item.get("status") or "needs-action"
        if status not in ("needs-action", "accepted", "declined", "tentative"):
            raise EventError("uczestnik: nieznana odpowiedź")
        out.append(
            {
                "name": str(item.get("name") or "")[:200],
                "email": str(item.get("email") or "")[:320],
                "status": status,
                "optional": bool(item.get("optional")),
                "organizer": bool(item.get("organizer")),
            }
        )
    return out


def _links(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > 50:
        raise EventError("linki: lista do 50 pozycji")
    out = []
    for item in value:
        url = str((item or {}).get("url") or "")
        if not re.match(r"^(https?|mailto|tel):", url) or len(url) > 2000:
            raise EventError("link: adres http(s), mailto albo tel")
        out.append({"title": str(item.get("title") or "")[:200], "url": url})
    return out


def clean(db: Session, data: dict, base: Event | None = None) -> dict:
    """Pełne, sprawdzone pola wydarzenia (base = obecny stan przy edycji częściowej)."""
    merged = {**(event_input(base) if base else {}), **data}
    calendar = get_calendar(db, merged.get("calendar_id") or 0)
    all_day = bool(merged.get("all_day"))
    start = _local(merged.get("start"), all_day, "początek")
    end_value = merged.get("end")
    if all_day:
        end = _local(end_value, True, "koniec") if end_value else (date.fromisoformat(start) + timedelta(days=1)).isoformat()
        if end <= start:
            end = (date.fromisoformat(start) + timedelta(days=1)).isoformat()  # iCalendar: koniec całodniowego jest „wyłączny”
        tz = end_tz = ""
    else:
        end = _local(end_value, False, "koniec") if end_value else format_local(parse_local(start) + timedelta(hours=1))
        tz = merged.get("tz") or calendar.timezone
        end_tz = merged.get("end_tz") or ""
        if end_tz == tz:
            end_tz = ""
        zone, end_zone = _zone(tz), _zone(end_tz or tz)
        if aware(parse_local(end), end_zone) <= aware(parse_local(start), zone):
            raise EventError("koniec musi być po początku")
    rrule = merged.get("rrule") or None
    if rrule:
        try:
            rrule = normalize_rrule(rrule, None if all_day else _zone(tz), all_day)
        except RecurrenceError as error:
            raise EventError(str(error)) from error
    shift_rule = _shift_rule(db, merged.get("shift_rule"))
    if shift_rule and rrule:
        raise EventError("wydarzenie ma albo zwykłe powtarzanie, albo cykl wg grafiku")
    dates = {key: [_local(v, all_day, key) for v in (merged.get(key) or [])] for key in ("rdates", "exdates")}
    category_id = merged.get("category_id")
    if category_id is not None and db.get(EventCategory, category_id) is None:
        raise EventError("nie ma takiej kategorii")
    summary = _text(merged, "summary", 500).strip()
    if not summary:
        raise EventError("podaj tytuł wydarzenia")
    for key in ("buffer_before", "buffer_after", "travel_minutes"):
        value = merged.get(key) or 0
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 720:
            raise EventError(f"{key}: 0–720 minut")
    color = merged.get("color") or None
    if color is not None and (not isinstance(color, str) or len(color) > 20):
        raise EventError("kolor: maks. 20 znaków")
    return {
        "calendar_id": calendar.id,
        "summary": summary,
        "description": _text(merged, "description", 20000),
        "location": _text(merged, "location", 500),
        "url": _text(merged, "url", 1000),
        "category_id": category_id,
        "color": color,
        "status": _choice(merged, "status", STATUS),
        "busy": _choice(merged, "busy", BUSY),
        "privacy": _choice(merged, "privacy", PRIVACY),
        "all_day": all_day,
        "start_local": start,
        "end_local": end,
        "tz": tz,
        "end_tz": end_tz,
        "rrule": rrule,
        "rdates": sorted(set(dates["rdates"])),
        "exdates": sorted(set(dates["exdates"])),
        "shift_rule": shift_rule,
        "reminders": [{"minutes": m} for m in _minutes_list(merged.get("reminders") or [])],
        "attendees": _people(merged.get("attendees") or []),
        "links": _links(merged.get("links") or []),
        "countdown": bool(merged.get("countdown")),
        "buffer_before": merged.get("buffer_before") or 0,
        "buffer_after": merged.get("buffer_after") or 0,
        "travel_minutes": merged.get("travel_minutes") or 0,
        "outdoor": bool(merged.get("outdoor")),
        "extra": merged.get("extra") if isinstance(merged.get("extra"), dict) else {},
    }


def event_input(event: Event) -> dict:
    """Wydarzenie w postaci wejściowej (jak w API), np. do edycji częściowej albo kopiowania."""
    return {
        **{key: getattr(event, key) for key in COPY_FIELDS},
        "start": event.start_local,
        "end": event.end_local,
        "rrule": event.rrule,
        "rdates": list(event.rdates or []),
        "exdates": list(event.exdates or []),
        "shift_rule": event.shift_rule,
    }


# --- rozwijanie zakresu --------------------------------------------------------------------------------


@dataclass
class Occurrence:
    event: Event
    start: datetime | date
    end: datetime | date
    recurrence_id: str  # "" dla pojedynczych wydarzeń

    @property
    def all_day(self) -> bool:
        return self.event.all_day


def _span(event: Event, zone: ZoneInfo) -> tuple[datetime, datetime]:
    """Początek i koniec pierwszego wystąpienia jako chwile (całodniowe: północ w strefie kalendarza)."""
    if event.all_day:
        return aware(naive(parse_local(event.start_local)), zone), aware(naive(parse_local(event.end_local)), zone)
    return aware(parse_local(event.start_local), ZoneInfo(event.tz)), aware(parse_local(event.end_local), ZoneInfo(event.end_tz or event.tz))


def _series(event: Event) -> Series:
    return Series(naive(parse_local(event.start_local)), event.rrule, tuple(event.rdates or ()), tuple(event.exdates or ()))


def is_recurring(event: Event) -> bool:
    return bool(event.rrule or event.rdates or event.shift_rule)


def derive(db: Session, event: Event) -> None:
    """Uzupełnia first_utc / last_utc (szybkie wyszukiwanie zakresu)."""
    zone = ZoneInfo(get_calendar(db, event.calendar_id).timezone)
    start, end = _span(event, zone)
    event.first_utc = start.astimezone(timezone.utc)
    if event.shift_rule:
        until = event.shift_rule.get("until")
        event.last_utc = aware(datetime.combine(date.fromisoformat(until) + timedelta(days=2), time()), zone) if until else None
    elif event.rrule or event.rdates:
        last = _series(event).last_start()
        event.last_utc = None if last is None else _instant(_occurrence_bounds(event, last, zone)[1], zone)
    else:
        event.last_utc = end.astimezone(timezone.utc)


def _occurrence_bounds(event: Event, local_start: datetime, zone: ZoneInfo) -> tuple[datetime | date, datetime | date]:
    """Wystąpienie zaczynające się o `local_start` (czas lokalny). Długość liczona na zegarze ściennym."""
    first_start = naive(parse_local(event.start_local))
    first_end = naive(parse_local(event.end_local))
    if event.all_day:
        days = (first_end.date() - first_start.date()).days
        return local_start.date(), local_start.date() + timedelta(days=days)
    start_zone = ZoneInfo(event.tz)
    start = aware(local_start, start_zone)
    if event.end_tz and event.end_tz != event.tz:
        duration = aware(first_end, ZoneInfo(event.end_tz)) - aware(first_start, start_zone)
        return start, (start + duration).astimezone(ZoneInfo(event.end_tz))
    return start, aware(local_start + (first_end - first_start), start_zone)


def _instant(value: datetime | date, zone: ZoneInfo) -> datetime:
    return value.astimezone(timezone.utc) if isinstance(value, datetime) else aware(datetime.combine(value, time()), zone).astimezone(timezone.utc)


class _ShiftDays:
    """Dni grafiku potrzebne do cykli „wg grafiku” (liczone raz na zakres)."""

    def __init__(self, db: Session):
        self.db = db
        self.cache: dict[tuple[int, date, date], dict[date, set[str]]] = {}

    def get(self, calendar_id: int, first: date, last: date) -> dict[date, tuple[set[str], bool]]:
        key = (calendar_id, first, last)
        if key not in self.cache:
            try:
                calendar = shifts.get_calendar(self.db, calendar_id)
                _, items = shifts.instances(self.db, calendar, first - timedelta(days=1), last)
            except (LookupError, shifts.ShiftError):
                items = []  # grafik usunięty albo błędny: cykl po prostu nie ma wystąpień
            days: dict[date, tuple[set[str], bool]] = {}
            for item in items:
                codes, working = days.get(item.day, (set(), False))
                codes.add(item.shift.code)
                days[item.day] = (codes, working or str(item.kind) in WORK_KINDS)
            self.cache[key] = days
        return self.cache[key]


def _shift_rule_starts(event: Event, lower: datetime, upper: datetime, shift_days: _ShiftDays) -> list[datetime]:
    rule = event.shift_rule or {}
    first_local = naive(parse_local(event.start_local))
    first_day = max(first_local.date(), lower.date())
    last_day = upper.date()
    if rule.get("until"):
        last_day = min(last_day, date.fromisoformat(rule["until"]))
    if last_day < first_day:
        return []
    days = shift_days.get(rule["calendar_id"], first_day, last_day)
    codes = set(rule.get("codes") or [])
    skip = set(event.exdates or [])
    starts = []
    day = first_day
    while day <= last_day:
        today_codes, working = days.get(day, (set(), False))
        if rule["on"] == "off":
            match = not working
        elif rule["on"] == "codes":
            match = bool(today_codes & codes)
        else:  # pierwszy dzień po bloku wybranych zmian, np. po nockach
            yesterday_codes, _ = days.get(day - timedelta(days=1), (set(), False))
            match = bool(yesterday_codes & codes) and not (today_codes & codes)
        start = datetime.combine(day, first_local.time())
        if match and format_local(start if not event.all_day else day) not in skip and lower <= start <= upper:
            starts.append(start)
        day += timedelta(days=1)
    return starts


def expand(event: Event, window_start: datetime, window_end: datetime, zone: ZoneInfo, skip: set[str], shift_days: _ShiftDays) -> list[Occurrence]:
    """Wystąpienia wydarzenia nachodzące na [window_start, window_end) (chwile UTC)."""
    if not is_recurring(event):
        start, end = (parse_local(event.start_local), parse_local(event.end_local)) if event.all_day else _span(event, zone)
        if _instant(start, zone) < window_end and _instant(end, zone) > window_start:
            return [Occurrence(event, start, end, event.recurrence_id)]
        return []
    first_start = naive(parse_local(event.start_local))
    length = naive(parse_local(event.end_local)) - first_start
    local_zone = zone if event.all_day else ZoneInfo(event.tz)
    lower = to_local(window_start, local_zone) - length - timedelta(days=1)
    upper = to_local(window_end, local_zone) + timedelta(days=1)
    starts = _shift_rule_starts(event, lower, upper, shift_days) if event.shift_rule else _series(event).starts_between(lower, upper)
    result = []
    for local_start in starts:
        rid = format_local(local_start.date() if event.all_day else local_start)
        if rid in skip:
            continue
        start, end = _occurrence_bounds(event, local_start, zone)
        if _instant(start, zone) < window_end and _instant(end, zone) > window_start:
            result.append(Occurrence(event, start, end, rid))
    return result


def occurrences(db: Session, start: datetime, end: datetime, calendar_ids: list[int] | None = None) -> list[Occurrence]:
    """Wszystkie wystąpienia w zakresie (chwile ze strefą), z pominięciem kosza, ukrytych kalendarzy i odwołanych."""
    if end <= start or end - start > timedelta(days=MAX_RANGE_DAYS):
        raise EventError("nieprawidłowy zakres dat")
    cals = {c.id: c for c in calendars(db) if (calendar_ids is None and c.visible) or (calendar_ids is not None and c.id in calendar_ids)}
    if not cals:
        return []
    rows = list(
        db.scalars(
            select(Event).where(
                Event.calendar_id.in_(list(cals)),
                Event.deleted_at.is_(None),
                Event.first_utc < end + timedelta(days=1),
                or_(Event.last_utc.is_(None), Event.last_utc > start - timedelta(days=1)),
            )
        )
    )
    masters = [e.id for e in rows if e.parent_id is None and is_recurring(e)]
    overridden: dict[int, set[str]] = {}
    if masters:
        for parent_id, rid in db.execute(select(Event.parent_id, Event.recurrence_id).where(Event.parent_id.in_(masters), Event.deleted_at.is_(None))):
            overridden.setdefault(parent_id, set()).add(rid)
    shift_days = _ShiftDays(db)
    result: list[Occurrence] = []
    for event in rows:
        zone = ZoneInfo(cals[event.calendar_id].timezone)
        for occ in expand(event, start, end, zone, overridden.get(event.id, set()), shift_days):
            if event.status != "cancelled":
                result.append(occ)
    result.sort(key=lambda o: (_instant(o.start, ZoneInfo(cals[o.event.calendar_id].timezone)), o.event.id))
    return result


# --- odczyt -------------------------------------------------------------------------------------------


def get_event(db: Session, event_id: int, include_deleted: bool = False) -> Event:
    event = db.get(Event, event_id)
    if event is None or (event.deleted_at is not None and not include_deleted):
        raise LookupError("nie ma takiego wydarzenia")
    return event


def event_dict(db: Session, event: Event) -> dict:
    out = {k: v for k, v in to_dict(event).items() if k not in ("start_local", "end_local", "first_utc", "last_utc", "changed_token", "dav_name")}
    out["start"] = event.start_local
    out["end"] = event.end_local
    out["recurring"] = is_recurring(event)
    out["overrides"] = [o.recurrence_id for o in db.scalars(select(Event).where(Event.parent_id == event.id, Event.deleted_at.is_(None)))]
    return out


def occurrence_dict(occ: Occurrence, cals: dict[int, Calendar], categories: dict[int, EventCategory]) -> dict:
    event = occ.event
    category = categories.get(event.category_id) if event.category_id else None
    calendar = cals.get(event.calendar_id)
    iso = lambda v: v.isoformat()  # noqa: E731
    return {
        "id": event.id,
        "master_id": event.parent_id or event.id,
        "uid": event.uid,
        "calendar_id": event.calendar_id,
        "recurrence_id": occ.recurrence_id,
        "recurring": is_recurring(event) or event.parent_id is not None,
        "summary": event.summary,
        "location": event.location,
        "description": event.description,
        "url": event.url,
        "start": iso(occ.start),
        "end": iso(occ.end),
        "all_day": event.all_day,
        "tz": event.tz,
        "color": event.color or (category.color if category else None) or (calendar.color if calendar else "#2f80ed"),
        "category_id": event.category_id,
        "status": event.status,
        "busy": event.busy,
        "privacy": event.privacy,
        "reminders": event.reminders,
        "countdown": event.countdown,
        "attendees": len(event.attendees or []),
        "links": event.links,
        "buffer_before": event.buffer_before,
        "buffer_after": event.buffer_after,
        "travel_minutes": event.travel_minutes,
        "outdoor": bool(event.outdoor),
    }


# --- zapis --------------------------------------------------------------------------------------------


def _new_uid() -> str:
    return f"{uuid.uuid4()}@osobisty-asystent"


def _store(db: Session, changes: Changes, values: dict, **extra) -> Event:
    now = utcnow()
    event = Event(**values, **extra, created_at=now, updated_at=now, first_utc=now)
    if event.parent_id is None and not event.dav_name:
        event.dav_name = dav_name(event)  # stała nazwa zasobu w CalDAV
    derive(db, event)
    event.changed_token = _bump(db, event.calendar_id)
    return changes.create("cal.event", event)


DERIVE_FIELDS = ("calendar_id", "all_day", "start_local", "end_local", "tz", "end_tz", "rrule", "rdates", "exdates", "shift_rule")


def _apply(db: Session, changes: Changes, event: Event, values: dict) -> Event:
    """Zapisuje zmianę jednym wpisem w dzienniku (stan „przed” jest brany przed modyfikacją)."""
    probe = Event(**{**{k: getattr(event, k) for k in DERIVE_FIELDS}, **{k: v for k, v in values.items() if k in DERIVE_FIELDS}})
    derive(db, probe)
    calendar_id = values.get("calendar_id", event.calendar_id)
    if calendar_id != event.calendar_id and event.parent_id is None:
        _tombstone(db, event)  # telefon usunie wydarzenie ze starego kalendarza
    meta = {"first_utc": probe.first_utc, "last_utc": probe.last_utc, "sequence": event.sequence + 1, "updated_at": utcnow(), "changed_token": _bump(db, calendar_id)}
    changes.update("cal.event", event, {**values, **meta})
    return event


def snooze_reminder(db: Session, event_id: int, minutes: int, recurrence_id: str = "") -> Event:
    """Przesuwa najbliższe przypomnienie wydarzenia (drzemka). Nie rusza samego terminu."""
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 24 * 60:
        raise EventError("drzemka: 1–1440 minut")
    event = get_event(db, event_id)
    extra = dict(event.extra or {})
    until = utcnow() + timedelta(minutes=minutes)
    extra["snooze"] = {"until": until.isoformat(), "recurrence_id": recurrence_id, "minutes": minutes}
    changes = Changes(db, f"Drzemka {minutes} min: {event.summary}")
    _apply(db, changes, event, {"extra": extra})
    db.commit()
    return event


def create_event(db: Session, data: dict, source: str = "user", uid: str | None = None, dav: str | None = None) -> Event:
    values = clean(db, data)
    changes = Changes(db, f"Nowe wydarzenie: {values['summary']}", source)
    event = _store(db, changes, values, uid=uid or _new_uid(), dav_name=dav)
    db.commit()
    return event


def _master(db: Session, event_id: int) -> Event:
    event = get_event(db, event_id)
    return db.get(Event, event.parent_id) if event.parent_id else event


def _shift_strings(values: list[str], delta: timedelta, all_day: bool) -> list[str]:
    return [format_local(naive(parse_local(v)) + delta) if not all_day else (parse_local(v) + timedelta(days=delta.days)).isoformat() for v in values]


def _occurrence_local(master: Event, occurrence: str) -> tuple[str, str]:
    """Początek i koniec (lokalnie) wystąpienia o danym recurrence_id."""
    start = naive(parse_local(occurrence))
    length = naive(parse_local(master.end_local)) - naive(parse_local(master.start_local))
    if master.all_day:
        return start.date().isoformat(), (start + length).date().isoformat()
    return format_local(start), format_local(start + length)


def update_event(db: Session, event_id: int, data: dict, scope: str = "all", occurrence: str | None = None, source: str = "user") -> Event:
    """Zmienia wydarzenie. W serii: scope = this (jedno wystąpienie) | following (to i następne) | all."""
    if scope not in ("this", "following", "all"):
        raise EventError("zakres zmiany: this, following albo all")
    event = get_event(db, event_id)
    if event.parent_id is not None:
        if scope == "this":  # zmiana samego wyjątku
            values = clean(db, {**data, "rrule": None, "rdates": [], "exdates": [], "shift_rule": None}, event)
            changes = Changes(db, f"Zmiana wystąpienia: {values['summary']}", source)
            _apply(db, changes, event, values)
            db.commit()
            return event
        occurrence, event = event.recurrence_id, db.get(Event, event.parent_id)
    if not is_recurring(event):
        return _update_all(db, event, data, source)
    if scope == "all" or (scope == "following" and occurrence and naive(parse_local(occurrence)) <= naive(parse_local(event.start_local))):
        return _update_all(db, event, _retarget(event, occurrence, data) if occurrence else data, source)
    if not occurrence:
        raise EventError("wskaż wystąpienie serii")
    if scope == "this":
        return _update_this(db, event, data, occurrence, source)
    return _update_following(db, event, data, occurrence, source)


def _retarget(master: Event, occurrence: str, data: dict) -> dict:
    """Zmiana „wszystkich” z poziomu jednego wystąpienia: nowe godziny tego wystąpienia przesuwają całą serię
    o tyle samo, a seria dalej zaczyna się w swoim pierwszym dniu."""
    if "start" not in data and "end" not in data:
        return data
    if bool(data.get("all_day", master.all_day)) != master.all_day:
        return data  # zmiana rodzaju (cały dzień / godziny): czasy podane wprost
    occ_start, occ_end = (naive(parse_local(v)) for v in _occurrence_local(master, occurrence))
    new_start = naive(parse_local(data["start"])) if data.get("start") else occ_start
    new_end = naive(parse_local(data["end"])) if data.get("end") else occ_end + (new_start - occ_start)
    first_start, first_end = naive(parse_local(master.start_local)), naive(parse_local(master.end_local))
    start, end = first_start + (new_start - occ_start), first_end + (new_end - occ_end)
    if master.all_day:
        return {**data, "start": start.date().isoformat(), "end": end.date().isoformat()}
    return {**data, "start": format_local(start), "end": format_local(end)}


SHARED_FIELDS = (
    "calendar_id", "summary", "description", "location", "url", "category_id", "color", "status", "busy", "privacy",
    "reminders", "attendees", "links", "countdown", "buffer_before", "buffer_after", "travel_minutes", "outdoor",
)  # fmt: skip


def _update_all(db: Session, event: Event, data: dict, source: str) -> Event:
    values = clean(db, data, event)
    changes = Changes(db, f"Zmiana wydarzenia: {values['summary']}", source)
    overrides = list(db.scalars(select(Event).where(Event.parent_id == event.id)))
    if is_recurring(event) and (values["start_local"] != event.start_local):
        if values["all_day"] != event.all_day and (overrides or event.exdates or event.rdates):
            raise EventError("zmiana „cały dzień” w serii z wyjątkami: usuń wyjątki albo utwórz nową serię")
        delta = naive(parse_local(values["start_local"])) - naive(parse_local(event.start_local))
        if values["all_day"] == event.all_day and delta:
            # Seria przesunięta w czasie: wyjątki i pominięte dni przesuwają się razem z nią.
            values["exdates"] = _shift_strings(values["exdates"], delta, values["all_day"])
            values["rdates"] = _shift_strings(values["rdates"], delta, values["all_day"])
            for override in overrides:
                changes.update("cal.event", override, {"recurrence_id": _shift_strings([override.recurrence_id], delta, values["all_day"])[0]})
    # „Wszystkie wystąpienia”: zmienione pola (poza czasem) trafiają też do wyjątków.
    shared = {k: values[k] for k in SHARED_FIELDS if k in data}
    for override in overrides:
        if shared:
            changes.update("cal.event", override, shared)
    _apply(db, changes, event, values)
    db.commit()
    return event


def _update_this(db: Session, master: Event, data: dict, occurrence: str, source: str) -> Event:
    existing = db.scalar(select(Event).where(Event.parent_id == master.id, Event.recurrence_id == occurrence))
    if existing is not None:
        return update_event(db, existing.id, data, scope="this", source=source)
    start, end = _occurrence_local(master, occurrence)
    base = {**event_input(master), "start": start, "end": end, "rrule": None, "rdates": [], "exdates": [], "shift_rule": None}
    values = clean(db, {**base, **data, "rrule": None, "rdates": [], "exdates": [], "shift_rule": None})
    changes = Changes(db, f"Zmiana wystąpienia: {values['summary']}", source)
    override = _store(db, changes, values, uid=master.uid, parent_id=master.id, recurrence_id=occurrence)
    master.changed_token = override.changed_token
    db.commit()
    return override


def _cut(db: Session, changes: Changes, master: Event, occurrence: str) -> dict:
    """Kończy serię przed `occurrence`. Zwraca to, co z niej „odcięto” (do nowej części albo do usunięcia)."""
    cut_local = naive(parse_local(occurrence))
    moved = {
        "exdates": [d for d in master.exdates or [] if naive(parse_local(d)) >= cut_local],
        "rdates": [d for d in master.rdates or [] if naive(parse_local(d)) >= cut_local],
        "overrides": list(db.scalars(select(Event).where(Event.parent_id == master.id, Event.recurrence_id >= occurrence))),
        "count": None,
    }
    values: dict = {
        "exdates": [d for d in master.exdates or [] if d not in moved["exdates"]],
        "rdates": [d for d in master.rdates or [] if d not in moved["rdates"]],
    }
    if master.shift_rule:
        values["shift_rule"] = {**master.shift_rule, "until": (cut_local.date() - timedelta(days=1)).isoformat()}
    elif master.rrule:
        parts = rrule_parts(master.rrule)
        if "COUNT" in parts:
            before = _series(master).count_before(cut_local)
            moved["count"] = max(int(parts["COUNT"]) - before, 0)
            parts["COUNT"] = str(max(before, 1))
        else:
            last = cut_local - timedelta(days=1) if master.all_day else cut_local - timedelta(seconds=1)
            parts.pop("UNTIL", None)
            parts["UNTIL"] = last.strftime("%Y%m%d") if master.all_day else last.strftime("%Y%m%dT%H%M%S")
        values["rrule"] = join_rrule(parts)
    _apply(db, changes, master, values)
    return moved


def _update_following(db: Session, master: Event, data: dict, occurrence: str, source: str) -> Event:
    changes = Changes(db, f"Zmiana serii od {occurrence[:10]}: {data.get('summary') or master.summary}", source)
    original_rrule = master.rrule
    original_rule = dict(master.shift_rule) if master.shift_rule else None
    moved = _cut(db, changes, master, occurrence)
    start, end = _occurrence_local(master, occurrence)
    rrule = None
    if original_rrule:
        parts = rrule_parts(original_rrule)  # UNTIL (jeśli był) zostaje, COUNT = pozostałe wystąpienia
        if moved["count"] is not None:
            parts["COUNT"] = str(max(moved["count"], 1))
        rrule = join_rrule(parts)
    base = {**event_input(master), "start": start, "end": end, "rrule": rrule, "shift_rule": original_rule, "exdates": moved["exdates"], "rdates": moved["rdates"]}
    values = clean(db, {**base, **data})
    delta = naive(parse_local(values["start_local"])) - naive(parse_local(start))
    if delta and values["all_day"] == master.all_day:
        values["exdates"] = _shift_strings(values["exdates"], delta, values["all_day"])
        values["rdates"] = _shift_strings(values["rdates"], delta, values["all_day"])
    new_master = _store(db, changes, values, uid=_new_uid())
    for override in moved["overrides"]:
        rid = _shift_strings([override.recurrence_id], delta, values["all_day"])[0] if delta else override.recurrence_id
        changes.update("cal.event", override, {"parent_id": new_master.id, "uid": new_master.uid, "recurrence_id": rid, "calendar_id": new_master.calendar_id})
    db.commit()
    return new_master


def delete_event(db: Session, event_id: int, scope: str = "all", occurrence: str | None = None, source: str = "user") -> None:
    """Usuwa: pojedyncze i całe serie trafiają do kosza; jedno wystąpienie albo „to i następne” znikają z serii."""
    if scope not in ("this", "following", "all"):
        raise EventError("zakres usuwania: this, following albo all")
    event = get_event(db, event_id)
    if event.parent_id is not None:  # wyjątek: działamy na serii, od jego wystąpienia
        occurrence, event = event.recurrence_id, db.get(Event, event.parent_id)
    if not is_recurring(event) or scope == "all":
        target = event
        changes = Changes(db, f"Do kosza: {target.summary}", source)
        now = utcnow()
        for row in [target, *db.scalars(select(Event).where(Event.parent_id == target.id))]:
            changes.update("cal.event", row, {"deleted_at": now, "changed_token": _bump(db, row.calendar_id)})
        db.commit()
        return
    if not occurrence:
        raise EventError("wskaż wystąpienie serii")
    if scope == "this":
        changes = Changes(db, f"Usunięto wystąpienie: {event.summary} ({occurrence[:10]})", source)
        override = db.scalar(select(Event).where(Event.parent_id == event.id, Event.recurrence_id == occurrence))
        if override is not None:
            changes.delete("cal.event", override)
        _apply(db, changes, event, {"exdates": sorted({*(event.exdates or []), occurrence})})
        db.commit()
        return
    if naive(parse_local(occurrence)) <= naive(parse_local(event.start_local)):
        return delete_event(db, event.id, "all", source=source)
    changes = Changes(db, f"Usunięto serię od {occurrence[:10]}: {event.summary}", source)
    moved = _cut(db, changes, event, occurrence)
    for override in moved["overrides"]:
        changes.delete("cal.event", override)
    db.commit()


# --- kosz, historia -----------------------------------------------------------------------------------


def trash(db: Session) -> list[Event]:
    return list(db.scalars(select(Event).where(Event.deleted_at.is_not(None), Event.parent_id.is_(None)).order_by(Event.deleted_at.desc())))


def restore(db: Session, event_id: int, source: str = "user") -> Event:
    event = get_event(db, event_id, include_deleted=True)
    if event.deleted_at is None:
        return event
    changes = Changes(db, f"Przywrócono z kosza: {event.summary}", source)
    for row in [event, *db.scalars(select(Event).where(Event.parent_id == event.id))]:
        changes.update("cal.event", row, {"deleted_at": None, "changed_token": _bump(db, row.calendar_id)})
    db.commit()
    return event


def purge(db: Session, now: datetime | None = None) -> int:
    """Trwale usuwa wydarzenia leżące w koszu dłużej niż 30 dni (zostaje ślad dla telefonu)."""
    limit = (now or utcnow()) - timedelta(days=TRASH_DAYS)
    rows = list(db.scalars(select(Event).where(Event.deleted_at.is_not(None), Event.deleted_at < limit, Event.parent_id.is_(None))))
    for event in rows:
        _tombstone(db, event)
        db.delete(event)  # wyjątki znikają kaskadowo
    db.commit()
    return len(rows)


def history(db: Session, limit: int = 100) -> list[dict]:
    return _changes.history(db, ENTITIES, limit)


def undo(db: Session, group_id: str) -> str:
    def after(changes: Changes, rows) -> None:
        # Cofnięcie zmienia wydarzenia „za plecami” zwykłego zapisu: odśwież wersje i ślady dla telefonu.
        for row in rows:
            if row.entity != "cal.event":
                continue
            event = db.get(Event, row.entity_id)
            if event is not None:
                derive(db, event)
                event.changed_token = _bump(db, event.calendar_id)
            elif row.action == "create" and row.after and row.after.get("parent_id") is None and db.get(Calendar, row.after["calendar_id"]):
                token = _bump(db, row.after["calendar_id"])
                name = row.after.get("dav_name") or f"{re.sub(r'[^A-Za-z0-9._-]', '_', row.after['uid'])}.ics"
                db.add(EventTombstone(calendar_id=row.after["calendar_id"], dav_name=name, token=token, deleted_at=utcnow()))

    try:
        return _changes.undo(db, group_id, after)
    except ChangeError as error:
        raise EventError(str(error)) from error


# --- kategorie i szablony -----------------------------------------------------------------------------


def save_category(db: Session, values: dict, category_id: int | None = None, source: str = "user") -> EventCategory:
    name = str(values.get("name") or "").strip()
    if not name or len(name) > 60:
        raise EventError("nazwa kategorii: 1–60 znaków")
    clash = db.scalar(select(EventCategory).where(EventCategory.name == name, EventCategory.id != (category_id or 0)))
    if clash is not None:
        raise EventError("taka kategoria już jest")
    data = {"name": name, "color": str(values.get("color") or "#38bdf8")[:20], "icon": str(values.get("icon") or "")[:30]}
    if values.get("default_reminders") is not None:
        data["default_reminders"] = _minutes_list(values.get("default_reminders") or [])
    if category_id is None:
        row = Changes(db, f"Nowa kategoria: {name}", source).create("cal.category", EventCategory(**data))
    else:
        row = db.get(EventCategory, category_id)
        if row is None:
            raise LookupError("nie ma takiej kategorii")
        Changes(db, f"Zmiana kategorii: {name}", source).update("cal.category", row, data)
    db.commit()
    return row


def delete_category(db: Session, category_id: int, source: str = "user") -> None:
    row = db.get(EventCategory, category_id)
    if row is None:
        raise LookupError("nie ma takiej kategorii")
    changes = Changes(db, f"Usunięto kategorię: {row.name}", source)
    for event in db.scalars(select(Event).where(Event.category_id == category_id)):
        changes.update("cal.event", event, {"category_id": None})
    changes.delete("cal.category", row)
    db.commit()


def save_template(db: Session, values: dict, template_id: int | None = None, source: str = "user") -> EventTemplate:
    name = str(values.get("name") or "").strip()
    if not name or len(name) > 80:
        raise EventError("nazwa szablonu: 1–80 znaków")
    data = values.get("data") if isinstance(values.get("data"), dict) else {}
    duration = data.get("duration_minutes", 60)
    if isinstance(duration, bool) or not isinstance(duration, int) or not 5 <= duration <= 24 * 60 * 14:
        raise EventError("długość w szablonie: 5 minut – 14 dni")
    allowed = ("summary", "duration_minutes", "all_day", "calendar_id", "category_id", "location", "description", "reminders", "color", "busy")
    clean_data = {k: data[k] for k in allowed if k in data}
    if template_id is None:
        row = Changes(db, f"Nowy szablon: {name}", source).create("cal.template", EventTemplate(name=name, data=clean_data))
    else:
        row = db.get(EventTemplate, template_id)
        if row is None:
            raise LookupError("nie ma takiego szablonu")
        Changes(db, f"Zmiana szablonu: {name}", source).update("cal.template", row, {"name": name, "data": clean_data})
    db.commit()
    return row


def delete_template(db: Session, template_id: int, source: str = "user") -> None:
    row = db.get(EventTemplate, template_id)
    if row is None:
        raise LookupError("nie ma takiego szablonu")
    Changes(db, f"Usunięto szablon: {row.name}", source).delete("cal.template", row)
    db.commit()
