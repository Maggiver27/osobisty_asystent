"""Listy zadań w telefonie (CalDAV z VTODO): Android – DAVx⁵ + Tasks.org albo jtx Board, iPhone – Przypomnienia.

Każdy projekt (i skrzynka) to osobna lista w `/dav/calendars/zadania-<id>/`. Ten sam adres i hasło
aplikacji co kalendarz. Zmiany z telefonu trafiają do historii zadań (źródło „telefon”).
"""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from email.utils import format_datetime
from datetime import timezone
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AppPassword, Task, TaskProject, TaskTombstone, utcnow
from ..services import settings, vtodo
from ..services import tasks as T
from . import caldav as dav
from .deps import get_db

router = APIRouter(include_in_schema=False)
PREFIX = dav.HOME + "zadania-"


def _zone(db: Session) -> ZoneInfo:
    return ZoneInfo(settings.get(db, "location.timezone"))


def lists(db: Session) -> list[tuple[str, str, str]]:
    """(klucz, nazwa, kolor) list widocznych w telefonie: skrzynka + aktywne projekty, obszary i listy."""
    out = [("inbox", "Skrzynka zadań", "#94a3b8")]
    for project in T.projects(db):
        if project.caldav and project.status == "active":
            out.append((str(project.id), project.name, project.color))
    return out


def _key(db: Session, key: str) -> tuple[str, int | None, TaskProject | None]:
    if key == "inbox":
        return key, None, None
    try:
        project = T.get_project(db, int(key))
    except (LookupError, ValueError) as error:
        raise HTTPException(404, "nie ma takiej listy zadań") from error
    if not project.caldav:
        raise HTTPException(404, "ta lista nie jest udostępniona w telefonie")
    return key, project.id, project


def _rows(db: Session, project_id: int | None, include_deleted: bool = False) -> list[Task]:
    query = select(Task).where(Task.project_id.is_(None) if project_id is None else Task.project_id == project_id)
    if not include_deleted:
        query = query.where(Task.deleted_at.is_(None))
    return list(db.scalars(query.order_by(Task.id)))


def _global_token(db: Session) -> int:
    tasks = db.scalar(select(func.max(Task.changed_token))) or 0
    stones = db.scalar(select(func.max(TaskTombstone.token))) or 0
    return max(tasks, stones)


def _sync_token(db: Session) -> str:
    return f"{dav.SYNC_PREFIX}t{_global_token(db)}"


def _href(key: str, name: str | None = None) -> str:
    base = f"{PREFIX}{key}/"
    return base if name is None else base + quote(name)


def _etag(task: Task) -> str:
    return f'"t{task.id}-{task.changed_token}-{hashlib.sha1((task.updated_at.isoformat() if task.updated_at else "").encode()).hexdigest()[:6]}"'


def _components(element: ET.Element) -> None:
    ET.SubElement(element, dav.q("c:comp"), {"name": "VTODO"})


def list_props(db: Session, key: str, name: str, color: str) -> dict:
    token = _sync_token(db)
    return {
        **dav._common(db),
        "d:resourcetype": dav._children("d:collection", "c:calendar"),
        "d:displayname": name,
        "cs:getctag": token.removeprefix(dav.SYNC_PREFIX),
        "d:sync-token": token,
        "c:supported-calendar-component-set": _components,
        "ical:calendar-color": color if color.startswith("#") else None,
        "d:current-user-privilege-set": dav._privileges,
        "d:supported-report-set": dav._reports,
        "c:supported-calendar-data": lambda el: ET.SubElement(el, dav.q("c:calendar-data"), {"content-type": "text/calendar", "version": "2.0"}),
    }


def _object_props(db: Session, task: Task, with_data: bool) -> dict:
    values: dict[str, object] = {
        "d:getetag": _etag(task),
        "d:getcontenttype": "text/calendar; charset=utf-8; component=vtodo",
        "d:resourcetype": lambda el: None,
        "d:getlastmodified": format_datetime((task.updated_at or utcnow()).astimezone(timezone.utc), usegmt=True),
    }
    if with_data:
        values["c:calendar-data"] = vtodo.task_ics(db, task, _zone(db)).decode("utf-8")
    return values


def home_entries(db: Session, multistatus: ET.Element, requested: list[str] | None) -> None:
    """Dopisuje listy zadań do odpowiedzi PROPFIND na katalogu kalendarzy."""
    for key, name, color in lists(db):
        dav._response(multistatus, _href(key), list_props(db, key, name, color), requested or dav.ALL_CALENDAR_PROPS)


