"""Grafik zmian: dane w bazie + obliczenia rdzenia shift_planner.

Każda zmiana danych trafia do change_log (grupa = jedna operacja), więc da się ją cofnąć.
"""

from __future__ import annotations

import secrets
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import Date as SADate
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from shift_planner import Kind, Override, OverrideMode, RotationPattern, Roster, ShiftInstance, ShiftType, expand, rest_violations
from shift_planner.models import OFF

from ..models import (
    ChangeLog,
    DayNote,
    LeaveAllowance,
    PayRule,
    RosterRow,
    ShiftCalendar,
    ShiftOverrideRow,
    ShiftTypeRow,
    UTCDateTime,
    utcnow,
)
from .holidays import HolidayService

ENTITIES = {
    "calendar": ShiftCalendar,
    "type": ShiftTypeRow,
    "roster": RosterRow,
    "override": ShiftOverrideRow,
    "note": DayNote,
    "pay": PayRule,
    "leave": LeaveAllowance,
}


class ShiftError(ValueError):
    pass


# --- serializacja i dziennik zmian -----------------------------------------------------------------


def to_dict(row) -> dict:
    out = {}
    for column in sa_inspect(type(row)).columns:
        value = getattr(row, column.key)
        if isinstance(value, (date, datetime)):
            value = value.isoformat()
        out[column.key] = value
    return out


def _from_dict(model, data: dict) -> dict:
    values = {}
    for column in sa_inspect(model).columns:
        if column.key not in data:
            continue
        value = data[column.key]
        if value is not None and isinstance(column.type, UTCDateTime):
            value = datetime.fromisoformat(value)
        elif value is not None and isinstance(column.type, SADate):
            value = date.fromisoformat(value)
        values[column.key] = value
    return values


class Changes:
    """Jedna operacja użytkownika: zbiera wpisy dziennika pod wspólnym group_id."""

    def __init__(self, db: Session, summary: str, source: str = "user"):
        self.db = db
        self.summary = summary
        self.source = source
        self.group_id = str(uuid.uuid4())

    def _log(self, entity: str, entity_id: int, action: str, before: dict | None, after: dict | None) -> None:
        self.db.add(
            ChangeLog(
                group_id=self.group_id,
                entity=entity,
                entity_id=entity_id,
                action=action,
                before=before,
                after=after,
                summary=self.summary,
                source=self.source,
                at=utcnow(),
            )
        )

    def create(self, entity: str, row):
        self.db.add(row)
        self.db.flush()
        self._log(entity, row.id, "create", None, to_dict(row))
        return row

    def update(self, entity: str, row, values: dict):
        before = to_dict(row)
        for key, value in values.items():
            setattr(row, key, value)
        self.db.flush()
        self._log(entity, row.id, "update", before, to_dict(row))
        return row

    def delete(self, entity: str, row) -> None:
        self._log(entity, row.id, "delete", to_dict(row), None)
        self.db.delete(row)
        self.db.flush()


def history(db: Session, limit: int = 100) -> list[dict]:
    rows = list(db.scalars(select(ChangeLog).order_by(ChangeLog.id.desc()).limit(limit * 5)))
    groups: dict[str, dict] = {}
    for row in rows:
        group = groups.setdefault(
            row.group_id,
            {"group_id": row.group_id, "summary": row.summary, "source": row.source, "at": row.at.isoformat(), "undone": row.undone, "changes": 0},
        )
        group["changes"] += 1
    return list(groups.values())[:limit]


def undo(db: Session, group_id: str) -> str:
    rows = list(db.scalars(select(ChangeLog).where(ChangeLog.group_id == group_id).order_by(ChangeLog.id.desc())))
    if not rows:
        raise ShiftError("nie ma takiej zmiany")
    if rows[0].undone:
        raise ShiftError("ta zmiana jest już cofnięta")
    changes = Changes(db, f"Cofnięto: {rows[0].summary}", "undo")
    for row in rows:  # od najnowszej, żeby zależności wracały w dobrej kolejności
        model = ENTITIES[row.entity]
        current = db.get(model, row.entity_id)
        if row.action == "create" and current is not None:
            changes.delete(row.entity, current)
        elif row.action == "delete" and current is None:
            changes.create(row.entity, model(**_from_dict(model, row.before)))
        elif row.action == "update" and current is not None:
            changes.update(row.entity, current, _from_dict(model, row.before))
        row.undone = True
    db.commit()
    return changes.group_id


# --- walidacja wejścia ----------------------------------------------------------------------------


def _hhmm(value: str | None) -> time | None:
    if value in (None, ""):
        return None
    try:
        return time.fromisoformat(value)
    except ValueError as error:
        raise ShiftError(f"nieprawidłowa godzina: {value!r}") from error


