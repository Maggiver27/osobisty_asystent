"""iCalendar (.ics): eksport wydarzeń, import plików i subskrypcji, wspólne z serwerem CalDAV.

Wydarzenie z wyjątkami to jedna „grupa” o wspólnym UID: seria (bez RECURRENCE-ID) + wyjątki (z RECURRENCE-ID).
Nieznane właściwości X-... są przechowywane i oddawane z powrotem, żeby telefon nie tracił swoich danych.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from icalendar import Alarm, Calendar as ICalendar, Event as IEvent, vCalAddress, vRecur
from icalendar.timezone.windows_to_olson import WINDOWS_TO_OLSON
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Calendar, Event, EventCategory, utcnow
from . import events
from .changes import Changes
from .recurrence import aware, format_local, naive, parse_local, rrule_parts, to_local

PRODID = "-//Osobisty asystent//Kalendarz//PL"
OWN_X = ("X-ASYSTENT-",)
STATUS_OUT = {"confirmed": "CONFIRMED", "tentative": "TENTATIVE", "cancelled": "CANCELLED"}
EXPAND_DAYS = (30, 400)  # cykl wg grafiku w .ics: wystąpienia od 30 dni wstecz do ~13 miesięcy w przód


class IcalError(ValueError):
    pass


# --- eksport --------------------------------------------------------------------------------------------


def _dt_out(local: str, tz: str, all_day: bool):
    value = parse_local(local)
    if all_day:
        return value if isinstance(value, date) and not isinstance(value, datetime) else value.date()
    return aware(naive(value), ZoneInfo(tz))


def _until_utc(rrule: str, tz: str, all_day: bool) -> str:
    """RFC 5545: przy DTSTART ze strefą UNTIL musi być w UTC."""
    parts = rrule_parts(rrule)
    if "UNTIL" in parts and not all_day:
        local = datetime.strptime(parts["UNTIL"], "%Y%m%dT%H%M%S")
        parts["UNTIL"] = aware(local, ZoneInfo(tz)).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return ";".join(f"{k}={v}" for k, v in parts.items())


def component(db: Session, event: Event, master: Event | None = None, busy_only: bool = False, categories: dict[int, str] | None = None) -> IEvent:
    """Wydarzenie jako VEVENT. busy_only = tylko „Zajęty” (udostępnienie bez szczegółów albo wydarzenie prywatne)."""
    vevent = IEvent()
    vevent.add("uid", event.uid)
    vevent.add("dtstamp", event.updated_at or utcnow())
    vevent.add("sequence", event.sequence)
    start = _dt_out(event.start_local, event.tz, event.all_day)
    end = _dt_out(event.end_local, event.end_tz or event.tz, event.all_day)
    extra_dates = []
    if master is None and event.shift_rule:
        # Cyklu wg grafiku nie da się zapisać jako RRULE: telefon dostaje konkretne daty (RDATE) na ~rok.
        now = utcnow()
        zone = ZoneInfo(events.get_calendar(db, event.calendar_id).timezone)
        occs = events.expand(event, now - timedelta(days=EXPAND_DAYS[0]), now + timedelta(days=EXPAND_DAYS[1]), zone, set(), events._ShiftDays(db))
        if occs:
            start, end, extra_dates = occs[0].start, occs[0].end, [o.start for o in occs[1:]]
        vevent.add("x-asystent-shift-rule", "1")
    vevent.add("dtstart", start)
    vevent.add("dtend", end)
    if master is not None:
        vevent.add("recurrence-id", _dt_out(event.recurrence_id, master.tz, master.all_day))
    vevent.add("summary", "Zajęty" if busy_only else event.summary)
    if event.privacy != "default":
        vevent.add("class", "PRIVATE" if event.privacy == "private" else "PUBLIC")
    vevent.add("status", STATUS_OUT.get(event.status, "CONFIRMED"))
    vevent.add("transp", "TRANSPARENT" if event.busy == "free" else "OPAQUE")
    if event.busy == "oof":
        vevent.add("x-microsoft-cdo-busystatus", "OOF")
    if not busy_only:
        for key in ("description", "location", "url"):
            if getattr(event, key):
                vevent.add(key, getattr(event, key))
        if event.category_id and categories and event.category_id in categories:
            vevent.add("categories", [categories[event.category_id]])
        for person in event.attendees or []:
            if not person.get("email"):
                continue
            address = vCalAddress(f"mailto:{person['email']}")
            if person.get("name"):
                address.params["CN"] = person["name"]
            if person.get("organizer"):
                vevent.add("organizer", address)
                continue
            address.params["PARTSTAT"] = person.get("status", "needs-action").upper()
            address.params["ROLE"] = "OPT-PARTICIPANT" if person.get("optional") else "REQ-PARTICIPANT"
            vevent.add("attendee", address, encode=0)
        for minutes in [r["minutes"] for r in event.reminders or []]:
            alarm = Alarm()
            alarm.add("action", "DISPLAY")
            alarm.add("description", event.summary)
            alarm.add("trigger", timedelta(minutes=-minutes))
            vevent.add_component(alarm)
        for name, value in (event.extra or {}).items():
            vevent.add(name, value)
    if master is None:
        if event.rrule:
            vevent.add("rrule", vRecur.from_ical(_until_utc(event.rrule, event.tz, event.all_day)))
        rdates = [_dt_out(d, event.tz, event.all_day) for d in event.rdates or []] + extra_dates
        if rdates:
            vevent.add("rdate", rdates)
        if event.exdates and not event.shift_rule:
            vevent.add("exdate", [_dt_out(d, event.tz, event.all_day) for d in event.exdates])
    return vevent


def calendar_ics(db: Session, calendar: Calendar, mode: str = "full", rows: list[Event] | None = None) -> bytes:
    """mode: full (Twój telefon, eksport), shared (link: prywatne jako „Zajęty”), busy (wszystko jako „Zajęty”)."""
    cal = ICalendar()
    cal.add("prodid", PRODID)
    cal.add("version", "2.0")
    cal.add("x-wr-calname", calendar.name)
    cal.add("x-wr-timezone", calendar.timezone)
    categories = {c.id: c.name for c in db.scalars(select(EventCategory))}
    if rows is None:
        rows = list(db.scalars(select(Event).where(Event.calendar_id == calendar.id, Event.deleted_at.is_(None)).order_by(Event.id)))
    masters = {e.id: e for e in rows if e.parent_id is None}
    for event in rows:
        master = masters.get(event.parent_id) if event.parent_id else None
        if event.parent_id and master is None:
            continue
        busy_only = mode == "busy" or (mode == "shared" and event.privacy == "private")
        cal.add_component(component(db, event, master, busy_only, categories))
    try:
        cal.add_missing_timezones()
    except Exception:  # noqa: BLE001 – brak definicji strefy nie może blokować eksportu
        pass
    return cal.to_ical()


def group_ics(db: Session, master: Event) -> bytes:
    """Jedno wydarzenie (z wyjątkami) jako osobny plik: zasób CalDAV."""
    rows = [master, *db.scalars(select(Event).where(Event.parent_id == master.id, Event.deleted_at.is_(None)).order_by(Event.id))]
    return calendar_ics(db, events.get_calendar(db, master.calendar_id), rows=rows)


# --- import ---------------------------------------------------------------------------------------------


@dataclass
class Group:
    uid: str
    master: dict | None = None
    overrides: list[dict] = field(default_factory=list)


def _zone_name(value: datetime, prop) -> str | None:
    key = getattr(value.tzinfo, "key", None)
    candidates = [key, prop.params.get("TZID") if prop is not None else None]
    for name in filter(None, candidates):
        name = WINDOWS_TO_OLSON.get(name, name)
        try:
            ZoneInfo(name)
            return name
        except (ZoneInfoNotFoundError, ValueError):
            continue
    return None


def _local_and_zone(value, prop, default_tz: str) -> tuple[str, str, bool]:
    """Wartość DTSTART/DTEND → (czas lokalny, strefa, całodniowe)."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat(), "", True
    if value.tzinfo is None:  # „pływający” czas: przyjmujemy strefę kalendarza
        return format_local(value), default_tz, False
    name = _zone_name(value, prop)
    if name is None or name in ("UTC", "Etc/UTC", "GMT", "Etc/GMT"):
        name = default_tz  # UTC albo nieznana strefa: ta sama chwila, pokazana w strefie kalendarza
    return format_local(to_local(value, ZoneInfo(name))), name, False


