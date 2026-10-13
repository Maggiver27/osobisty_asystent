"""API kalendarza (etap 2): kalendarze, wydarzenia, serie, widok z warstwami, kategorie, szablony, .ics."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Calendar, EventCategory, EventTemplate, utcnow
from ..services import agenda, events, ical, meetings, quickadd, settings
from ..services.changes import to_dict
from .deps import get_db, require_session

router = APIRouter(prefix="/api/calendar", tags=["kalendarz"], dependencies=[Depends(require_session)])
public = APIRouter(tags=["kalendarz"])

Scope = Literal["this", "following", "all"]


class CalendarIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = Field(default="#2f80ed", max_length=20)
    timezone: str | None = None
    description: str = Field(default="", max_length=2000)
    group_name: str = Field(default="", max_length=40)
    default_reminders: list[int] = []
    visible: bool = True
    caldav: bool = True


class CalendarPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    color: str | None = Field(default=None, max_length=20)
    timezone: str | None = None
    description: str | None = Field(default=None, max_length=2000)
    group_name: str | None = Field(default=None, max_length=40)
    default_reminders: list[int] | None = None
    visible: bool | None = None
    caldav: bool | None = None
    sort_order: int | None = None
    refresh_minutes: int | None = Field(default=None, ge=15, le=7 * 24 * 60)
    share_mode: Literal["details", "busy"] | None = None


class SubscriptionIn(BaseModel):
    url: str = Field(min_length=8, max_length=1000)
    name: str | None = Field(default=None, max_length=80)
    color: str | None = Field(default=None, max_length=20)
    refresh_minutes: int = Field(default=360, ge=15, le=7 * 24 * 60)


class ImportIn(BaseModel):
    ics: str = Field(max_length=10 * 1024 * 1024)


class CsvIn(BaseModel):
    text: str = Field(max_length=10 * 1024 * 1024)


class SnoozeIn(BaseModel):
    minutes: int = Field(ge=1, le=1440)
    recurrence_id: str = ""


class MeetingIn(BaseModel):
    agenda: list[dict] | None = None
    notes: str | None = Field(default=None, max_length=20000)
    transcript: str | None = Field(default=None, max_length=200000)
    decisions: list[dict] | None = None


class QuickIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    calendar_id: int | None = None


class NamedIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = Field(default="#38bdf8", max_length=20)
    icon: str = Field(default="", max_length=30)
    default_reminders: list[int] | None = None


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    data: dict = {}


def _errors(fn):
    try:
        return fn()
    except (events.EventError, ical.IcalError) as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def _calendar_out(calendar: Calendar) -> dict:
    out = to_dict(calendar)
    out.pop("sync_token", None)
    return out


def _zone(db: Session) -> ZoneInfo:
    return ZoneInfo(settings.get(db, "location.timezone"))


def _moment(value: str, zone: ZoneInfo) -> datetime:
    try:
        return agenda._as_instant(value, zone)
    except ValueError as error:
        raise HTTPException(422, f"nieprawidłowa data: {value}") from error


# --- kalendarze ---------------------------------------------------------------------------------------


@router.get("/calendars")
def list_calendars(db: Session = Depends(get_db)) -> list[dict]:
    events.ensure_default(db, settings.get(db, "location.timezone"))
    return [_calendar_out(c) for c in events.calendars(db)]


@router.post("/calendars")
def create_calendar(body: CalendarIn, db: Session = Depends(get_db)) -> dict:
    values = body.model_dump()
    values["timezone"] = values["timezone"] or settings.get(db, "location.timezone")
    return _calendar_out(_errors(lambda: events.create_calendar(db, values)))


@router.patch("/calendars/{calendar_id}")
def patch_calendar(calendar_id: int, body: CalendarPatch, db: Session = Depends(get_db)) -> dict:
    return _calendar_out(_errors(lambda: events.update_calendar(db, calendar_id, body.model_dump(exclude_unset=True))))


@router.delete("/calendars/{calendar_id}")
def delete_calendar(calendar_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: events.delete_calendar(db, calendar_id))
    return {"deleted": calendar_id}


@router.post("/calendars/{calendar_id}/share")
def share(calendar_id: int, enable: bool = True, db: Session = Depends(get_db)) -> dict:
    import secrets

    calendar = _errors(lambda: events.get_calendar(db, calendar_id))
    calendar.share_token = secrets.token_urlsafe(24) if enable else None
    calendar.sync_token += 1
    db.commit()
    return {"token": calendar.share_token, "path": f"/ics/cal/{calendar.share_token}.ics" if calendar.share_token else None}


@router.get("/calendars/{calendar_id}/export.ics")
def export_ics(calendar_id: int, db: Session = Depends(get_db)) -> Response:
    calendar = _errors(lambda: events.get_calendar(db, calendar_id))
    body = ical.calendar_ics(db, calendar)
    return Response(body, media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="kalendarz-{calendar_id}.ics"'})


@router.get("/export.csv")
def export_csv(start: str, end: str, calendars: str | None = None, db: Session = Depends(get_db)) -> Response:
    zone = _zone(db)
    ids = [int(x) for x in calendars.split(",") if x] if calendars else None
    body = _errors(lambda: agenda.events_csv(db, _moment(start, zone), _moment(end, zone), ids))
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="kalendarz-{start[:10]}-{end[:10]}.csv"'})


@router.post("/calendars/{calendar_id}/import")
def import_ics(calendar_id: int, body: ImportIn, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: ical.import_ics(db, calendar_id, body.ics))


@router.post("/subscriptions")
def subscribe(request: Request, body: SubscriptionIn, db: Session = Depends(get_db)) -> dict:
    transport = getattr(request.app.state, "http_transport", None)
    calendar = _errors(lambda: agenda.create_subscription(db, body.model_dump(), transport))
    return _calendar_out(calendar)


@router.post("/calendars/{calendar_id}/refresh")
def refresh(request: Request, calendar_id: int, db: Session = Depends(get_db)) -> dict:
    calendar = _errors(lambda: events.get_calendar(db, calendar_id))
    if calendar.kind != "subscription":
        raise HTTPException(422, "to nie jest subskrypcja")
    return agenda.refresh_subscription(db, calendar, getattr(request.app.state, "http_transport", None))


# --- widok, wyszukiwanie, statystyki ------------------------------------------------------------------


@router.get("/view")
def view(request: Request, start: str, end: str, calendars: str | None = None, layers: bool = True, db: Session = Depends(get_db)) -> dict:
    zone = _zone(db)
    ids = [int(x) for x in calendars.split(",") if x] if calendars else None
    return _errors(lambda: agenda.view(db, request.app.state.holidays, _moment(start, zone), _moment(end, zone), ids, layers))


@router.get("/search")
def search(q: str, limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    return agenda.search(db, q, min(max(limit, 1), 200))


@router.get("/stats")
def stats(start: str, end: str, db: Session = Depends(get_db)) -> dict:
    zone = _zone(db)
    return _errors(lambda: agenda.stats(db, _moment(start, zone), _moment(end, zone)))


@router.get("/countdowns")
def countdowns(db: Session = Depends(get_db)) -> list[dict]:
    return agenda.countdowns(db)


@router.post("/quick")
def quick(body: QuickIn, db: Session = Depends(get_db)) -> dict:
    """Podgląd szybkiego dodawania: nic nie zapisuje (zapis = POST /events z tymi danymi)."""
    now = datetime.now(_zone(db)).replace(tzinfo=None)
    parsed = quickadd.parse(body.text, now)
    data = quickadd.to_event(parsed, now)
    events.ensure_default(db, settings.get(db, "location.timezone"))
    data["calendar_id"] = body.calendar_id or events.calendars(db)[0].id
    for tag in parsed.tags:
        category = next((c for c in db.scalars(select(EventCategory)) if c.name.casefold() == tag.casefold()), None)
        if category is not None:
            data["category_id"] = category.id
            break
        calendar = next((c for c in events.calendars(db) if c.name.casefold() == tag.casefold()), None)
        if calendar is not None:
            data["calendar_id"] = calendar.id
    problems = []
    if not data["summary"]:
        problems.append("brak tytułu")
    return {"event": data, "recognized": parsed.recognized, "tags": parsed.tags, "problems": problems}


# --- wydarzenia ---------------------------------------------------------------------------------------


@router.post("/calendars/{calendar_id}/import.csv")
def import_csv(calendar_id: int, body: CsvIn, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: agenda.import_events_csv(db, body.text, calendar_id))


@router.post("/events/{event_id}/snooze")
def snooze(event_id: int, body: SnoozeIn, db: Session = Depends(get_db)) -> dict:
    return events.event_dict(db, _errors(lambda: events.snooze_reminder(db, event_id, body.minutes, body.recurrence_id)))


@router.get("/events/{event_id}/meeting")
def get_meeting(event_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: events.get_event(db, event_id))
    return meetings.for_event(db, event_id) or {"event_id": event_id, "agenda": [], "notes": "", "transcript": "", "decisions": []}


@router.put("/events/{event_id}/meeting")
def put_meeting(event_id: int, body: MeetingIn, db: Session = Depends(get_db)) -> dict:
    payload = body.model_dump(exclude_none=True)
    return _errors(lambda: meetings.save(db, event_id, payload))


@router.post("/events/{event_id}/meeting/extract")
def extract_meeting(event_id: int, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: meetings.extract(db, event_id))


@router.post("/events/{event_id}/meeting/accept")
def accept_meeting(event_id: int, db: Session = Depends(get_db)) -> dict:
    return _errors(lambda: meetings.accept(db, event_id))


@router.get("/events/{event_id}")
def get_event(event_id: int, db: Session = Depends(get_db)) -> dict:
    return events.event_dict(db, _errors(lambda: events.get_event(db, event_id)))


@router.post("/events")
def create_event(data: dict, db: Session = Depends(get_db)) -> dict:
    if not data.get("calendar_id"):
        events.ensure_default(db, settings.get(db, "location.timezone"))
        data["calendar_id"] = events.calendars(db)[0].id
    if "reminders" not in data:
        calendar = _errors(lambda: events.get_calendar(db, data["calendar_id"]))
        category = db.get(EventCategory, data["category_id"]) if data.get("category_id") else None
        data["reminders"] = (category.default_reminders if category is not None and category.default_reminders else calendar.default_reminders)
    return events.event_dict(db, _errors(lambda: events.create_event(db, data)))


@router.patch("/events/{event_id}")
def update_event(event_id: int, data: dict, scope: Scope = "all", occurrence: str | None = None, db: Session = Depends(get_db)) -> dict:
    return events.event_dict(db, _errors(lambda: events.update_event(db, event_id, data, scope, occurrence)))


@router.delete("/events/{event_id}")
def delete_event(event_id: int, scope: Scope = "all", occurrence: str | None = None, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: events.delete_event(db, event_id, scope, occurrence))
    return {"deleted": event_id}


@router.get("/trash")
def trash(db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": e.id, "summary": e.summary, "start": e.start_local, "calendar_id": e.calendar_id, "deleted_at": e.deleted_at.isoformat()} for e in events.trash(db)]


@router.post("/trash/{event_id}/restore")
def restore(event_id: int, db: Session = Depends(get_db)) -> dict:
    return events.event_dict(db, _errors(lambda: events.restore(db, event_id)))


@router.get("/history")
def history(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    return events.history(db, min(max(limit, 1), 200))


@router.post("/history/{group_id}/undo")
def undo(group_id: str, db: Session = Depends(get_db)) -> dict:
    return {"undo_group": _errors(lambda: events.undo(db, group_id))}


# --- kategorie i szablony -----------------------------------------------------------------------------


@router.get("/categories")
def categories(db: Session = Depends(get_db)) -> list[dict]:
    return [to_dict(c) for c in db.scalars(select(EventCategory).order_by(EventCategory.name))]


@router.post("/categories")
def add_category(body: NamedIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(_errors(lambda: events.save_category(db, body.model_dump())))


@router.patch("/categories/{category_id}")
def patch_category(category_id: int, body: NamedIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(_errors(lambda: events.save_category(db, body.model_dump(), category_id)))


@router.delete("/categories/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: events.delete_category(db, category_id))
    return {"deleted": category_id}


@router.get("/templates")
def templates(db: Session = Depends(get_db)) -> list[dict]:
    return [to_dict(t) for t in db.scalars(select(EventTemplate).order_by(EventTemplate.name))]


@router.post("/templates")
def add_template(body: TemplateIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(_errors(lambda: events.save_template(db, body.model_dump())))


@router.patch("/templates/{template_id}")
def patch_template(template_id: int, body: TemplateIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(_errors(lambda: events.save_template(db, body.model_dump(), template_id)))


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db)) -> dict:
    _errors(lambda: events.delete_template(db, template_id))
    return {"deleted": template_id}


# --- publiczny link .ics (tylko do odczytu, prywatne jako „Zajęty”) --------------------------------------


@public.get("/ics/cal/{token}.ics", include_in_schema=False)
def shared(token: str, db: Session = Depends(get_db)) -> Response:
    calendar = db.scalar(select(Calendar).where(Calendar.share_token == token)) if token else None
    if calendar is None:
        raise HTTPException(404, "link nieważny")
    mode = "busy" if calendar.share_mode == "busy" else "shared"
    return Response(ical.calendar_ics(db, calendar, mode=mode), media_type="text/calendar; charset=utf-8")