def _planner_type(row: ShiftTypeRow) -> ShiftType:
    try:
        return ShiftType(
            code=row.code,
            name=row.name,
            start=_hhmm(row.start),
            end=_hhmm(row.end),
            break_minutes=row.break_minutes,
            kind=Kind(row.kind),
            break_paid=row.break_paid,
            weekday_times=tuple((int(w["weekday"]), _hhmm(w["start"]), _hhmm(w["end"])) for w in row.weekday_times or []),
        )
    except (ValueError, KeyError) as error:
        raise ShiftError(str(error)) from error


def _check_type(values: dict) -> None:
    _planner_type(ShiftTypeRow(**{"break_minutes": 0, "break_paid": False, "weekday_times": [], **values}))
    if values.get("code") == OFF and values.get("kind", "off") != "off":
        raise ShiftError("kod O jest zarezerwowany dla dnia wolnego")


def _check_pattern(pattern: str, codes: set[str]) -> RotationPattern:
    try:
        parsed = RotationPattern.parse(pattern, pattern)
    except ValueError as error:
        raise ShiftError(str(error)) from error
    missing = sorted(set(parsed.cycle) - codes - {OFF})
    if missing:
        raise ShiftError(f"wzorzec używa niezdefiniowanych zmian: {', '.join(missing)}")
    return parsed


# --- operacje na danych ---------------------------------------------------------------------------


def calendars(db: Session) -> list[ShiftCalendar]:
    return list(db.scalars(select(ShiftCalendar).order_by(ShiftCalendar.sort_order, ShiftCalendar.id)))


def get_calendar(db: Session, calendar_id: int) -> ShiftCalendar:
    calendar = db.get(ShiftCalendar, calendar_id)
    if calendar is None:
        raise LookupError("nie ma takiego grafiku")
    return calendar


def types_of(db: Session, calendar_id: int) -> list[ShiftTypeRow]:
    return list(db.scalars(select(ShiftTypeRow).where(ShiftTypeRow.calendar_id == calendar_id).order_by(ShiftTypeRow.sort_order, ShiftTypeRow.id)))


def rosters_of(db: Session, calendar_id: int) -> list[RosterRow]:
    return list(db.scalars(select(RosterRow).where(RosterRow.calendar_id == calendar_id).order_by(RosterRow.valid_from)))


def create_calendar(db: Session, values: dict, types: list[dict], pattern: str | None, anchor: date | None, valid_from: date | None) -> ShiftCalendar:
    """Tworzy grafik z rodzajami zmian i (opcjonalnie) pierwszym wzorcem — kreator w panelu."""
    _validate_calendar(values)
    codes = set()
    for t in types:
        _check_type(t)
        if t["code"] in codes:
            raise ShiftError(f"powtórzony kod zmiany {t['code']}")
        codes.add(t["code"])
    if pattern:
        if anchor is None:
            raise ShiftError("podaj dzień, w którym zaczyna się cykl")
        _check_pattern(pattern, codes)
    changes = Changes(db, f"Nowy grafik: {values['name']}")
    calendar = changes.create("calendar", ShiftCalendar(**values, created_at=utcnow()))
    for order, t in enumerate(types):
        changes.create("type", ShiftTypeRow(calendar_id=calendar.id, sort_order=order, **t))
    if pattern:
        start = valid_from or anchor
        changes.create("roster", RosterRow(calendar_id=calendar.id, pattern=pattern, anchor=anchor, valid_from=start, created_at=utcnow()))
    db.commit()
    return calendar


def _validate_calendar(values: dict) -> None:
    if "timezone" in values:
        try:
            ZoneInfo(values["timezone"])
        except (KeyError, ValueError) as error:
            raise ShiftError("nieznana strefa czasowa") from error
    if values.get("holiday_region") not in (None, "england-and-wales", "poland", "none"):
        raise ShiftError("nieznany region świąt")


def update_calendar(db: Session, calendar_id: int, values: dict) -> ShiftCalendar:
    calendar = get_calendar(db, calendar_id)
    _validate_calendar(values)
    Changes(db, f"Zmiana grafiku: {calendar.name}").update("calendar", calendar, values)
    db.commit()
    return calendar


def delete_calendar(db: Session, calendar_id: int) -> None:
    calendar = get_calendar(db, calendar_id)
    changes = Changes(db, f"Usunięto grafik: {calendar.name}")
    # Dzieci logujemy osobno, żeby „Cofnij” odtworzyło cały grafik.
    for model, entity in ((ShiftOverrideRow, "override"), (RosterRow, "roster"), (ShiftTypeRow, "type"), (PayRule, "pay"), (LeaveAllowance, "leave")):
        for row in db.scalars(select(model).where(model.calendar_id == calendar_id)):
            changes.delete(entity, row)
    changes.delete("calendar", calendar)
    db.commit()