def _dates(vevent: IEvent, key: str, tz: str, all_day: bool) -> list[str]:
    raw = vevent.get(key)
    if raw is None:
        return []
    out = []
    for item in raw if isinstance(raw, list) else [raw]:
        for entry in getattr(item, "dts", []):
            value = entry.dt
            if isinstance(value, tuple):  # RDATE;VALUE=PERIOD – bierzemy początek
                value = value[0]
            if all_day:
                out.append((value.date() if isinstance(value, datetime) else value).isoformat())
            elif isinstance(value, datetime):
                local = to_local(value, ZoneInfo(tz)) if value.tzinfo else value
                out.append(format_local(local))
    return out


def _people(vevent: IEvent) -> list[dict]:
    people = []
    organizer = vevent.get("organizer")
    if organizer is not None:
        people.append({"name": str(organizer.params.get("CN", "")), "email": str(organizer).removeprefix("mailto:").removeprefix("MAILTO:"), "organizer": True})
    raw = vevent.get("attendee")
    for address in raw if isinstance(raw, list) else ([raw] if raw is not None else []):
        status = str(address.params.get("PARTSTAT", "NEEDS-ACTION")).lower()
        people.append(
            {
                "name": str(address.params.get("CN", "")),
                "email": str(address).removeprefix("mailto:").removeprefix("MAILTO:"),
                "status": status if status in ("needs-action", "accepted", "declined", "tentative") else "needs-action",
                "optional": str(address.params.get("ROLE", "")).upper() == "OPT-PARTICIPANT",
            }
        )
    return people[:200]


