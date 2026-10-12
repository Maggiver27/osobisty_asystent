"""API grafiku zmian (etap 1)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from shift_planner import TEMPLATES, to_ics

from ..models import LeaveAllowance, PayRule, ShiftCalendar
from ..services import shifts
from .deps import get_db, require_session

router = APIRouter(prefix="/api/shifts", tags=["grafik"], dependencies=[Depends(require_session)])
public = APIRouter(tags=["grafik"])

Kind = Literal["work", "on_call", "training", "leave", "sick", "off"]
HHMM = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class WeekdayTimes(BaseModel):
    weekday: int = Field(ge=1, le=7)
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")


class ShiftTypeIn(BaseModel):
    code: str = Field(pattern=r"^[A-Z]$")
    name: str = Field(min_length=1, max_length=60)
    kind: Kind = "work"
    start: str | None = HHMM
    end: str | None = HHMM
    break_minutes: int = Field(default=0, ge=0, le=600)
    break_paid: bool = False
    color: str = Field(default="#2f80ed", max_length=20)
    icon: str = Field(default="", max_length=30)
    alarm_minutes: int | None = Field(default=None, ge=0, le=24 * 60)
    weekday_times: list[WeekdayTimes] = []
    rate: float | None = Field(default=None, ge=0)


class ShiftTypePatch(BaseModel):
    code: str | None = Field(default=None, pattern=r"^[A-Z]$")
    name: str | None = Field(default=None, min_length=1, max_length=60)
    kind: Kind | None = None
    start: str | None = HHMM
    end: str | None = HHMM
    break_minutes: int | None = Field(default=None, ge=0, le=600)
    break_paid: bool | None = None
    color: str | None = Field(default=None, max_length=20)
    icon: str | None = Field(default=None, max_length=30)
    alarm_minutes: int | None = Field(default=None, ge=0, le=24 * 60)
    weekday_times: list[WeekdayTimes] | None = None
    rate: float | None = Field(default=None, ge=0)


class CalendarIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    owner: Literal["me", "other"] = "me"
    color: str = Field(default="#38bdf8", max_length=20)
    timezone: str = "Europe/London"
    holiday_region: Literal["england-and-wales", "poland", "none"] = "england-and-wales"


class CalendarPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    owner: Literal["me", "other"] | None = None
    color: str | None = Field(default=None, max_length=20)
    timezone: str | None = None
    holiday_region: Literal["england-and-wales", "poland", "none"] | None = None
    sort_order: int | None = None


class SetupIn(BaseModel):
    calendar: CalendarIn
    types: list[ShiftTypeIn]
    pattern: str | None = None
    anchor: date | None = None
    valid_from: date | None = None


class PatternIn(BaseModel):
    pattern: str = Field(min_length=1, max_length=200)
    anchor: date
    valid_from: date
    note: str = Field(default="", max_length=200)


class PreviewIn(BaseModel):
    pattern: str
    types: list[ShiftTypeIn]
    anchor: date
    start: date
    days: int = Field(default=56, ge=1, le=400)
    timezone: str = "Europe/London"


class OverrideBody(BaseModel):
    first: date
    last: date | None = None
    code: str = Field(pattern=r"^[A-Z]$")
    mode: Literal["replace", "add"] = "replace"
    start: str | None = HHMM
    end: str | None = HHMM
    note: str = Field(default="", max_length=200)
    swap: Literal["took", "gave"] | None = None
    counterpart: str = Field(default="", max_length=80)


class NoteIn(BaseModel):
    text: str = Field(default="", max_length=5000)
    reminder_time: str | None = HHMM


class PayRuleIn(BaseModel):
    valid_from: date
    currency: str = Field(default="GBP", min_length=3, max_length=3)
    base_rate: float = Field(ge=0)
    night_start: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    night_end: str = Field(default="06:00", pattern=r"^\d{2}:\d{2}$")
    night_multiplier: float = Field(default=1.0, ge=0, le=10)
    weekend_multiplier: float = Field(default=1.0, ge=0, le=10)
    holiday_multiplier: float = Field(default=1.0, ge=0, le=10)
    overtime_multiplier: float = Field(default=1.0, ge=0, le=10)


class AllowanceIn(BaseModel):
    year_start: date
    unit: Literal["days", "hours"] = "days"
    amount: float = Field(ge=0, le=1000)
    carried_over: float = Field(default=0, ge=-1000, le=1000)
    hours_per_day: float = Field(default=12, gt=0, le=24)


def _dump(model: BaseModel, *, partial: bool = False) -> dict:
    data = model.model_dump(exclude_unset=partial)
    if "weekday_times" in data and data["weekday_times"] is not None:
        data["weekday_times"] = [dict(w) for w in data["weekday_times"]]
    return data


def _errors(fn):
    """Zamienia błędy usługi na odpowiedzi HTTP (422 – dane, 404 – brak obiektu)."""
    try:
        return fn()
    except shifts.ShiftError as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def _calendar_out(db: Session, calendar: ShiftCalendar) -> dict:
    return {
        **shifts.to_dict(calendar),
        "types": [shifts.to_dict(t) for t in shifts.types_of(db, calendar.id)],
        "rosters": [shifts.to_dict(r) for r in shifts.rosters_of(db, calendar.id)],
    }


@router.get("/templates")
def templates() -> list[dict]:
    return [{"key": key, "name": name, "pattern": pattern} for key, (name, pattern) in TEMPLATES.items()]


@router.get("/export.json")
def export_json(db: Session = Depends(get_db)) -> Response:
    """Kopia grafików do pliku (przeniesienie na inny komputer, archiwum)."""
    body = json.dumps(shifts.export_all(db), ensure_ascii=False, indent=1)
    name = f"grafik-{datetime.now(timezone.utc):%Y%m%d}.json"
    return Response(body, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/import.json")
def import_json(data: dict, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: shifts.import_all(db, data))


@router.get("/calendars")
def list_calendars(db: Session = Depends(get_db)) -> list[dict]:
    return [_calendar_out(db, c) for c in shifts.calendars(db)]


@router.post("/setup")
def setup(body: SetupIn, db: Session = Depends(get_db)) -> dict:
    """Kreator: grafik + rodzaje zmian + wzorzec w jednej operacji (cofana jednym „Cofnij”)."""
    calendar = _errors(
        lambda: shifts.create_calendar(db, body.calendar.model_dump(), [_dump(t) for t in body.types], body.pattern, body.anchor, body.valid_from)
    )
    return _calendar_out(db, calendar)


@router.patch("/calendars/{calendar_id}")
def patch_calendar(calendar_id: int, body: CalendarPatch, db: Session = Depends(get_db)) -> dict:
    calendar = _errors(lambda: shifts.update_calendar(db, calendar_id, body.model_dump(exclude_unset=True)))
    return _calendar_out(db, calendar)


@router.delete("/calendars/{calendar_id}")
def delete_calendar(calendar_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: shifts.delete_calendar(db, calendar_id))
    return {"deleted": calendar_id}


@router.post("/calendars/{calendar_id}/types")
def add_type(calendar_id: int, body: ShiftTypeIn, db: Session = Depends(get_db)) -> dict:
    return shifts.to_dict(_errors(lambda: shifts.save_type(db, calendar_id, _dump(body))))


@router.patch("/calendars/{calendar_id}/types/{type_id}")
def patch_type(calendar_id: int, type_id: int, body: ShiftTypePatch, db: Session = Depends(get_db)) -> dict:
    return shifts.to_dict(_errors(lambda: shifts.save_type(db, calendar_id, _dump(body, partial=True), type_id)))


@router.delete("/types/{type_id}")
def delete_type(type_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: shifts.delete_type(db, type_id))
    return {"deleted": type_id}


@router.post("/calendars/{calendar_id}/pattern")
def set_pattern(calendar_id: int, body: PatternIn, db: Session = Depends(get_db)) -> dict:
    return shifts.to_dict(_errors(lambda: shifts.set_pattern(db, calendar_id, body.pattern, body.anchor, body.valid_from, body.note)))


@router.post("/calendars/{calendar_id}/pattern/end")
def end_pattern(calendar_id: int, last_day: date, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: shifts.end_pattern(db, calendar_id, last_day))
    return {"ended": last_day.isoformat()}


@router.post("/preview")
def preview(body: PreviewIn) -> list[dict]:
    return _errors(lambda: shifts.preview(body.pattern, [_dump(t) for t in body.types], body.anchor, body.start, body.days, body.timezone))


@router.post("/calendars/{calendar_id}/overrides")
def add_overrides(calendar_id: int, body: OverrideBody, db: Session = Depends(get_db)) -> list[dict]:
    data = shifts.OverrideIn(body.code, body.mode, body.start, body.end, body.note, body.swap, body.counterpart)
    rows = _errors(lambda: shifts.add_overrides(db, calendar_id, body.first, body.last or body.first, data))
    return [shifts.to_dict(r) for r in rows]


@router.delete("/overrides/{override_id}")
def delete_override(override_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: shifts.delete_override(db, override_id))
    return {"deleted": override_id}


@router.delete("/calendars/{calendar_id}/days/{day}")
def clear_day(calendar_id: int, day: date, db: Session = Depends(get_db)) -> dict:
    return {"removed": _errors(lambda: shifts.clear_day(db, calendar_id, day))}


@router.get("/schedule")
def schedule(request: Request, start: date, end: date, calendars: str | None = None, db: Session = Depends(get_db)) -> dict:
    ids = [int(x) for x in calendars.split(",") if x] if calendars else None
    return _errors(lambda: shifts.schedule(db, request.app.state.holidays, start, end, ids))


@router.get("/now")
def now(db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: shifts.now_and_next(db, datetime.now(timezone.utc)))


@router.put("/notes/{day}")
def put_note(day: date, body: NoteIn, db: Session = Depends(get_db)) -> dict:
    row = _errors(lambda: shifts.save_note(db, day, body.text, body.reminder_time))
    return shifts.to_dict(row) if row else {"deleted": day.isoformat()}


@router.get("/calendars/{calendar_id}/stats")
def stats(request: Request, calendar_id: int, start: date, end: date, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: shifts.stats(db, request.app.state.holidays, calendar_id, start, end))


@router.get("/calendars/{calendar_id}/stats.csv")
def stats_csv(request: Request, calendar_id: int, start: date, end: date, db: Session = Depends(get_db)) -> Response:
    """Raport dzień po dniu do arkusza (CSV, separator ; dla polskiego Excela)."""
    data = _errors(lambda: shifts.schedule(db, request.app.state.holidays, start, end, [calendar_id]))
    lines = ["data;kod;zmiana;rodzaj;początek;koniec;minuty;minuty pracy;notatka"]
    for day in data["days"]:
        for s in day["shifts"]:
            fmt = lambda iso: datetime.fromisoformat(iso).strftime("%H:%M") if iso else ""  # noqa: E731
            note = s["note"].replace(";", ",")
            lines.append(f"{day['date']};{s['code']};{s['name']};{s['kind']};{fmt(s['start'])};{fmt(s['end'])};{s['minutes']};{s['worked_minutes']};{note}")
    body = "﻿" + "\r\n".join(lines) + "\r\n"  # BOM: Excel poprawnie pokaże polskie znaki
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="grafik-{start}-{end}.csv"'})


@router.get("/calendars/{calendar_id}/pay-rules")
def pay_rules(calendar_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(PayRule).where(PayRule.calendar_id == calendar_id).order_by(PayRule.valid_from))
    return [shifts.to_dict(r) for r in rows]


@router.put("/calendars/{calendar_id}/pay-rules")
def put_pay_rule(calendar_id: int, body: PayRuleIn, db: Session = Depends(get_db)) -> dict:
    return shifts.to_dict(_errors(lambda: shifts.save_pay_rule(db, calendar_id, body.model_dump())))


@router.delete("/pay-rules/{rule_id}")
def delete_pay_rule(rule_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: shifts.delete_pay_rule(db, rule_id))
    return {"deleted": rule_id}


@router.get("/calendars/{calendar_id}/leave")
def leave(calendar_id: int, on: date | None = None, db: Session = Depends(get_db)) -> dict:
    calendar = _errors(lambda: shifts.get_calendar(db, calendar_id))
    day = on or datetime.now(ZoneInfo(calendar.timezone)).date()
    allowances = db.scalars(select(LeaveAllowance).where(LeaveAllowance.calendar_id == calendar_id).order_by(LeaveAllowance.year_start))
    return {"status": _errors(lambda: shifts.leave_status(db, calendar_id, day)), "allowances": [shifts.to_dict(a) for a in allowances]}


@router.put("/calendars/{calendar_id}/leave")
def put_leave(calendar_id: int, body: AllowanceIn, db: Session = Depends(get_db)) -> dict:
    return shifts.to_dict(_errors(lambda: shifts.save_allowance(db, calendar_id, body.model_dump())))


@router.get("/calendars/{calendar_id}/swaps")
def swaps(calendar_id: int, db: Session = Depends(get_db)) -> list[dict]:
    return shifts.swap_ledger(db, calendar_id)


@router.post("/calendars/{calendar_id}/share")
def share(calendar_id: int, enable: bool = True, db: Session = Depends(get_db)) -> dict:
    token = _errors(lambda: shifts.share_token(db, calendar_id, enable))
    return {"token": token, "path": f"/ics/{token}.ics" if token else None}


@router.get("/history")
def history(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    return shifts.history(db, min(max(limit, 1), 200))


@router.post("/history/{group_id}/undo")
def undo(group_id: str, db: Session = Depends(get_db)) -> dict:
    return {"undo_group": _errors(lambda: shifts.undo(db, group_id))}


def _ics(db: Session, calendar: ShiftCalendar, start: date, end: date) -> str:
    loaded, items = shifts.instances(db, calendar, start, end)
    alarms = {code: row.alarm_minutes for code, row in loaded.types.items()}
    return to_ics(items, calendar_name=calendar.name, alarm_minutes=lambda i: alarms.get(i.shift.code))


@router.get("/calendars/{calendar_id}/export.ics")
def export_ics(calendar_id: int, start: date | None = None, end: date | None = None, db: Session = Depends(get_db)) -> Response:
    calendar = _errors(lambda: shifts.get_calendar(db, calendar_id))
    today = datetime.now(ZoneInfo(calendar.timezone)).date()
    body = _ics(db, calendar, start or today - timedelta(days=30), end or today + timedelta(days=365))
    return Response(body, media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="grafik.ics"'})


@public.get("/ics/{token}.ics", include_in_schema=False)
def shared_ics(token: str, db: Session = Depends(get_db)) -> Response:
    """Subskrypcja grafiku (np. dla partnera albo kalendarza telefonu): tylko odczyt, link da się unieważnić."""
    calendar = db.scalar(select(ShiftCalendar).where(ShiftCalendar.share_token == token)) if token else None
    if calendar is None:
        raise HTTPException(404, "link nieważny")
    today = datetime.now(ZoneInfo(calendar.timezone)).date()
    body = _ics(db, calendar, today - timedelta(days=30), today + timedelta(days=365))
    return Response(body, media_type="text/calendar; charset=utf-8")