def save_type(db: Session, calendar_id: int, values: dict, type_id: int | None = None) -> ShiftTypeRow:
    get_calendar(db, calendar_id)
    existing = db.get(ShiftTypeRow, type_id) if type_id else None
    if type_id and (existing is None or existing.calendar_id != calendar_id):
        raise LookupError("nie ma takiego rodzaju zmiany")
    merged = {**(to_dict(existing) if existing else {}), **values}
    merged.pop("id", None)
    merged.pop("calendar_id", None)
    merged.pop("sort_order", None)
    _check_type(merged)
    clash = db.scalar(select(ShiftTypeRow).where(ShiftTypeRow.calendar_id == calendar_id, ShiftTypeRow.code == merged["code"]))
    if clash is not None and clash is not existing:
        raise ShiftError(f"kod {merged['code']} jest już zajęty")
    if existing and merged["code"] != existing.code and _code_in_use(db, calendar_id, existing.code):
        raise ShiftError("nie można zmienić kodu używanego we wzorcu lub wyjątkach")
    if existing:
        row = Changes(db, f"Zmiana rodzaju zmiany: {merged['name']}").update("type", existing, values)
    else:
        order = len(types_of(db, calendar_id))
        row = Changes(db, f"Nowy rodzaj zmiany: {merged['name']}").create("type", ShiftTypeRow(calendar_id=calendar_id, sort_order=order, **merged))
    db.commit()
    return row


def _code_in_use(db: Session, calendar_id: int, code: str) -> bool:
    in_patterns = any(code in RotationPattern.parse("x", r.pattern).cycle for r in rosters_of(db, calendar_id))
    in_overrides = db.scalar(select(ShiftOverrideRow.id).where(ShiftOverrideRow.calendar_id == calendar_id, ShiftOverrideRow.code == code).limit(1))
    return in_patterns or in_overrides is not None


def delete_type(db: Session, type_id: int) -> None:
    row = db.get(ShiftTypeRow, type_id)
    if row is None:
        raise LookupError("nie ma takiego rodzaju zmiany")
    if _code_in_use(db, row.calendar_id, row.code):
        raise ShiftError("ten rodzaj zmiany jest używany we wzorcu lub wyjątkach")
    Changes(db, f"Usunięto rodzaj zmiany: {row.name}").delete("type", row)
    db.commit()


def set_pattern(db: Session, calendar_id: int, pattern: str, anchor: date, valid_from: date, note: str = "") -> RosterRow:
    """Nowy wzorzec od daty valid_from. Wcześniejsze wersje kończą się dzień wcześniej, późniejsze znikają."""
    get_calendar(db, calendar_id)
    _check_pattern(pattern, {t.code for t in types_of(db, calendar_id)})
    changes = Changes(db, f"Wzorzec {pattern} od {valid_from:%d.%m.%Y}")
    for roster in rosters_of(db, calendar_id):
        if roster.valid_from >= valid_from:
            changes.delete("roster", roster)
        elif roster.valid_to is None or roster.valid_to >= valid_from:
            changes.update("roster", roster, {"valid_to": valid_from - timedelta(days=1)})
    row = changes.create("roster", RosterRow(calendar_id=calendar_id, pattern=pattern, anchor=anchor, valid_from=valid_from, note=note, created_at=utcnow()))
    db.commit()
    return row


def end_pattern(db: Session, calendar_id: int, last_day: date) -> None:
    """Kończy grafik w danym dniu (np. zmiana pracy); dalej tylko wyjątki dodane ręcznie."""
    changes = Changes(db, f"Koniec grafiku {last_day:%d.%m.%Y}")
    for roster in rosters_of(db, calendar_id):
        if roster.valid_from > last_day:
            changes.delete("roster", roster)
        elif roster.valid_to is None or roster.valid_to > last_day:
            changes.update("roster", roster, {"valid_to": last_day})
    db.commit()


@dataclass
class OverrideIn:
    code: str
    mode: str = "replace"
    start: str | None = None
    end: str | None = None
    note: str = ""
    swap: str | None = None
    counterpart: str = ""


def add_overrides(db: Session, calendar_id: int, first: date, last: date, data: OverrideIn) -> list[ShiftOverrideRow]:
    """Wyjątek na dzień albo zakres dni (np. urlop 24–31.12). Zamiana zastępuje poprzednią zamianę w tym dniu."""
    if last < first or (last - first).days > 366:
        raise ShiftError("nieprawidłowy zakres dni")
    if data.mode not in ("replace", "add"):
        raise ShiftError("tryb: replace albo add")
    if data.swap not in (None, "took", "gave"):
        raise ShiftError("zamiana: took albo gave")
    codes = {t.code: t for t in types_of(db, calendar_id)}
    if data.code not in codes and data.code != OFF:
        raise ShiftError(f"nieznany kod zmiany {data.code}")
    try:
        Override(first, data.code, start=_hhmm(data.start), end=_hhmm(data.end))
    except ValueError as error:
        raise ShiftError(str(error)) from error
    if data.mode == "add" and not (data.start or (data.code in codes and codes[data.code].start)):
        raise ShiftError("dodatkowa zmiana musi mieć godziny")
    label = data.note or ("nadgodziny" if data.mode == "add" else data.code)
    changes = Changes(db, f"Wyjątek {label}: {first:%d.%m}" + (f"–{last:%d.%m}" if last != first else ""))
    rows = []
    day = first
    while day <= last:
        if data.mode == "replace":
            for old in db.scalars(select(ShiftOverrideRow).where(ShiftOverrideRow.calendar_id == calendar_id, ShiftOverrideRow.day == day, ShiftOverrideRow.mode == "replace")):
                changes.delete("override", old)
        rows.append(
            changes.create(
                "override",
                ShiftOverrideRow(
                    calendar_id=calendar_id,
                    day=day,
                    code=data.code,
                    mode=data.mode,
                    start=data.start or None,
                    end=data.end or None,
                    note=data.note,
                    swap=data.swap,
                    counterpart=data.counterpart,
                    created_at=utcnow(),
                ),
            )
        )
        day += timedelta(days=1)
    db.commit()
    return rows