def _reminders(vevent: IEvent) -> list[int]:
    minutes = []
    for alarm in vevent.walk("VALARM"):
        try:
            trigger = alarm.decoded("trigger")
        except (KeyError, ValueError):
            continue
        if isinstance(trigger, timedelta) and trigger <= timedelta(0):
            minutes.append(min(int(-trigger.total_seconds() // 60), 40320))
    return sorted(set(minutes))[:10]


def _text(vevent: IEvent, key: str, limit: int) -> str:
    value = vevent.get(key)
    return str(value)[:limit] if value is not None else ""


def parse(data: bytes | str, default_tz: str) -> list[Group]:
    """Plik .ics → grupy wydarzeń (wg UID). Błędny plik → IcalError."""
    try:
        cal = ICalendar.from_ical(data)
    except (ValueError, IndexError) as error:
        raise IcalError(f"to nie jest poprawny plik iCalendar: {error}") from error
    groups: dict[str, Group] = {}
    for vevent in cal.walk("VEVENT"):
        try:
            item = _vevent(vevent, default_tz)
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            raise IcalError(f"wydarzenie {vevent.get('uid', '?')}: {error}") from error
        group = groups.setdefault(item["uid"], Group(item["uid"]))
        if item.get("recurrence_id"):
            group.overrides.append(item)
        else:
            group.master = item
    return list(groups.values())


def _vevent(vevent: IEvent, default_tz: str) -> dict:
    uid = str(vevent.get("uid") or f"import-{utcnow().timestamp()}")[:255]
    start_value = vevent.decoded("dtstart")
    start, tz, all_day = _local_and_zone(start_value, vevent.get("dtstart"), default_tz)
    end_value = vevent.end if ("dtend" in vevent or "duration" in vevent) else None
    if end_value is None:
        end_value = start_value + timedelta(days=1) if all_day else start_value
    end, end_tz, _ = _local_and_zone(end_value, vevent.get("dtend"), tz or default_tz)
    if not all_day and (end_tz or tz) == tz and end <= start:
        end = format_local(naive(parse_local(start)) + timedelta(minutes=30))  # wydarzenie „bez długości”
    status = str(vevent.get("status", "CONFIRMED")).lower()
    busy = "free" if str(vevent.get("transp", "OPAQUE")).upper() == "TRANSPARENT" else "busy"
    if str(vevent.get("x-microsoft-cdo-busystatus", "")).upper() == "OOF":
        busy = "oof"
    klass = str(vevent.get("class", "")).upper()
    rrules = vevent.get("rrule")
    if isinstance(rrules, list):
        rrules = rrules[0] if rrules else None
    categories = vevent.categories if hasattr(vevent, "categories") else []
    item = {
        "uid": uid,
        "summary": _text(vevent, "summary", 500) or "(bez tytułu)",
        "description": _text(vevent, "description", 20000),
        "location": _text(vevent, "location", 500),
        "url": _text(vevent, "url", 1000),
        "status": status if status in events.STATUS else "confirmed",
        "busy": busy,
        "privacy": "private" if klass in ("PRIVATE", "CONFIDENTIAL") else ("public" if klass == "PUBLIC" else "default"),
        "all_day": all_day,
        "start": start,
        "end": end,
        "tz": tz,
        "end_tz": end_tz if end_tz and end_tz != tz else "",
        "rrule": rrules.to_ical().decode() if rrules is not None else None,
        "rdates": _dates(vevent, "rdate", tz, all_day),
        "exdates": _dates(vevent, "exdate", tz, all_day),
        "reminders": _reminders(vevent),
        "attendees": _people(vevent),
        "category": str(categories[0]) if categories else None,
        "extra": {k: v.to_ical().decode() for k, v in vevent.items() if k.startswith("X-") and not k.startswith(OWN_X) and k != "X-MICROSOFT-CDO-BUSYSTATUS" and hasattr(v, "to_ical")},
        "shift_marker": "X-ASYSTENT-SHIFT-RULE" in vevent,
    }
    rid = vevent.get("recurrence-id")
    if rid is not None:
        rid_value, _, _ = _local_and_zone(rid.dt, rid, tz or default_tz)
        item["recurrence_id"] = rid_value[:10] if all_day else rid_value
    return item


def _category_id(db: Session, name: str | None) -> int | None:
    if not name:
        return None
    row = db.scalar(select(EventCategory).where(EventCategory.name == name[:60]))
    return row.id if row else None


def _event_data(db: Session, calendar_id: int, item: dict) -> dict:
    data = {k: item[k] for k in ("summary", "description", "location", "url", "status", "busy", "privacy", "all_day", "start", "end", "tz", "end_tz", "rrule", "rdates", "exdates", "attendees", "extra")}
    data["calendar_id"] = calendar_id
    data["reminders"] = item["reminders"]
    data["category_id"] = _category_id(db, item.get("category"))
    return data


def upsert_group(db: Session, calendar_id: int, group: Group, changes: Changes, dav_name: str | None = None) -> Event:
    """Zapisuje grupę jak „zastąp zasób”: seria + dokładnie te wyjątki, które są w pliku.

    Najpierw sprawdza wszystkie części (błąd = nic nie zapisane), dopiero potem zapisuje.
    """
    if group.master is None:
        raise IcalError(f"wydarzenie {group.uid}: brak głównego wpisu (tylko wyjątki)")
    master = db.scalar(select(Event).where(Event.calendar_id == calendar_id, Event.uid == group.uid, Event.parent_id.is_(None)))
    data = _event_data(db, calendar_id, group.master)
    if master is not None and master.shift_rule and group.master.get("shift_marker"):
        # Cykl wg grafiku: daty z telefonu to tylko podgląd, zostawiamy regułę (zmieniają się tytuł, opis itd.).
        data.update({"rrule": None, "rdates": [], "exdates": master.exdates, "start": master.start_local, "end": master.end_local, "shift_rule": master.shift_rule})
    values = events.clean(db, data)
    overrides = {item["recurrence_id"]: item for item in group.overrides}  # powtórzony RECURRENCE-ID: wygrywa ostatni
    override_values = {rid: events.clean(db, {**_event_data(db, calendar_id, item), "rrule": None, "rdates": [], "exdates": []}) for rid, item in overrides.items()}

    if master is None:
        master = events._store(db, changes, values, uid=group.uid, dav_name=dav_name)
    else:
        extra = {"deleted_at": None} if master.deleted_at is not None else {}
        if dav_name:
            extra["dav_name"] = dav_name
        events._apply(db, changes, master, {**values, **extra})
    existing = {o.recurrence_id: o for o in db.scalars(select(Event).where(Event.parent_id == master.id))}
    for rid, value in override_values.items():
        if rid in existing:
            events._apply(db, changes, existing[rid], {**value, "deleted_at": None})
        else:
            events._store(db, changes, value, uid=group.uid, parent_id=master.id, recurrence_id=rid)
    for rid, override in existing.items():
        if rid not in override_values:
            changes.delete("cal.event", override)
    return master


def import_ics(db: Session, calendar_id: int, data: bytes | str, source: str = "user") -> dict:
    """Import pliku .ics do kalendarza: nowe UID są dodawane, istniejące aktualizowane. Jedno „Cofnij” cofa całość."""
    calendar = events.get_calendar(db, calendar_id)
    groups = parse(data, calendar.timezone)
    changes = Changes(db, f"Import .ics do kalendarza {calendar.name}", source)
    counts: dict = {"events": 0, "skipped": 0, "errors": []}
    for group in groups:
        try:
            upsert_group(db, calendar_id, group, changes)
            counts["events"] += 1
        except (events.EventError, IcalError) as error:
            counts["skipped"] += 1
            name = group.master.get("summary", group.uid) if group.master else group.uid
            counts["errors"].append(f"{name}: {error}"[:300])
    db.commit()
    counts["errors"] = counts["errors"][:20]
    return counts
