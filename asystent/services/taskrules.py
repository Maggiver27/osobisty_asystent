"""Automatyzacje zadań „jeśli… to…” (ZAD-70/71).

Reguła: wyzwalacz (created | completed | daily), filtr w języku zapytań (taskquery) i lista akcji, np.
„gdy zadanie #Praca ma deadline < 2 dni → P1”, „gdy ukończę X → utwórz Y”,
„codziennie: zaległe → na najbliższy wolny dzień z grafiku”. Zmiany z reguł trafiają do historii jako
„automatyzacja”, więc każdą da się cofnąć.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Task, TaskRule, utcnow
from . import taskquery
from . import tasks as T
from .changes import Changes

log = logging.getLogger(__name__)

TRIGGERS = ("created", "completed", "daily")
ACTIONS = ("set_priority", "add_label", "remove_label", "move_to_project", "set_status", "set_due_in_days", "next_free_day", "my_day", "create_task")


def check_rule(db: Session, values: dict) -> dict:
    name = str(values.get("name") or "").strip()
    if not name or len(name) > 120:
        raise T.TaskError("nazwa reguły: 1–120 znaków")
    trigger = values.get("trigger")
    if trigger not in TRIGGERS:
        raise T.TaskError(f"wyzwalacz: {', '.join(TRIGGERS)}")
    query = str(values.get("query") or "").strip()
    taskquery.compile_query(query)
    actions = values.get("actions") or []
    if not isinstance(actions, list) or not 1 <= len(actions) <= 10:
        raise T.TaskError("reguła potrzebuje od 1 do 10 akcji")
    clean = []
    for action in actions:
        kind = action.get("type")
        if kind not in ACTIONS:
            raise T.TaskError(f"akcja: {', '.join(ACTIONS)}")
        if kind == "move_to_project" and action.get("value"):
            T.get_project(db, int(action["value"]))
        if kind == "set_priority" and int(action.get("value") or 0) not in (1, 2, 3, 4):
            raise T.TaskError("priorytet: 1–4")
        if kind == "create_task" and not str(action.get("title") or "").strip():
            raise T.TaskError("nowe zadanie potrzebuje tytułu")
        clean.append({k: v for k, v in action.items() if k in ("type", "value", "title", "days", "project_id")})
    return {"name": name, "trigger": trigger, "query": query, "actions": clean, "enabled": bool(values.get("enabled", True))}


def save_rule(db: Session, values: dict, rule_id: int | None = None) -> TaskRule:
    data = check_rule(db, values)
    group = Changes(db, f"Automatyzacja: {data['name']}")
    if rule_id:
        rule = db.get(TaskRule, rule_id)
        if rule is None:
            raise LookupError("nie ma takiej reguły")
        group.update("task.rule", rule, data)
    else:
        rule = group.create("task.rule", TaskRule(**data))
    db.commit()
    return rule


def _next_free_day(db: Session, after: date) -> date:
    """Najbliższy dzień bez zmiany w pracy (z moich grafików), najdalej za 30 dni."""
    from . import shifts  # noqa: PLC0415

    mine = [c for c in shifts.calendars(db) if c.owner == "me"]
    working: set[date] = set()
    for calendar in mine:
        try:
            _, items = shifts.instances(db, calendar, after, after + timedelta(days=31))
        except shifts.ShiftError:
            continue
        working.update(i.day for i in items if i.shift.is_work)
    day = after
    while day in working and day < after + timedelta(days=30):
        day += timedelta(days=1)
    return day


def _apply(db: Session, rule: TaskRule, task: Task, group: Changes) -> None:
    today = T.local_now(db).date()
    values: dict = {}
    for action in rule.actions:
        kind, value = action["type"], action.get("value")
        if kind == "set_priority":
            values["priority"] = int(value)
        elif kind == "add_label":
            labels = values.get("labels", list(task.labels))
            if str(value).casefold() not in {x.casefold() for x in labels}:
                values["labels"] = [*labels, str(value)]
        elif kind == "remove_label":
            values["labels"] = [x for x in values.get("labels", task.labels) if x.casefold() != str(value).casefold()]
        elif kind == "move_to_project":
            values["project_id"] = int(value) if value else None
            values["section_id"] = None
        elif kind == "set_status":
            values["status"] = str(value)
        elif kind == "set_due_in_days":
            day = today + timedelta(days=int(action.get("days") or value or 0))
            values["due"] = day.isoformat() + (task.due[10:] if task.due else "")
        elif kind == "next_free_day":
            day = _next_free_day(db, today)
            values["due"] = day.isoformat() + (task.due[10:] if task.due else "")
        elif kind == "my_day":
            values["my_day"] = today.isoformat()
        elif kind == "create_task":
            due = action.get("days")
            data = {"title": action["title"], "project_id": action.get("project_id") or task.project_id}
            if due not in (None, ""):
                data["due"] = (today + timedelta(days=int(due))).isoformat()
            T.create_task(db, data, "automation", group=group)
    if values:
        old_project = task.project_id
        clean = T.clean_task(db, values, task)
        group.update("task.task", task, clean)
        token = T._bump(db, old_project, task.project_id)
        T._touch(task, token)
        T.record_move(db, task, old_project, token)


def on_event(db: Session, trigger: str, task: Task) -> int:
    """Uruchamia reguły dla jednego zadania po jego utworzeniu albo ukończeniu."""
    rules = list(db.scalars(select(TaskRule).where(TaskRule.enabled.is_(True), TaskRule.trigger == trigger)))
    if not rules:
        return 0
    applied = 0
    for rule in rules:
        try:
            pred = taskquery.compile_query(rule.query)
            ctx = taskquery.context(db, [task])
            # „completed” sprawdza stan zadania tuż po odhaczeniu (może już być zamknięte)
            if not pred(ctx, task):
                continue
            group = Changes(db, f"Automatyzacja „{rule.name}”: {task.title}", "automation")
            _apply(db, rule, task, group)
            rule.runs += 1
            rule.last_run = utcnow()
            db.commit()
            applied += 1
        except Exception:  # reguła z błędem nie może zepsuć zwykłej pracy z zadaniami
            db.rollback()
            log.exception("automatyzacja %s nie powiodła się", rule.id)
    return applied


def run_daily(db: Session) -> int:
    """Reguły „codziennie” (wywoływane raz na dobę przez zadania w tle albo ręcznie)."""
    applied = 0
    for rule in db.scalars(select(TaskRule).where(TaskRule.enabled.is_(True), TaskRule.trigger == "daily")):
        try:
            found, _ = taskquery.run(db, rule.query)
            if not found:
                continue
            group = Changes(db, f"Automatyzacja „{rule.name}”: {len(found)} zadań", "automation")
            for task in found:
                _apply(db, rule, task, group)
            rule.runs += 1
            rule.last_run = utcnow()
            db.commit()
            applied += len(found)
        except Exception:
            db.rollback()
            log.exception("automatyzacja %s nie powiodła się", rule.id)
    return applied