def delete_override(db: Session, override_id: int) -> None:
    row = db.get(ShiftOverrideRow, override_id)
    if row is None:
        raise LookupError("nie ma takiego wyjątku")
    Changes(db, f"Usunięto wyjątek {row.code}: {row.day:%d.%m}").delete("override", row)
    db.commit()


def clear_day(db: Session, calendar_id: int, day: date) -> int:
    """Przywraca dzień do wzorca (usuwa wszystkie wyjątki tego dnia)."""
    rows = list(db.scalars(select(ShiftOverrideRow).where(ShiftOverrideRow.calendar_id == calendar_id, ShiftOverrideRow.day == day)))
    if rows:
        changes = Changes(db, f"Dzień {day:%d.%m} wg wzorca")
        for row in rows:
            changes.delete("override", row)
        db.commit()
    return len(rows)


def save_note(db: Session, day: date, text: str, reminder_time: str | None) -> DayNote | None:
    _hhmm(reminder_time)
    row = db.scalar(select(DayNote).where(DayNote.day == day))
    changes = Changes(db, f"Notatka {day:%d.%m}")
    if not text.strip():
        if row:
            changes.delete("note", row)
            db.commit()
        return None
    if row:
        changes.update("note", row, {"text": text, "reminder_time": reminder_time or None, "updated_at": utcnow()})
    else:
        row = changes.create("note", DayNote(day=day, text=text, reminder_time=reminder_time or None, updated_at=utcnow()))
    db.commit()
    return row


def save_pay_rule(db: Session, calendar_id: int, values: dict) -> PayRule:
    get_calendar(db, calendar_id)
    for key in ("night_start", "night_end"):
        _hhmm(values.get(key))
    if values.get("base_rate", 0) < 0:
        raise ShiftError("stawka nie może być ujemna")
    existing = db.scalar(select(PayRule).where(PayRule.calendar_id == calendar_id, PayRule.valid_from == values["valid_from"]))
    changes = Changes(db, f"Stawki od {values['valid_from']:%d.%m.%Y}")
    row = changes.update("pay", existing, values) if existing else changes.create("pay", PayRule(calendar_id=calendar_id, **values))
    db.commit()
    return row


def delete_pay_rule(db: Session, rule_id: int) -> None:
    row = db.get(PayRule, rule_id)
    if row is None:
        raise LookupError("nie ma takich stawek")
    Changes(db, f"Usunięto stawki od {row.valid_from:%d.%m.%Y}").delete("pay", row)
    db.commit()


def save_allowance(db: Session, calendar_id: int, values: dict) -> LeaveAllowance:
    get_calendar(db, calendar_id)
    if values.get("unit") not in ("days", "hours"):
        raise ShiftError("jednostka: days albo hours")
    existing = db.scalar(select(LeaveAllowance).where(LeaveAllowance.calendar_id == calendar_id, LeaveAllowance.year_start == values["year_start"]))
    changes = Changes(db, f"Pula urlopu od {values['year_start']:%d.%m.%Y}")
    row = changes.update("leave", existing, values) if existing else changes.create("leave", LeaveAllowance(calendar_id=calendar_id, **values))
    db.commit()
    return row


def share_token(db: Session, calendar_id: int, enable: bool) -> str | None:
    calendar = get_calendar(db, calendar_id)
    token = secrets.token_urlsafe(24) if enable else None
    Changes(db, "Udostępnianie grafiku " + ("włączone" if enable else "wyłączone")).update("calendar", calendar, {"share_token": token})
    db.commit()
    return token


# --- obliczenia ------------------------------------------------------------------------------------


@dataclass
class Loaded:
    calendar: ShiftCalendar
    types: dict[str, ShiftTypeRow]
    rosters: list[Roster]
    overrides: list[Override]
    override_rows: dict[int, ShiftOverrideRow]