def _find(db: Session, project_id: int | None, name: str, include_deleted: bool = False) -> Task | None:
    query = select(Task).where(Task.dav_name == name, Task.project_id.is_(None) if project_id is None else Task.project_id == project_id)
    task = db.scalar(query)
    if task is None or (task.deleted_at is not None and not include_deleted):
        return None
    return task


@router.api_route(PREFIX + "{key}/", methods=["PROPFIND"])
async def propfind_list(key: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, project = _key(db, key)
    requested = dav._requested(dav._parse(await request.body()))
    name = project.name if project else "Skrzynka zadań"
    color = project.color if project else "#94a3b8"
    multistatus = ET.Element(dav.q("d:multistatus"))
    dav._response(multistatus, _href(key), list_props(db, key, name, color), requested or dav.ALL_CALENDAR_PROPS)
    if request.headers.get("depth", "0") != "0":
        with_data = requested is not None and "c:calendar-data" in requested
        for task in _rows(db, project_id):
            dav._response(multistatus, _href(key, task.dav_name), _object_props(db, task, with_data), requested or ["d:getetag", "d:getcontenttype", "d:resourcetype"])
    return dav._xml(multistatus)


@router.api_route(PREFIX + "{key}/", methods=["PROPPATCH"])
async def proppatch_list(key: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, project = _key(db, key)
    root = dav._parse(await request.body())
    multistatus = ET.Element(dav.q("d:multistatus"))
    response = ET.SubElement(multistatus, dav.q("d:response"))
    ET.SubElement(response, dav.q("d:href")).text = _href(key)
    changes: dict = {}
    statuses: list[tuple[str, str]] = []
    for prop in root.iter(dav.q("d:prop")) if root is not None else []:
        for child in prop:
            name = dav.short(child.tag)
            if project is not None and name == "d:displayname" and (child.text or "").strip():
                changes["name"] = child.text.strip()[:120]
                statuses.append((name, "HTTP/1.1 200 OK"))
            elif project is not None and name == "ical:calendar-color" and child.text:
                changes["color"] = child.text.strip()[:9]
                statuses.append((name, "HTTP/1.1 200 OK"))
            else:
                statuses.append((name, "HTTP/1.1 403 Forbidden"))
    if changes and project is not None:
        T.update_project(db, project.id, changes, source="telefon")
    for name, status in statuses:
        propstat = ET.SubElement(response, dav.q("d:propstat"))
        ET.SubElement(ET.SubElement(propstat, dav.q("d:prop")), dav.q(name))
        ET.SubElement(propstat, dav.q("d:status")).text = status
    return dav._xml(multistatus)


@router.api_route(PREFIX + "{key}/", methods=["REPORT"])
async def report(key: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, _project = _key(db, key)
    root = dav._parse(await request.body())
    if root is None:
        raise HTTPException(400, "brak treści REPORT")
    requested = dav._requested(root) or ["d:getetag"]
    with_data = "c:calendar-data" in requested
    multistatus = ET.Element(dav.q("d:multistatus"))
    kind = dav.short(root.tag)
    if kind == "c:calendar-multiget":
        for href_element in root.iter(dav.q("d:href")):
            href = unquote(href_element.text or "")
            task = _find(db, project_id, href.rsplit("/", 1)[-1]) if href.startswith(_href(key)) else None
            if task is None:
                response = ET.SubElement(multistatus, dav.q("d:response"))
                ET.SubElement(response, dav.q("d:href")).text = href_element.text
                ET.SubElement(response, dav.q("d:status")).text = "HTTP/1.1 404 Not Found"
            else:
                dav._response(multistatus, _href(key, task.dav_name), _object_props(db, task, with_data), requested)
    elif kind == "c:calendar-query":
        wants_events = any(f.get("name") == "VEVENT" for f in root.iter(dav.q("c:comp-filter")))
        if not wants_events:
            for task in _rows(db, project_id):
                dav._response(multistatus, _href(key, task.dav_name), _object_props(db, task, with_data), requested)
    elif kind == "d:sync-collection":
        return _sync(db, key, project_id, root, requested, with_data)
    else:
        raise HTTPException(403, f"nieobsługiwany raport {kind}")
    return dav._xml(multistatus)


def _sync(db: Session, key: str, project_id: int | None, root: ET.Element, requested: list[str], with_data: bool) -> Response:
    text = (root.findtext(dav.q("d:sync-token")) or "").strip()
    current = _global_token(db)
    since = 0
    if text:
        try:
            since = int(text.removeprefix(dav.SYNC_PREFIX).removeprefix("t"))
        except ValueError:
            since = -1
        if since < 0 or since > current:
            error = ET.Element(dav.q("d:error"))
            ET.SubElement(error, dav.q("d:valid-sync-token"))
            return dav._xml(error, status=403)
    multistatus = ET.Element(dav.q("d:multistatus"))
    reported = set()
    for task in _rows(db, project_id, include_deleted=True):
        if task.changed_token <= since:
            continue
        reported.add(task.dav_name)
        if task.deleted_at is not None:
            if text:
                response = ET.SubElement(multistatus, dav.q("d:response"))
                ET.SubElement(response, dav.q("d:href")).text = _href(key, task.dav_name)
                ET.SubElement(response, dav.q("d:status")).text = "HTTP/1.1 404 Not Found"
            continue
        dav._response(multistatus, _href(key, task.dav_name), _object_props(db, task, with_data), requested)
    if text:
        for stone in db.scalars(select(TaskTombstone).where(TaskTombstone.list_key == key, TaskTombstone.token > since)):
            if stone.dav_name in reported or _find(db, project_id, stone.dav_name) is not None:
                continue
            reported.add(stone.dav_name)
            response = ET.SubElement(multistatus, dav.q("d:response"))
            ET.SubElement(response, dav.q("d:href")).text = _href(key, stone.dav_name)
            ET.SubElement(response, dav.q("d:status")).text = "HTTP/1.1 404 Not Found"
    ET.SubElement(multistatus, dav.q("d:sync-token")).text = _sync_token(db)
    return dav._xml(multistatus)


@router.api_route(PREFIX + "{key}/{name}", methods=["GET", "HEAD"])
def get_object(key: str, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, _project = _key(db, key)
    task = _find(db, project_id, unquote(name))
    if task is None:
        raise HTTPException(404, "nie ma takiego zadania")
    body = vtodo.task_ics(db, task, _zone(db))
    return Response(b"" if request.method == "HEAD" else body, media_type="text/calendar; charset=utf-8", headers={"ETag": _etag(task)})


@router.api_route(PREFIX + "{key}/{name}", methods=["PUT"])
async def put_object(key: str, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, _project = _key(db, key)
    name = unquote(name)
    if not name.endswith(".ics") or "/" in name or len(name) > 255:
        raise HTTPException(400, "nazwa zasobu musi kończyć się na .ics")
    existing = _find(db, project_id, name)
    dav._check_preconditions(request, _etag(existing) if existing is not None else None)
    body = await request.body()
    if len(body) > 1024 * 1024:
        raise HTTPException(413, "zadanie jest za duże")
    try:
        items = vtodo.parse(body, _zone(db))
    except vtodo.VtodoError as error:
        raise HTTPException(400, str(error)) from error
    if len(items) != 1:
        raise HTTPException(400, "zasób musi zawierać dokładnie jedno zadanie (VTODO)")
    item = items[0]
    if not item["uid"]:
        raise HTTPException(400, "zadanie bez UID")
    if existing is not None and existing.uid != item["uid"]:
        raise HTTPException(409, "nie można zmienić UID istniejącego zadania")
    if existing is None:
        clash = db.scalar(select(Task).where(Task.uid == item["uid"]))
        if clash is not None and clash.deleted_at is None:
            # to samo zadanie przeniesione w telefonie do innej listy
            existing = clash
    try:
        task = vtodo.save_from_phone(db, item, project_id, existing, name)
    except (T.TaskError, LookupError) as error:
        db.rollback()
        raise HTTPException(400, str(error)) from error
    if existing is not None and task.dav_name != name:
        task.dav_name = name
        db.commit()
    return Response(status_code=204 if existing is not None else 201, headers={"ETag": _etag(task)})


@router.api_route(PREFIX + "{key}/{name}", methods=["DELETE"])
def delete_object(key: str, name: str, request: Request, db: Session = Depends(get_db), _: AppPassword = Depends(dav.authenticate)) -> Response:
    key, project_id, _project = _key(db, key)
    task = _find(db, project_id, unquote(name))
    if task is None:
        raise HTTPException(404, "nie ma takiego zadania")
    dav._check_preconditions(request, _etag(task))
    T.delete_task(db, task.id, source="telefon")
    return Response(status_code=204)
