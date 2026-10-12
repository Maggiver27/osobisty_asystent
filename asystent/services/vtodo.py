"""Zadania jako VTODO (iCalendar): listy zadań w telefonie (CalDAV) oraz import i eksport plików .ics.

Telefon widzi tytuł, opis, termin, start, priorytet, status, etykiety (CATEGORIES), podzadania
(RELATED-TO), powtarzanie i przypomnienia. Pola, których aplikacje nie znają (energia, szacunek,
checklista…), jadą jako X-ASYSTENT-*, więc wracają bez strat.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from icalendar import Alarm, Calendar as ICalendar, Todo, vRecur
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Task, utcnow
from . import tasks as T
from .recurrence import aware, rrule_parts, to_local

PRODID = "-//Osobisty asystent//Zadania//PL"
PRIORITY_OUT = {1: 1, 2: 5, 3: 9, 4: 0}
STATUS_OUT = {"doing": "IN-PROCESS", "done": "COMPLETED", "cancelled": "CANCELLED"}
OWN = {
    "X-ASYSTENT-ENERGY": "energy",
    "X-ASYSTENT-ESTIMATE": "estimate_minutes",
    "X-ASYSTENT-STATUS": "status",
    "X-ASYSTENT-DEADLINE": "deadline",
    "X-ASYSTENT-REPEAT-FROM": "repeat_from",
    "X-ASYSTENT-CHECKLIST": "checklist",
    "X-ASYSTENT-LINKS": "links",
    "X-ASYSTENT-SHIFT-RULE": "shift_rule",
    "X-ASYSTENT-WAITING-FOR": "waiting_for",
}
KNOWN = {
    "UID", "SUMMARY", "DESCRIPTION", "DUE", "DTSTART", "PRIORITY", "STATUS", "COMPLETED", "PERCENT-COMPLETE", "CATEGORIES",
    "RELATED-TO", "RRULE", "LOCATION", "URL", "DTSTAMP", "CREATED", "LAST-MODIFIED", "SEQUENCE", "CLASS", *OWN,
}  # fmt: skip


class VtodoError(ValueError):
    pass


def priority_in(value) -> int:
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        return 4
    if number == 0:
        return 4
    return 1 if number <= 4 else 2 if number == 5 else 3


def _when(value: str, zone: ZoneInfo):
    if len(value) == 10:
        return date.fromisoformat(value)
    return aware(datetime.fromisoformat(value), zone)


def component(task: Task, zone: ZoneInfo, parent_uid: str | None = None) -> Todo:
    todo = Todo()
    todo.add("uid", task.uid)
    todo.add("dtstamp", task.updated_at or utcnow())
    todo.add("created", task.created_at or utcnow())
    todo.add("last-modified", task.updated_at or utcnow())
    todo.add("summary", task.title)
    if task.notes:
        todo.add("description", task.notes)
    if task.due:
        todo.add("due", _when(task.due, zone))
    start = task.start_date
    if task.rrule and not start and task.due:
        start = task.due  # RRULE w VTODO liczy się od DTSTART
    if start and (not task.due or start[:10] <= task.due[:10]):
        value = _when(start if len(start) > 10 or not task.due or len(task.due) == 10 else start[:10] + task.due[10:], zone)
        todo.add("dtstart", value)
    todo.add("priority", PRIORITY_OUT.get(task.priority, 0))
    status = STATUS_OUT.get(task.status, "NEEDS-ACTION")
    if task.completed_at is not None and status not in ("COMPLETED", "CANCELLED"):
        status = "COMPLETED"
    todo.add("status", status)
    if status == "COMPLETED":
        todo.add("completed", task.completed_at or utcnow())
        todo.add("percent-complete", 100)
    if task.labels:
        todo.add("categories", task.labels)
    if parent_uid:
        todo.add("related-to", parent_uid, parameters={"RELTYPE": "PARENT"})
    if task.rrule:
        parts = rrule_parts(task.rrule)
        if "UNTIL" in parts and "T" in parts["UNTIL"] and task.due and len(task.due) > 10:
            local = datetime.strptime(parts["UNTIL"], "%Y%m%dT%H%M%S")
            parts["UNTIL"] = aware(local, zone).astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")
        todo.add("rrule", vRecur.from_ical(";".join(f"{k}={v}" for k, v in parts.items())))
    if task.location:
        todo.add("location", task.location)
    if task.links:
        todo.add("url", task.links[0]["url"])
    if task.private:
        todo.add("class", "PRIVATE")
    for reminder in task.reminders or []:
        alarm = Alarm()
        alarm.add("action", "DISPLAY")
        alarm.add("description", task.title)
        if "at" in reminder:
            alarm.add("trigger", aware(datetime.fromisoformat(reminder["at"]), zone))
        elif task.due:
            alarm.add("trigger", timedelta(minutes=-int(reminder["minutes"])), parameters={"RELATED": "END"})
        else:
            continue
        todo.add_component(alarm)
    for prop, field in OWN.items():
        value = getattr(task, field)
        if value in (None, "", [], {}) or (field == "status" and value in ("todo", "doing", "done", "cancelled")) or (field == "repeat_from" and value == "due"):
            continue
        todo.add(prop, json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else str(value))
    for name, value in (task.extra or {}).items():
        todo.add(name, value)
    return todo


def task_ics(db: Session, task: Task, zone: ZoneInfo) -> bytes:
    cal = ICalendar()
    cal.add("prodid", PRODID)
    cal.add("version", "2.0")
    parent_uid = db.scalar(select(Task.uid).where(Task.id == task.parent_id)) if task.parent_id else None
    cal.add_component(component(task, zone, parent_uid))
    return cal.to_ical()


def tasks_ics(db: Session, rows: list[Task], zone: ZoneInfo) -> bytes:
    cal = ICalendar()
    cal.add("prodid", PRODID)
    cal.add("version", "2.0")
    uids = {t.id: t.uid for t in rows}
    for task in rows:
        parent = uids.get(task.parent_id) if task.parent_id else None
        if task.parent_id and parent is None:
            parent = db.scalar(select(Task.uid).where(Task.id == task.parent_id))
        cal.add_component(component(task, zone, parent))
    return cal.to_ical()


def _local(value, zone: ZoneInfo) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = to_local(value, zone)
        return value.replace(second=0, microsecond=0).isoformat(timespec="seconds")
    return value.isoformat()


def parse(data: bytes | str, zone: ZoneInfo) -> list[dict]:
    """Plik/zasób .ics → lista słowników zadań (z polem uid, parent_uid i completed)."""
    try:
        cal = ICalendar.from_ical(data)
    except (ValueError, IndexError) as error:
        raise VtodoError(f"to nie jest poprawny plik iCalendar: {error}") from error
    out = []
    for todo in cal.walk("VTODO"):
        try:
            out.append(_todo(todo, zone))
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            raise VtodoError(f"zadanie {todo.get('uid', '?')}: {error}") from error
    return out


def _todo(todo: Todo, zone: ZoneInfo) -> dict:
    item: dict = {"uid": str(todo.get("uid") or "")[:255], "title": str(todo.get("summary") or "(bez tytułu)")[:500]}
    item["notes"] = str(todo.get("description") or "")
    item["due"] = _local(todo.decoded("due"), zone) if "due" in todo else None
    item["start_date"] = None
    item["rrule"] = None
    if "dtstart" in todo:
        start = _local(todo.decoded("dtstart"), zone)
        if start != item["due"]:
            item["start_date"] = start[:10]
    item["priority"] = priority_in(todo.get("priority"))
    status = str(todo.get("status") or "NEEDS-ACTION").upper()
    item["completed"] = status == "COMPLETED" or "completed" in todo
    item["status"] = {"IN-PROCESS": "doing", "CANCELLED": "cancelled"}.get(status, "todo")
    labels: list[str] = []
    categories = todo.get("categories")
    for entry in categories if isinstance(categories, list) else [categories] if categories is not None else []:
        labels.extend(str(c) for c in getattr(entry, "cats", [entry]))
    item["labels"] = labels
    related = todo.get("related-to")
    for rel in related if isinstance(related, list) else [related] if related is not None else []:
        if str(getattr(rel, "params", {}).get("RELTYPE", "PARENT")).upper() == "PARENT":
            item["parent_uid"] = str(rel)
    if "rrule" in todo:
        rule = todo.get("rrule").to_ical().decode()
        parts = rrule_parts(rule)
        if "UNTIL" in parts and parts["UNTIL"].endswith("Z"):
            moment = datetime.strptime(parts["UNTIL"], "%Y%m%dT%H%M%SZ").replace(tzinfo=ZoneInfo("UTC"))
            parts["UNTIL"] = to_local(moment, zone).strftime("%Y%m%dT%H%M%S")
        item["rrule"] = ";".join(f"{k}={v}" for k, v in parts.items())
    item["location"] = str(todo.get("location") or "")[:300]
    if todo.get("url"):
        item["links"] = [{"title": "", "url": str(todo.get("url"))}]
    if str(todo.get("class") or "").upper() == "PRIVATE":
        item["private"] = True
    reminders = []
    for alarm in todo.walk("VALARM"):
        trigger = alarm.get("trigger")
        if trigger is None:
            continue
        value = trigger.dt
        if isinstance(value, timedelta):
            reminders.append({"minutes": max(0, int(-value.total_seconds() // 60))})
        elif isinstance(value, datetime):
            reminders.append({"at": _local(value, zone)})
    item["reminders"] = reminders[:10]
    extra = {}
    for name, value in todo.property_items(recursive=False):
        if name in OWN:
            field = OWN[name]
            text = str(value)
            if field in ("checklist", "links", "shift_rule"):
                try:
                    item[field] = json.loads(text)
                except ValueError:
                    continue
            elif field == "estimate_minutes":
                item[field] = int(text) if text.isdigit() else None
            else:
                item[field] = text
        elif name.startswith("X-") and name not in KNOWN:
            extra[name] = str(value)[:2000]
    item["extra"] = dict(list(extra.items())[:30])
    return item


def save_from_phone(db: Session, item: dict, project_id: int | None, existing: Task | None, dav_name: str, source: str = "telefon") -> Task:
    """Zapis zadania przysłanego z telefonu (nowe albo zmienione). Odhaczenie zadania cyklicznego przesuwa termin."""
    item = dict(item)
    completed = item.pop("completed", False)
    parent_uid = item.pop("parent_uid", None)
    uid = item.pop("uid")
    extra = item.pop("extra", {})
    parent = db.scalar(select(Task).where(Task.uid == parent_uid, Task.deleted_at.is_(None))) if parent_uid else None
    item["parent_id"] = parent.id if parent else None
    item["project_id"] = parent.project_id if parent else project_id
    if completed and item.get("status") != "cancelled":
        item["status"] = "done"
    data = {k: v for k, v in item.items() if k in T.TASK_FIELDS}
    if existing is None:
        task = T.create_task(db, {**data, "uid": uid}, source)
        task.dav_name = dav_name
        task.extra = extra
        db.commit()
        return task
    if data.get("status") == "todo" and existing.status not in ("todo", "doing", "done", "cancelled"):
        data["status"] = existing.status  # „czekam”, „kiedyś”… telefon zna tylko „do zrobienia”
    T.update_task(db, existing.id, data, source, summary=f"Zmiana z telefonu: {data.get('title', existing.title)}")
    task = T.get_task(db, existing.id)
    task.extra = extra
    db.commit()
    return task