def load(db: Session, calendar: ShiftCalendar, start: date, end: date) -> Loaded:
    type_rows = types_of(db, calendar.id)
    planner_types = tuple(_planner_type(t) for t in type_rows)
    rosters = []
    for row in rosters_of(db, calendar.id):
        try:
            pattern = RotationPattern.parse(row.pattern, row.pattern)
            rosters.append(Roster(f"{calendar.id}:{row.id}", pattern, planner_types, row.anchor, calendar.timezone, row.valid_from, row.valid_to))
        except ValueError as error:
            raise ShiftError(f"wzorzec {row.pattern}: {error}") from error
    override_rows = {
        o.id: o
        for o in db.scalars(
            select(ShiftOverrideRow).where(ShiftOverrideRow.calendar_id == calendar.id, ShiftOverrideRow.day >= start, ShiftOverrideRow.day <= end)
        )
    }
    overrides = [Override(o.day, o.code, OverrideMode(o.mode), o.note, _hhmm(o.start), _hhmm(o.end), ref=o.id) for o in override_rows.values()]
    return Loaded(calendar, {t.code: t for t in type_rows}, rosters, overrides, override_rows)


def instances(db: Session, calendar: ShiftCalendar, start: date, end: date) -> tuple[Loaded, list[ShiftInstance]]:
    loaded = load(db, calendar, start, end)
    # Dni bez wzorca (przed pierwszą wersją) mają tylko wyjątki dodane ręcznie: używamy pustego, „wolnego” wzorca.
    covered = _cover_gaps(loaded, calendar, start, end)
    try:
        items = expand(covered, start, end, loaded.overrides)
    except ValueError as error:
        raise ShiftError(str(error)) from error
    return loaded, items


def _cover_gaps(loaded: Loaded, calendar: ShiftCalendar, start: date, end: date) -> list[Roster]:
    """Uzupełnia okresy bez wzorca wersją „same wolne”, żeby wyjątki (np. pojedyncze zmiany) zawsze działały."""
    types = loaded.rosters[0].shift_types if loaded.rosters else tuple(_planner_type(t) for t in loaded.types.values())
    off = RotationPattern("brak wzorca", (OFF,))
    result: list[Roster] = []
    cursor = min(start, *(r.valid_from for r in loaded.rosters)) if loaded.rosters else start
    for roster in loaded.rosters:
        if roster.valid_from > cursor:
            result.append(Roster(f"{calendar.id}:gap", off, types, cursor, calendar.timezone, cursor, roster.valid_from - timedelta(days=1)))
        result.append(roster)
        if roster.valid_to is None:
            return result
        cursor = roster.valid_to + timedelta(days=1)
    result.append(Roster(f"{calendar.id}:gap", off, types, cursor, calendar.timezone, cursor, None))
    return result


