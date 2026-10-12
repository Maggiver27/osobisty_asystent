"""Serwer CalDAV: Twój kalendarz (i listy zadań, zob. caldav_tasks) w natywnej aplikacji telefonu (Android przez DAVx⁵, iPhone: konto CalDAV).

Adres: https://<komputer>.<sieć>.ts.net/ (telefon sam znajdzie /.well-known/caldav), użytkownik „asystent”,
hasło: hasło aplikacji z Ustawień. Obsługiwane: PROPFIND, REPORT (calendar-query, calendar-multiget,
sync-collection), GET, PUT, DELETE. Zmiany z telefonu trafiają do historii jak każde inne (źródło „telefon”).
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import string
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AppPassword, Calendar, ChangeLog, Event, EventTombstone, LoginAttempt, utcnow
from ..services import auth, events, ical, settings, shifts
from ..services.changes import Changes
from .deps import client_ip, get_db, require_session

NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:caldav", "cs": "http://calendarserver.org/ns/", "ical": "http://apple.com/ns/ical/"}
for _prefix, _uri in NS.items():
    ET.register_namespace(_prefix, _uri)

USERNAME = "asystent"
BASE = "/dav"
PRINCIPAL = f"{BASE}/principal/"
HOME = f"{BASE}/calendars/"
SYNC_PREFIX = "http://osobisty-asystent/sync/"
DAV_METHODS = "OPTIONS, GET, HEAD, PUT, DELETE, PROPFIND, PROPPATCH, REPORT"
ALL_CALENDAR_PROPS = ["d:resourcetype", "d:displayname", "cs:getctag", "d:sync-token", "c:supported-calendar-component-set", "ical:calendar-color", "d:current-user-privilege-set"]

router = APIRouter(include_in_schema=False)
manage = APIRouter(prefix="/api/caldav", tags=["CalDAV"], dependencies=[Depends(require_session)])


def q(tag: str) -> str:
    prefix, name = tag.split(":", 1)
    return f"{{{NS[prefix]}}}{name}"


def short(clark: str) -> str:
    for prefix, uri in NS.items():
        if clark.startswith(f"{{{uri}}}"):
            return f"{prefix}:{clark[len(uri) + 2 :]}"
    return clark


# --- uwierzytelnianie (hasło aplikacji, HTTP Basic) ----------------------------------------------------

_cache: dict[str, tuple[int, float]] = {}  # skrót hasła → (id hasła, ważne do); scrypt jest celowo wolny
_cache_lock = threading.Lock()
CACHE_SECONDS = 600


def _digest(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def new_password() -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))


def authenticate(request: Request, db: Session = Depends(get_db)) -> AppPassword:
    challenge = {"WWW-Authenticate": 'Basic realm="Osobisty asystent", charset="UTF-8"'}
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("basic "):
        raise HTTPException(401, "wymagane logowanie", headers=challenge)
    try:
        _, _, password = base64.b64decode(header[6:]).decode("utf-8").partition(":")
    except (ValueError, UnicodeDecodeError) as error:
        raise HTTPException(401, "nieprawidłowe dane logowania", headers=challenge) from error
    key = _digest(password)
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
    if cached and cached[1] > now:
        row = db.get(AppPassword, cached[0])
        if row is not None:
            return row
    ip = client_ip(request)
    retry = auth._retry_after(db, ip, utcnow())
    if retry is not None:
        raise HTTPException(429, "zbyt wiele nieudanych prób", headers={"Retry-After": str(retry)})
    for row in db.scalars(select(AppPassword)):
        if auth.verify_password(password, row.password_hash):
            row.last_used_at, row.last_ip = utcnow(), ip[:64]
            db.commit()
            with _cache_lock:
                _cache[key] = (row.id, now + CACHE_SECONDS)
            return row
    db.add(LoginAttempt(ip=ip, success=False, at=utcnow()))
    db.commit()
    raise HTTPException(401, "nieprawidłowe hasło aplikacji", headers=challenge)


def forget_cache() -> None:
    with _cache_lock:
        _cache.clear()


# --- pomocnicze ----------------------------------------------------------------------------------------


def _shift_version(db: Session) -> int:
    """Numer ostatniej zmiany w grafiku: cykle „wg grafiku” zmieniają się razem z nim."""
    return db.scalar(select(func.max(ChangeLog.id)).where(ChangeLog.entity.in_(list(shifts.ENTITIES)))) or 0


def _calendars(db: Session) -> list[Calendar]:
    return [c for c in events.calendars(db) if c.caldav]


def _calendar(db: Session, calendar_id: int) -> Calendar:
    calendar = db.get(Calendar, calendar_id)
    if calendar is None or not calendar.caldav:
        raise HTTPException(404, "nie ma takiego kalendarza")
    return calendar


def _token(db: Session, calendar: Calendar) -> str:
    return f"{SYNC_PREFIX}{calendar.sync_token}-{_shift_version(db)}"


def _masters(db: Session, calendar: Calendar, include_deleted: bool = False) -> list[Event]:
    query = select(Event).where(Event.calendar_id == calendar.id, Event.parent_id.is_(None))
    if not include_deleted:
        query = query.where(Event.deleted_at.is_(None))
    return list(db.scalars(query.order_by(Event.id)))


def _group_token(db: Session, master: Event) -> int:
    child = db.scalar(select(func.max(Event.changed_token)).where(Event.parent_id == master.id)) or 0
    return max(master.changed_token, child)


def _etag(db: Session, master: Event, body: bytes | None = None) -> str:
    if master.shift_rule:  # treść zależy od grafiku: ETag z treści
        body = body if body is not None else ical.group_ics(db, master)
        return f'"{hashlib.sha256(body).hexdigest()[:24]}"'
    return f'"{master.id}-{_group_token(db, master)}"'


def _href(calendar: Calendar, master: Event | None = None, name: str | None = None) -> str:
    base = f"{HOME}{calendar.id}/"
    return base if master is None and name is None else base + quote(name or events.dav_name(master))


def _find(db: Session, calendar: Calendar, name: str, include_deleted: bool = False) -> Event | None:
    query = select(Event).where(Event.calendar_id == calendar.id, Event.parent_id.is_(None), Event.dav_name == name)
    event = db.scalar(query)
    if event is None or (event.deleted_at is not None and not include_deleted):
        return None
    return event


def _xml(root: ET.Element, status: int = 207) -> Response:
    body = b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="utf-8")
    return Response(body, status_code=status, media_type="application/xml; charset=utf-8")


def _parse(body: bytes) -> ET.Element | None:
    if not body.strip():
        return None
    try:
        return ET.fromstring(body)
    except ET.ParseError as error:
        raise HTTPException(400, f"nieprawidłowy XML: {error}") from error


def _requested(root: ET.Element | None) -> list[str] | None:
    """Lista żądanych właściwości (skróty „d:getetag”) albo None = allprop."""
    if root is None:
        return None
    prop = root.find(q("d:prop"))
    if prop is None:
        return None
    return [short(child.tag) for child in prop]


def _response(multistatus: ET.Element, href: str, values: dict[str, object], requested: list[str] | None) -> None:
    response = ET.SubElement(multistatus, q("d:response"))
    ET.SubElement(response, q("d:href")).text = href
    names = requested if requested is not None else list(values)
    found = ET.Element(q("d:prop"))
    missing = ET.Element(q("d:prop"))
    for name in names:
        value = values.get(name)
        target = found if value is not None else missing
        element = ET.SubElement(target, q(name) if ":" in name and name.split(":")[0] in NS else name)
        if value is None:
            continue
        if callable(value):
            value(element)
        else:
            element.text = str(value)
    for prop, status in ((found, "HTTP/1.1 200 OK"), (missing, "HTTP/1.1 404 Not Found")):
        if len(prop):
            propstat = ET.SubElement(response, q("d:propstat"))
            propstat.append(prop)
            ET.SubElement(propstat, q("d:status")).text = status


def _href_child(href: str):
    def fill(element: ET.Element) -> None:
        ET.SubElement(element, q("d:href")).text = href

    return fill


def _children(*tags: str):
    def fill(element: ET.Element) -> None:
        for tag in tags:
            ET.SubElement(element, q(tag))

    return fill


def _privileges(element: ET.Element) -> None:
    for name in ("read", "write", "write-content", "write-properties", "bind", "unbind", "read-current-user-privilege-set"):
        privilege = ET.SubElement(element, q("d:privilege"))
        ET.SubElement(privilege, q(f"d:{name}"))


def _reports(element: ET.Element) -> None:
    for report in ("c:calendar-query", "c:calendar-multiget", "d:sync-collection"):
        supported = ET.SubElement(element, q("d:supported-report"))
        ET.SubElement(ET.SubElement(supported, q("d:report")), q(report))


def _components(element: ET.Element) -> None:
    ET.SubElement(element, q("c:comp"), {"name": "VEVENT"})


def _common(db: Session) -> dict:
    return {
        "d:current-user-principal": _href_child(PRINCIPAL),
        "d:principal-URL": _href_child(PRINCIPAL),
        "d:owner": _href_child(PRINCIPAL),
    }


def _calendar_props(db: Session, calendar: Calendar) -> dict:
    token = _token(db, calendar)
    return {
        **_common(db),
        "d:resourcetype": _children("d:collection", "c:calendar"),
        "d:displayname": calendar.name,
        "cs:getctag": token.removeprefix(SYNC_PREFIX),
        "d:sync-token": token,
        "c:supported-calendar-component-set": _components,
        "c:calendar-description": calendar.description or None,
        "ical:calendar-color": (calendar.color if calendar.color.startswith("#") else None),
        "ical:calendar-order": str(calendar.sort_order),
        "d:current-user-privilege-set": _privileges,
        "d:supported-report-set": _reports,
        "c:supported-calendar-data": lambda el: ET.SubElement(el, q("c:calendar-data"), {"content-type": "text/calendar", "version": "2.0"}),
    }


def _object_props(db: Session, master: Event, with_data: bool) -> dict:
    body = ical.group_ics(db, master) if (with_data or master.shift_rule) else None
    values: dict[str, object] = {
        "d:getetag": _etag(db, master, body),
        "d:getcontenttype": "text/calendar; charset=utf-8; component=vevent",
        "d:resourcetype": lambda el: None,
        "d:getlastmodified": format_datetime((master.updated_at or utcnow()).astimezone(timezone.utc), usegmt=True),
    }
    if with_data:
        values["c:calendar-data"] = body.decode("utf-8")
    return values


# --- trasy ---------------------------------------------------------------------------------------------


@router.api_route("/.well-known/caldav", methods=["GET", "PROPFIND", "OPTIONS"])
def well_known() -> RedirectResponse:
    return RedirectResponse(f"{BASE}/", status_code=301)


def _options() -> Response:
    return Response(status_code=200, headers={"DAV": "1, 2, 3, calendar-access, extended-mkcol", "Allow": DAV_METHODS})


@router.api_route("/", methods=["OPTIONS"])
@router.api_route(BASE + "/{path:path}", methods=["OPTIONS"])
def options(path: str = "") -> Response:
    return _options()


@router.api_route("/", methods=["PROPFIND"])  # telefon dostał sam adres komputera
@router.api_route(BASE + "/", methods=["PROPFIND"])
@router.api_route(PRINCIPAL, methods=["PROPFIND"])
async def propfind_principal(request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    requested = _requested(_parse(await request.body()))
    href = request.url.path if request.url.path.endswith("/") else request.url.path + "/"
    values = {
        **_common(db),
        "d:resourcetype": _children("d:collection", "d:principal") if href == PRINCIPAL else _children("d:collection"),
        "d:displayname": "Osobisty asystent",
        "c:calendar-home-set": _href_child(HOME),
        "c:calendar-user-address-set": _href_child(f"{BASE}/principal/"),
        "d:current-user-privilege-set": _privileges,
    }
    multistatus = ET.Element(q("d:multistatus"))
    _response(multistatus, href, values, requested)
    return _xml(multistatus)


@router.api_route(HOME, methods=["PROPFIND"])
async def propfind_home(request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    requested = _requested(_parse(await request.body()))
    events.ensure_default(db, settings.get(db, "location.timezone"))  # telefon podłączony przed otwarciem kalendarza w panelu
    depth = request.headers.get("depth", "1")
    multistatus = ET.Element(q("d:multistatus"))
    home = {**_common(db), "d:resourcetype": _children("d:collection"), "d:displayname": "Kalendarze", "d:current-user-privilege-set": _privileges}
    _response(multistatus, HOME, home, requested)
    if depth != "0":
        for calendar in _calendars(db):
            _response(multistatus, _href(calendar), _calendar_props(db, calendar), requested or ALL_CALENDAR_PROPS)
        from . import caldav_tasks  # noqa: PLC0415 (listy zadań korzystają z pomocników tego modułu)

        caldav_tasks.home_entries(db, multistatus, requested)
    return _xml(multistatus)


@router.api_route(HOME + "{calendar_id}/", methods=["PROPFIND"])
async def propfind_calendar(calendar_id: int, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    calendar = _calendar(db, calendar_id)
    requested = _requested(_parse(await request.body()))
    multistatus = ET.Element(q("d:multistatus"))
    _response(multistatus, _href(calendar), _calendar_props(db, calendar), requested or ALL_CALENDAR_PROPS)
    if request.headers.get("depth", "0") != "0":
        with_data = requested is not None and "c:calendar-data" in requested
        for master in _masters(db, calendar):
            _response(multistatus, _href(calendar, master), _object_props(db, master, with_data), requested or ["d:getetag", "d:getcontenttype", "d:resourcetype"])
    return _xml(multistatus)


@router.api_route(HOME + "{calendar_id}/", methods=["PROPPATCH"])
async def proppatch_calendar(calendar_id: int, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    """Zmiana nazwy i koloru z telefonu; pozostałe właściwości odrzucamy (403), zgodnie z RFC 4918."""
    calendar = _calendar(db, calendar_id)
    root = _parse(await request.body())
    multistatus = ET.Element(q("d:multistatus"))
    response = ET.SubElement(multistatus, q("d:response"))
    ET.SubElement(response, q("d:href")).text = _href(calendar)
    changes: dict = {}
    statuses: list[tuple[str, str]] = []
    for prop in root.iter(q("d:prop")) if root is not None else []:
        for child in prop:
            name = short(child.tag)
            if name == "d:displayname" and (child.text or "").strip():
                changes["name"] = child.text.strip()[:80]
                statuses.append((name, "HTTP/1.1 200 OK"))
            elif name == "ical:calendar-color" and child.text:
                changes["color"] = child.text.strip()[:9]
                statuses.append((name, "HTTP/1.1 200 OK"))
            else:
                statuses.append((name, "HTTP/1.1 403 Forbidden"))
    if changes:
        events.update_calendar(db, calendar.id, changes, source="telefon")
    for name, status in statuses:
        propstat = ET.SubElement(response, q("d:propstat"))
        ET.SubElement(ET.SubElement(propstat, q("d:prop")), q(name))
        ET.SubElement(propstat, q("d:status")).text = status
    return _xml(multistatus)


def _time_range(root: ET.Element) -> tuple[datetime | None, datetime | None]:
    element = root.find(f".//{q('c:time-range')}")
    if element is None:
        return None, None
    parse = lambda v: datetime.strptime(v, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) if v else None  # noqa: E731
    return parse(element.get("start")), parse(element.get("end"))


@router.api_route(HOME + "{calendar_id}/", methods=["REPORT"])
async def report(calendar_id: int, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    calendar = _calendar(db, calendar_id)
    root = _parse(await request.body())
    if root is None:
        raise HTTPException(400, "brak treści REPORT")
    requested = _requested(root) or ["d:getetag"]
    with_data = "c:calendar-data" in requested
    multistatus = ET.Element(q("d:multistatus"))
    kind = short(root.tag)
    if kind == "c:calendar-multiget":
        for href_element in root.iter(q("d:href")):
            href = unquote(href_element.text or "")
            name = href.rsplit("/", 1)[-1]
            master = _find(db, calendar, name) if href.startswith(_href(calendar)) else None
            if master is None:
                response = ET.SubElement(multistatus, q("d:response"))
                ET.SubElement(response, q("d:href")).text = href_element.text
                ET.SubElement(response, q("d:status")).text = "HTTP/1.1 404 Not Found"
            else:
                _response(multistatus, _href(calendar, master), _object_props(db, master, with_data), requested)
    elif kind == "c:calendar-query":
        start, end = _time_range(root)
        zone = ZoneInfo(calendar.timezone)
        shift_days = events._ShiftDays(db)
        for master in _masters(db, calendar):
            if (start or end) and not _in_range(db, master, start, end, zone, shift_days):
                continue
            _response(multistatus, _href(calendar, master), _object_props(db, master, with_data), requested)
    elif kind == "d:sync-collection":
        return _sync(db, calendar, root, requested, with_data)
    else:
        raise HTTPException(403, f"nieobsługiwany raport {kind}")
    return _xml(multistatus)


def _in_range(db: Session, master: Event, start: datetime | None, end: datetime | None, zone: ZoneInfo, shift_days) -> bool:
    """Czy wydarzenie (albo któryś z jego wyjątków) ma wystąpienie w zakresie z calendar-query."""
    low = start or datetime(1970, 1, 1, tzinfo=timezone.utc)
    high = end or datetime(2100, 1, 1, tzinfo=timezone.utc)
    if master.first_utc >= high or (master.last_utc is not None and master.last_utc <= low):
        return False
    rows = [master, *db.scalars(select(Event).where(Event.parent_id == master.id, Event.deleted_at.is_(None)))]
    skip = {r.recurrence_id for r in rows[1:]}
    for row in rows:
        row_low, row_high = max(low, row.first_utc - timedelta(days=1)), high
        if row.last_utc is not None:
            row_high = min(high, row.last_utc + timedelta(days=1))
        if row_high <= row_low:
            continue
        # Długie zakresy (telefon pyta np. o rok) sprawdzamy kawałkami, bo jedno rozwinięcie ma limit długości.
        cursor = row_low
        while cursor < row_high:
            chunk_end = min(row_high, cursor + timedelta(days=events.MAX_RANGE_DAYS - 1))
            if events.expand(row, cursor, chunk_end, zone, skip if row is master else set(), shift_days):
                return True
            cursor = chunk_end
            if row.rrule is None and not row.shift_rule:
                break
            if cursor - row_low > timedelta(days=3660):
                return True  # seria bez końca, zakres „do 2100”: na pewno ma wystąpienia
    return False


def _sync(db: Session, calendar: Calendar, root: ET.Element, requested: list[str], with_data: bool) -> Response:
    """RFC 6578: zmiany od podanego tokenu (puste = pełna lista)."""
    token_text = (root.findtext(q("d:sync-token")) or "").strip()
    current_events, current_shifts = calendar.sync_token, _shift_version(db)
    since_events, since_shifts = 0, -1
    if token_text:
        try:
            since_events, since_shifts = (int(x) for x in token_text.removeprefix(SYNC_PREFIX).split("-"))
        except ValueError:
            since_events = -1
        if since_events < 0 or since_events > current_events or since_shifts > current_shifts:
            error = ET.Element(q("d:error"))
            ET.SubElement(error, q("d:valid-sync-token"))
            return _xml(error, status=403)
    multistatus = ET.Element(q("d:multistatus"))
    shifts_changed = since_shifts != current_shifts
    for master in _masters(db, calendar, include_deleted=True):
        changed = _group_token(db, master) > since_events or (master.shift_rule is not None and shifts_changed)
        if not changed:
            continue
        if master.deleted_at is not None:
            if token_text:  # przy pierwszej synchronizacji usuniętych nie zgłaszamy
                response = ET.SubElement(multistatus, q("d:response"))
                ET.SubElement(response, q("d:href")).text = _href(calendar, master)
                ET.SubElement(response, q("d:status")).text = "HTTP/1.1 404 Not Found"
            continue
        _response(multistatus, _href(calendar, master), _object_props(db, master, with_data), requested)
    if token_text:
        for stone in db.scalars(select(EventTombstone).where(EventTombstone.calendar_id == calendar.id, EventTombstone.token > since_events)):
            if _find(db, calendar, stone.dav_name, include_deleted=True) is not None:
                continue  # nazwa wróciła (np. przywrócenie): zgłoszone wyżej
            response = ET.SubElement(multistatus, q("d:response"))
            ET.SubElement(response, q("d:href")).text = _href(calendar, name=stone.dav_name)
            ET.SubElement(response, q("d:status")).text = "HTTP/1.1 404 Not Found"
    ET.SubElement(multistatus, q("d:sync-token")).text = _token(db, calendar)
    return _xml(multistatus)


def _check_preconditions(request: Request, current: str | None) -> None:
    if_match = request.headers.get("if-match")
    if_none = request.headers.get("if-none-match")
    if if_none == "*" and current is not None:
        raise HTTPException(412, "zasób już istnieje")
    if if_match and if_match != "*" and if_match != current:
        raise HTTPException(412, "zasób zmienił się w międzyczasie (odśwież kalendarz)")
    if if_match == "*" and current is None:
        raise HTTPException(412, "zasób nie istnieje")


@router.api_route(HOME + "{calendar_id}/{name}", methods=["GET", "HEAD"])
def get_object(calendar_id: int, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    calendar = _calendar(db, calendar_id)
    master = _find(db, calendar, unquote(name))
    if master is None:
        raise HTTPException(404, "nie ma takiego wydarzenia")
    body = ical.group_ics(db, master)
    headers = {"ETag": _etag(db, master, body)}
    return Response(b"" if request.method == "HEAD" else body, media_type="text/calendar; charset=utf-8", headers=headers)


@router.api_route(HOME + "{calendar_id}/{name}", methods=["PUT"])
async def put_object(calendar_id: int, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    calendar = _calendar(db, calendar_id)
    if calendar.kind != "local":
        raise HTTPException(403, "ten kalendarz jest tylko do odczytu (subskrypcja)")
    name = unquote(name)
    if not name.endswith(".ics") or "/" in name or len(name) > 255:
        raise HTTPException(400, "nazwa zasobu musi kończyć się na .ics")
    existing = _find(db, calendar, name, include_deleted=True)
    current = _etag(db, existing) if existing is not None and existing.deleted_at is None else None
    _check_preconditions(request, current)
    body = await request.body()
    if len(body) > 2 * 1024 * 1024:
        raise HTTPException(413, "wydarzenie jest za duże")
    try:
        groups = ical.parse(body, calendar.timezone)
    except ical.IcalError as error:
        raise HTTPException(400, str(error)) from error
    if len(groups) != 1:
        raise HTTPException(400, "zasób musi zawierać dokładnie jedno wydarzenie (jeden UID)")
    group = groups[0]
    if existing is not None and existing.uid != group.uid:
        raise HTTPException(409, "nie można zmienić UID istniejącego wydarzenia")
    clash = db.scalar(select(Event).where(Event.calendar_id == calendar.id, Event.uid == group.uid, Event.parent_id.is_(None), Event.dav_name != name))
    if clash is not None and clash.deleted_at is None:
        raise HTTPException(409, "wydarzenie o tym UID jest już w kalendarzu pod inną nazwą")
    changes = Changes(db, f"{'Zmiana' if existing else 'Nowe wydarzenie'} z telefonu: {group.master.get('summary', '') if group.master else ''}", "telefon")
    try:
        master = ical.upsert_group(db, calendar.id, group, changes, dav_name=name)
    except (events.EventError, ical.IcalError) as error:
        db.rollback()
        raise HTTPException(400, str(error)) from error
    db.commit()
    return Response(status_code=204 if current else 201, headers={"ETag": _etag(db, master)})


@router.api_route(HOME + "{calendar_id}/{name}", methods=["DELETE"])
def delete_object(calendar_id: int, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(authenticate)) -> Response:
    calendar = _calendar(db, calendar_id)
    if calendar.kind != "local":
        raise HTTPException(403, "ten kalendarz jest tylko do odczytu (subskrypcja)")
    master = _find(db, calendar, unquote(name))
    if master is None:
        raise HTTPException(404, "nie ma takiego wydarzenia")
    _check_preconditions(request, _etag(db, master))
    events.delete_event(db, master.id, "all", source="telefon")
    return Response(status_code=204)


@router.api_route(BASE + "/{path:path}", methods=["PROPFIND", "REPORT", "PUT", "DELETE", "MKCALENDAR", "MKCOL", "MOVE", "COPY", "LOCK", "UNLOCK"])
def unsupported(path: str, _: AppPassword = Depends(authenticate)) -> Response:
    return Response(status_code=403 if path.count("/") <= 2 else 404)


# --- zarządzanie w panelu ------------------------------------------------------------------------------


class PasswordIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@manage.get("/info")
def info(request: Request, db: Session = Depends(get_db)) -> dict:
    host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
    return {
        "url": f"{scheme}://{host}/",
        "path": f"{BASE}/",
        "username": USERNAME,
        "calendars": [{"id": c.id, "name": c.name, "caldav": c.caldav, "kind": c.kind} for c in events.calendars(db)],
        "passwords": [
            {"id": p.id, "name": p.name, "created_at": p.created_at.isoformat(), "last_used_at": p.last_used_at.isoformat() if p.last_used_at else None}
            for p in db.scalars(select(AppPassword).order_by(AppPassword.id))
        ],
    }


@manage.post("/passwords")
def create_password(body: PasswordIn, db: Session = Depends(get_db)) -> dict:
    password = new_password()
    row = AppPassword(name=body.name.strip(), password_hash=auth.hash_password(password), created_at=utcnow())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name, "username": USERNAME, "password": password}


@manage.delete("/passwords/{password_id}")
def delete_password(password_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(AppPassword, password_id)
    if row is None:
        raise HTTPException(404, "nie ma takiego hasła")
    db.delete(row)
    db.commit()
    forget_cache()  # odwołane hasło przestaje działać od razu
    return {"deleted": password_id}