def instance_dict(calendar: ShiftCalendar, loaded: Loaded, item: ShiftInstance) -> dict:
    row = loaded.types.get(item.shift.code)
    override = loaded.override_rows.get(item.ref) if item.ref else None
    return {
        "calendar_id": calendar.id,
        "day": item.day.isoformat(),
        "code": item.shift.code,
        "name": item.shift.name,
        "kind": str(item.kind),
        "color": row.color if row else "#64748b",
        "icon": row.icon if row else "",
        "start": item.start.isoformat() if item.start else None,
        "end": item.end.isoformat() if item.end else None,
        "minutes": int(item.duration.total_seconds() // 60),
        "worked_minutes": int(item.worked.total_seconds() // 60),
        "source": str(item.source),
        "override_id": item.ref,
        "mode": override.mode if override else None,
        "note": item.note,
        "custom_times": bool(override and override.start),
        "swap": override.swap if override else None,
        "counterpart": override.counterpart if override else "",
    }


def schedule(db: Session, holidays: HolidayService, start: date, end: date, calendar_ids: list[int] | None = None) -> dict:
    """Dni z wyliczonymi zmianami wszystkich (albo wybranych) grafików, święta, notatki i ostrzeżenia."""
    if end < start or (end - start).days > 400:
        raise ShiftError("nieprawidłowy zakres dat")
    chosen = [c for c in calendars(db) if calendar_ids is None or c.id in calendar_ids]
    days: dict[str, dict] = {}
    d = start
    while d <= end:
        days[d.isoformat()] = {"date": d.isoformat(), "shifts": [], "holidays": [], "note": None}
        d += timedelta(days=1)
    warnings = []
    regions = set()
    for calendar in chosen:
        loaded, items = instances(db, calendar, start, end)
        for item in items:
            days[item.day.isoformat()]["shifts"].append(instance_dict(calendar, loaded, item))
        if calendar.owner == "me":
            for v in rest_violations(items):
                warnings.append(
                    {
                        "type": "rest",
                        "calendar_id": calendar.id,
                        "day": v.after.day.isoformat(),
                        "rest_minutes": int(v.rest.total_seconds() // 60),
                    }
                )
        if calendar.holiday_region in ("england-and-wales", "poland"):
            regions.add(calendar.holiday_region)
    for h in holidays.between(start, end, sorted(regions or {"england-and-wales"})):
        days[h.day.isoformat()]["holidays"].append(h.as_dict())
    for note in db.scalars(select(DayNote).where(DayNote.day >= start, DayNote.day <= end)):
        days[note.day.isoformat()]["note"] = {"id": note.id, "text": note.text, "reminder_time": note.reminder_time}
    return {"from": start.isoformat(), "to": end.isoformat(), "days": list(days.values()), "warnings": warnings}


def preview(pattern: str, types: list[dict], anchor: date, start: date, days: int, tz: str) -> list[dict]:
    """Podgląd wzorca w kreatorze (bez zapisu)."""
    planner_types = []
    for t in types:
        _check_type(t)
        planner_types.append(_planner_type(ShiftTypeRow(**{"break_minutes": 0, "break_paid": False, "weekday_times": [], **t})))
    parsed = _check_pattern(pattern, {t.code for t in planner_types})
    roster = Roster("preview", parsed, tuple(planner_types), anchor, tz, min(start, anchor))
    colors = {t["code"]: t.get("color", "#2f80ed") for t in types}
    return [
        {"day": i.day.isoformat(), "code": i.shift.code, "name": i.shift.name, "kind": str(i.kind), "color": colors.get(i.shift.code, "#64748b"),
         "start": i.start.isoformat() if i.start else None, "end": i.end.isoformat() if i.end else None}
        for i in expand([roster], start, start + timedelta(days=days - 1))
    ]


# --- statystyki, wypłata, urlop ---------------------------------------------------------------------


def _rule_for(rules: list[PayRule], day: date) -> PayRule | None:
    applicable = [r for r in rules if r.valid_from <= day]
    return applicable[-1] if applicable else None


def _in_window(local: datetime, start: time, end: time) -> bool:
    t = local.time()
    return start <= t < end if start < end else t >= start or t < end


def _pay_for(item: ShiftInstance, rule: PayRule, rate: float, holiday_days: set[date], zone: ZoneInfo, overtime: bool) -> dict:
    """Wynagrodzenie zmiany liczone minuta po minucie (zmiana czasu, północ, okno nocne).

    Dodatki się nie sumują: dla każdej minuty bierzemy najwyższy mnożnik (noc / weekend / święto / nadgodziny).
    Przerwa niepłatna pomniejsza wynik proporcjonalnie.
    """
    night_start, night_end = _hhmm(rule.night_start), _hhmm(rule.night_end)
    minutes = {"base": 0, "night": 0, "weekend": 0, "holiday": 0, "overtime": 0}
    value = 0.0
    cursor = item.start.astimezone(timezone.utc)
    stop = item.end.astimezone(timezone.utc)
    while cursor < stop:
        local = cursor.astimezone(zone)
        options = [("base", 1.0)]
        if _in_window(local, night_start, night_end):
            options.append(("night", rule.night_multiplier))
        if local.weekday() >= 5:
            options.append(("weekend", rule.weekend_multiplier))
        if local.date() in holiday_days:
            options.append(("holiday", rule.holiday_multiplier))
        if overtime:
            options.append(("overtime", rule.overtime_multiplier))
        category, multiplier = max(options, key=lambda o: o[1])
        minutes[category] += 1
        value += rate * multiplier / 60
        cursor += timedelta(minutes=1)
    total = sum(minutes.values())
    paid_share = (item.worked.total_seconds() / 60) / total if total else 0
    return {"value": value * paid_share, "minutes": minutes}


def stats(db: Session, holidays: HolidayService, calendar_id: int, start: date, end: date) -> dict:
    calendar = get_calendar(db, calendar_id)
    loaded, items = instances(db, calendar, start, end)
    zone = ZoneInfo(calendar.timezone)
    regions = [calendar.holiday_region] if calendar.holiday_region in ("england-and-wales", "poland") else []
    holiday_days = {h.day for h in holidays.between(start - timedelta(days=1), end + timedelta(days=1), regions)}
    rules = list(db.scalars(select(PayRule).where(PayRule.calendar_id == calendar_id).order_by(PayRule.valid_from)))
    totals = defaultdict(int)
    pay_value = 0.0
    pay_minutes = defaultdict(int)
    currency = rules[-1].currency if rules else None
    by_code: dict[str, int] = defaultdict(int)
    for item in items:
        by_code[item.shift.code] += 1
        override = loaded.override_rows.get(item.ref) if item.ref else None
        if item.shift.is_work:
            totals["shifts"] += 1
            totals["worked_minutes"] += int(item.worked.total_seconds() // 60)
            local_start = item.start.astimezone(zone)
            if item.shift.crosses_midnight or (override and override.start and override.end and override.end <= override.start):
                totals["nights"] += 1
            if local_start.weekday() >= 5:
                totals["weekend_shifts"] += 1
            if item.day in holiday_days:
                totals["holiday_shifts"] += 1
            if override and override.mode == "add":
                totals["overtime_minutes"] += int(item.worked.total_seconds() // 60)
            rule = _rule_for(rules, item.day)
            if rule:
                type_row = loaded.types.get(item.shift.code)
                rate = type_row.rate if type_row and type_row.rate is not None else rule.base_rate
                result = _pay_for(item, rule, rate, holiday_days, zone, overtime=bool(override and override.mode == "add"))
                pay_value += result["value"]
                for k, v in result["minutes"].items():
                    pay_minutes[k] += v
        elif item.kind is Kind.ON_CALL and item.start:
            totals["on_call_minutes"] += int(item.duration.total_seconds() // 60)
        elif item.kind is Kind.LEAVE:
            totals["leave_days"] += 1
        elif item.kind is Kind.SICK:
            totals["sick_days"] += 1
    return {
        "calendar_id": calendar_id,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "shifts": totals["shifts"],
        "worked_minutes": totals["worked_minutes"],
        "nights": totals["nights"],
        "weekend_shifts": totals["weekend_shifts"],
        "holiday_shifts": totals["holiday_shifts"],
        "overtime_minutes": totals["overtime_minutes"],
        "on_call_minutes": totals["on_call_minutes"],
        "leave_days": totals["leave_days"],
        "sick_days": totals["sick_days"],
        "days_by_code": dict(by_code),
        "pay": {"currency": currency, "gross": round(pay_value, 2), "minutes": dict(pay_minutes)} if rules else None,
    }


def leave_status(db: Session, calendar_id: int, on: date) -> dict | None:
    """Pula urlopu w roku urlopowym zawierającym dzień `on`: przysługuje, wykorzystane, zaplanowane, zostało."""
    calendar = get_calendar(db, calendar_id)
    allowance = db.scalar(
        select(LeaveAllowance).where(LeaveAllowance.calendar_id == calendar_id, LeaveAllowance.year_start <= on).order_by(LeaveAllowance.year_start.desc())
    )
    if allowance is None:
        return None
    start = allowance.year_start
    year_end = date(start.year + 1, start.month, 28 if (start.month, start.day) == (2, 29) else start.day) - timedelta(days=1)
    _, items = instances(db, calendar, allowance.year_start, year_end)
    used = planned = 0.0
    for item in items:
        if item.kind is not Kind.LEAVE:
            continue
        if allowance.unit == "days":
            amount = (item.duration.total_seconds() / 3600 / allowance.hours_per_day) if item.start else 1.0
        else:
            amount = item.duration.total_seconds() / 3600 if item.start else allowance.hours_per_day
        if item.day <= on:
            used += amount
        else:
            planned += amount
    total = allowance.amount + allowance.carried_over
    return {
        "unit": allowance.unit,
        "year_start": allowance.year_start.isoformat(),
        "year_end": year_end.isoformat(),
        "entitlement": allowance.amount,
        "carried_over": allowance.carried_over,
        "used": round(used, 2),
        "planned": round(planned, 2),
        "remaining": round(total - used - planned, 2),
        "allowance_id": allowance.id,
        "hours_per_day": allowance.hours_per_day,
    }


def swap_ledger(db: Session, calendar_id: int) -> list[dict]:
    """Rejestr zamian: dodatnie saldo = ktoś „wisi” Ci zmiany, ujemne = Ty komuś."""
    balance: dict[str, dict] = {}
    rows = db.scalars(select(ShiftOverrideRow).where(ShiftOverrideRow.calendar_id == calendar_id, ShiftOverrideRow.swap.is_not(None)).order_by(ShiftOverrideRow.day))
    for row in rows:
        person = row.counterpart.strip() or "?"
        entry = balance.setdefault(person, {"person": person, "balance": 0, "history": []})
        entry["balance"] += 1 if row.swap == "took" else -1
        entry["history"].append({"day": row.day.isoformat(), "swap": row.swap, "code": row.code})
    return sorted(balance.values(), key=lambda e: -abs(e["balance"]))


def now_and_next(db: Session, now: datetime) -> dict:
    """Bieżąca i najbliższa zmiana (dla chipa w pasku górnym i briefingu) + blok wolnych dni."""
    mine = [c for c in calendars(db) if c.owner == "me"]
    current = upcoming = None
    off_block = None
    for calendar in mine:
        zone = ZoneInfo(calendar.timezone)
        today = now.astimezone(zone).date()
        loaded, items = instances(db, calendar, today - timedelta(days=14), today + timedelta(days=21))
        timed = [i for i in items if i.start and i.kind in (Kind.WORK, Kind.TRAINING, Kind.ON_CALL)]
        for item in timed:
            info = instance_dict(calendar, loaded, item)
            if item.start <= now < item.end and (current is None or item.start < datetime.fromisoformat(current["start"])):
                current = info
            elif item.start > now and (upcoming is None or item.start < datetime.fromisoformat(upcoming["start"])):
                upcoming = info
        if off_block is None:
            off_block = _off_block(items, today)
    return {"current": current, "next": upcoming, "off_block": off_block}


def _off_block(items: list[ShiftInstance], today: date) -> dict | None:
    """„Wolne · dzień 2 z 4”: ciąg dni bez pracy, w którym jest dziś."""
    working = {i.day for i in items if i.shift.is_work or i.kind is Kind.ON_CALL}
    if today in working:
        return None
    start = today
    while start - timedelta(days=1) not in working and (today - start).days < 14:
        start -= timedelta(days=1)
    end = today
    while end + timedelta(days=1) not in working and (end - today).days < 21:
        end += timedelta(days=1)
    return {"day": (today - start).days + 1, "of": (end - start).days + 1, "from": start.isoformat(), "to": end.isoformat()}


# --- eksport i import (JSON) -----------------------------------------------------------------------

EXPORT_FORMAT = "osobisty-asystent/grafik"
_NOT_EXPORTED = {"id", "calendar_id", "created_at", "updated_at", "share_token"}


def _plain(row) -> dict:
    return {k: v for k, v in to_dict(row).items() if k not in _NOT_EXPORTED}


def _values(model, data: dict) -> dict:
    if not isinstance(data, dict):
        raise ShiftError("oczekiwano obiektu")
    return {k: v for k, v in _from_dict(model, data).items() if k not in _NOT_EXPORTED}


def export_all(db: Session) -> dict:
    """Wszystkie grafiki z rodzajami zmian, wzorcami, wyjątkami, stawkami, pulą urlopu i notatkami dnia."""
    out: dict = {"format": EXPORT_FORMAT, "version": 1, "exported_at": utcnow().isoformat(), "calendars": [], "notes": []}
    for calendar in calendars(db):
        by_calendar = lambda model, *order: db.scalars(select(model).where(model.calendar_id == calendar.id).order_by(*order))  # noqa: E731
        out["calendars"].append(
            {
                **_plain(calendar),
                "types": [_plain(t) for t in types_of(db, calendar.id)],
                "rosters": [_plain(r) for r in rosters_of(db, calendar.id)],
                "overrides": [_plain(o) for o in by_calendar(ShiftOverrideRow, ShiftOverrideRow.day, ShiftOverrideRow.id)],
                "pay_rules": [_plain(p) for p in by_calendar(PayRule, PayRule.valid_from)],
                "allowances": [_plain(a) for a in by_calendar(LeaveAllowance, LeaveAllowance.year_start)],
            }
        )
    out["notes"] = [_plain(n) for n in db.scalars(select(DayNote).order_by(DayNote.day))]
    return out


def import_all(db: Session, data: dict) -> dict:
    """Dodaje grafiki z pliku eksportu (istniejące zostają; ta sama nazwa dostaje dopisek). Całość cofa jedno „Cofnij”."""
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        raise ShiftError("to nie jest plik eksportu grafiku")
    if data.get("version") != 1:
        raise ShiftError("nieobsługiwana wersja pliku eksportu")
    changes = Changes(db, "Import grafiku z pliku")
    names = {c.name for c in calendars(db)}
    counts = {"calendars": 0, "overrides": 0, "notes": 0}
    try:
        for item in data.get("calendars", []):
            values = {k: v for k, v in _values(ShiftCalendar, item).items() if k in ("name", "owner", "color", "timezone", "holiday_region", "sort_order")}
            _validate_calendar(values)
            name = str(values.get("name") or "Grafik")[:70]
            while name in names:
                name = f"{name} (import)"[:80]
            names.add(name)
            calendar = changes.create("calendar", ShiftCalendar(**{**values, "name": name}, created_at=utcnow()))
            codes = set()
            for t in item.get("types", []):
                type_values = _values(ShiftTypeRow, t)
                _check_type(type_values)
                changes.create("type", ShiftTypeRow(calendar_id=calendar.id, **type_values))
                codes.add(type_values["code"])
            for r in item.get("rosters", []):
                roster = _values(RosterRow, r)
                _check_pattern(roster["pattern"], codes)
                changes.create("roster", RosterRow(calendar_id=calendar.id, created_at=utcnow(), **roster))
            for o in item.get("overrides", []):
                override = _values(ShiftOverrideRow, o)
                if override["code"] not in codes and override["code"] != OFF:
                    raise ShiftError(f"wyjątek z nieznanym kodem {override['code']}")
                _hhmm(override.get("start"))
                _hhmm(override.get("end"))
                changes.create("override", ShiftOverrideRow(calendar_id=calendar.id, created_at=utcnow(), **override))
                counts["overrides"] += 1
            for p in item.get("pay_rules", []):
                changes.create("pay", PayRule(calendar_id=calendar.id, **_values(PayRule, p)))
            for a in item.get("allowances", []):
                changes.create("leave", LeaveAllowance(calendar_id=calendar.id, **_values(LeaveAllowance, a)))
            counts["calendars"] += 1
        for n in data.get("notes", []):
            note = _values(DayNote, n)
            if db.scalar(select(DayNote).where(DayNote.day == note["day"])) is None:
                changes.create("note", DayNote(updated_at=utcnow(), **note))
                counts["notes"] += 1
        db.commit()
    except ShiftError:
        db.rollback()
        raise
    except (KeyError, TypeError, ValueError, IntegrityError) as error:
        db.rollback()
        raise ShiftError(f"błędny plik eksportu: {error.__class__.__name__}: {error}") from error
    return counts
