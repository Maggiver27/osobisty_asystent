"""Zadania i projekty (etap 4): obszary, projekty, listy, sekcje, zadania z podzadaniami, zależności,
powtarzanie (RRULE, „po ukończeniu”, wg grafiku), timer, komentarze, kosz i historia z „Cofnij”.

Zadanie cykliczne to jeden wiersz (jak w Todoist): po odhaczeniu termin przesuwa się na następne wystąpienie,
a każde odhaczenie trafia do task_completions (statystyki, passa).
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    Goal,
    Habit,
    HabitLog,
    ProjectNote,
    Task,
    TaskComment,
    TaskCompletion,
    TaskDependency,
    TaskFilter,
    TaskProject,
    TaskRule,
    TaskSection,
    TaskTemplate,
    TaskTombstone,
    TimeEntry,
    utcnow,
)
from . import changes, settings, shifts
from .changes import Changes, to_dict
from .recurrence import RecurrenceError, Series, normalize_rrule, parse_local, rrule_parts

ENTITIES = {
    "task.project": TaskProject,
    "task.section": TaskSection,
    "task.task": Task,
    "task.dependency": TaskDependency,
    "task.comment": TaskComment,
    "task.time": TimeEntry,
    "task.completion": TaskCompletion,
    "task.filter": TaskFilter,
    "task.template": TaskTemplate,
    "task.rule": TaskRule,
    "task.goal": Goal,
    "task.habit": Habit,
    "task.habitlog": HabitLog,
    "task.note": ProjectNote,
}
changes.register(ENTITIES)

DEFAULT_STATUSES = [
    {"id": "todo", "name": "Do zrobienia", "done": False},
    {"id": "doing", "name": "W toku", "done": False},
    {"id": "waiting", "name": "Czekam", "done": False},
    {"id": "blocked", "name": "Zablokowane", "done": False},
    {"id": "someday", "name": "Kiedyś / może", "done": False},
    {"id": "done", "name": "Zrobione", "done": True},
    {"id": "cancelled", "name": "Anulowane", "done": True},
]
FIELD_TYPES = {"text", "number", "money", "date", "select", "person", "link"}
SHIFT_ON = {"off", "codes", "after", "before", "first"}
TRASH_DAYS = 30
MAX_NEXT_DAYS = 800


class TaskError(ValueError):
    pass


def _zone(db: Session) -> ZoneInfo:
    return ZoneInfo(settings.get(db, "location.timezone"))


def local_now(db: Session) -> datetime:
    """Teraz na zegarze użytkownika (bez strefy), bo terminy zadań są lokalne."""
    return datetime.now(_zone(db)).replace(tzinfo=None, microsecond=0)


def is_open(task: Task) -> bool:
    return task.completed_at is None


def due_day(task: Task) -> date | None:
    return date.fromisoformat(task.due[:10]) if task.due else None


def is_recurring(task: Task) -> bool:
    return bool(task.rrule or task.shift_rule)


# --- walidacja -------------------------------------------------------------------------------------------


def _text(value, field: str, limit: int, required: bool = False) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise TaskError(f"{field}: wymagane")
    if len(text) > limit:
        raise TaskError(f"{field}: najwyżej {limit} znaków")
    return text


def _day(value, field: str) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError as error:
        raise TaskError(f"{field}: nieprawidłowa data {value!r}") from error


def _due(value) -> str | None:
    """Termin: sama data albo data z godziną (lokalnie)."""
    if value in (None, ""):
        return None
    text = str(value).strip()
    try:
        if len(text) <= 10:
            return date.fromisoformat(text).isoformat()
        moment = datetime.fromisoformat(text)
        return moment.replace(tzinfo=None, second=0, microsecond=0).isoformat(timespec="seconds")
    except ValueError as error:
        raise TaskError(f"termin: nieprawidłowa data {value!r}") from error


def _labels(value) -> list[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > 30:
        raise TaskError("etykiety: lista do 30 pozycji")
    out: list[str] = []
    for item in value:
        label = str(item or "").strip().lstrip("@#+").strip()
        if not label:
            continue
        if len(label) > 50:
            raise TaskError("etykieta: najwyżej 50 znaków")
        if label.casefold() not in {x.casefold() for x in out}:
            out.append(label)
    return out


def _checklist(value) -> list[dict]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > 200:
        raise TaskError("lista kontrolna: do 200 punktów")
    out = []
    for item in value:
        if isinstance(item, str):
            item = {"text": item}
        text = _text((item or {}).get("text"), "punkt listy", 500)
        if text:
            out.append({"text": text, "done": bool(item.get("done"))})
    return out


def _links(value) -> list[dict]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > 50:
        raise TaskError("linki: lista do 50 pozycji")
    out = []
    for item in value:
        url = str((item or {}).get("url") or "").strip()
        if not re.match(r"^(https?|mailto|tel|obsidian|file):", url) or len(url) > 2000:
            raise TaskError("link: adres http(s), mailto, tel albo file")
        out.append({"title": str(item.get("title") or "")[:200], "url": url})
    return out


def _reminders(value) -> list[dict]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > 10:
        raise TaskError("przypomnienia: najwyżej 10")
    out = []
    for item in value:
        if isinstance(item, int):
            item = {"minutes": item}
        if "at" in (item or {}):
            at = _due(item["at"])
            if not at or len(at) == 10:
                raise TaskError("przypomnienie: podaj datę i godzinę")
            out.append({"at": at})
        else:
            try:
                minutes = int((item or {}).get("minutes"))
            except (TypeError, ValueError) as error:
                raise TaskError("przypomnienie: liczba minut przed terminem") from error
            if not 0 <= minutes <= 40320:
                raise TaskError("przypomnienie: od 0 minut do 4 tygodni przed terminem")
            out.append({"minutes": minutes})
    return out


def _minutes(value, field: str) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise TaskError(f"{field}: liczba minut") from error
    if not 0 <= number <= 100_000:
        raise TaskError(f"{field}: od 0 do 100000 minut")
    return number


def project_statuses(project: TaskProject | None) -> list[dict]:
    return project.statuses if project is not None and project.statuses else DEFAULT_STATUSES


def _status_done(project: TaskProject | None, status: str) -> bool:
    return any(s["id"] == status and s.get("done") for s in project_statuses(project))


def _shift_rule(db: Session, value) -> dict | None:
    if not value:
        return None
    if not isinstance(value, dict) or value.get("on") not in SHIFT_ON:
        raise TaskError("powtarzanie wg grafiku: on = off | codes | after | before | first")
    try:
        calendar = shifts.get_calendar(db, int(value.get("calendar_id") or 0))
    except (LookupError, TypeError, ValueError) as error:
        raise TaskError("powtarzanie wg grafiku: nie ma takiego grafiku") from error
    codes = [str(c) for c in value.get("codes") or []]
    if value["on"] != "off" and not codes:
        raise TaskError("powtarzanie wg grafiku: wybierz rodzaje zmian")
    return {"calendar_id": calendar.id, "on": value["on"], "codes": codes}


def _custom(project: TaskProject | None, value) -> dict:
    if not value:
        return {}
    if not isinstance(value, dict):
        raise TaskError("pola własne: słownik")
    fields = {f["id"]: f for f in (project.fields if project else [])}
    out = {}
    for key, raw in value.items():
        spec = fields.get(key)
        if spec is None:
            raise TaskError(f"pole własne {key!r} nie istnieje w tym projekcie")
        if raw in (None, ""):
            continue
        kind = spec.get("type")
        if kind in ("number", "money"):
            try:
                raw = float(raw)
            except (TypeError, ValueError) as error:
                raise TaskError(f"{spec['name']}: liczba") from error
        elif kind == "date":
            raw = _day(raw, spec["name"])
        elif kind == "select" and raw not in (spec.get("options") or []):
            raise TaskError(f"{spec['name']}: wybierz jedną z opcji")
        else:
            raw = _text(raw, spec["name"], 2000)
        out[key] = raw
    return out


def get_project(db: Session, project_id: int) -> TaskProject:
    project = db.get(TaskProject, project_id)
    if project is None or project.deleted_at is not None:
        raise LookupError("nie ma takiego projektu")
    return project


def get_task(db: Session, task_id: int, include_deleted: bool = False) -> Task:
    task = db.get(Task, task_id)
    if task is None or (task.deleted_at is not None and not include_deleted):
        raise LookupError("nie ma takiego zadania")
    return task


TASK_FIELDS = (
    "project_id", "section_id", "parent_id", "title", "notes", "checklist", "labels", "priority", "status", "due",
    "deadline", "start_date", "estimate_minutes", "spent_minutes", "energy", "location", "color", "links", "urgent",
    "important", "waiting_for", "rrule", "repeat_from", "shift_rule", "reminders", "custom", "my_day", "top3",
    "milestone", "private", "sort_order",
)  # fmt: skip


def task_input(task: Task) -> dict:
    return {key: getattr(task, key) for key in TASK_FIELDS}


def clean_task(db: Session, data: dict, base: Task | None = None) -> dict:
    """Pełne, sprawdzone pola zadania (base = obecny stan przy edycji częściowej)."""
    unknown = set(data) - set(TASK_FIELDS) - {"id", "uid", "repeat_anchor", "completed", "dependencies"}
    if unknown:
        raise TaskError(f"nieznane pola: {', '.join(sorted(unknown))}")
    merged = {**(task_input(base) if base else {}), **data}
    out: dict = {"title": _text(merged.get("title"), "tytuł", 500, required=True)}
    parent = None
    if merged.get("parent_id"):
        parent = get_task(db, int(merged["parent_id"]))
        node = parent
        while node is not None:  # bez pętli: zadanie nie może być własnym przodkiem
            if base is not None and node.id == base.id:
                raise TaskError("zadanie nie może być podzadaniem samego siebie")
            node = db.get(Task, node.parent_id) if node.parent_id else None
        merged["project_id"] = parent.project_id
    out["parent_id"] = parent.id if parent else None
    project = get_project(db, int(merged["project_id"])) if merged.get("project_id") else None
    out["project_id"] = project.id if project else None
    section_id = merged.get("section_id")
    if section_id:
        section = db.get(TaskSection, int(section_id))
        if section is None or project is None or section.project_id != project.id:
            section_id = None  # sekcja z innego projektu (np. po przeniesieniu) przepada
    out["section_id"] = int(section_id) if section_id else None
    out["notes"] = _text(merged.get("notes"), "opis", 100_000)
    out["checklist"] = _checklist(merged.get("checklist"))
    out["labels"] = _labels(merged.get("labels"))
    try:
        priority = int(merged.get("priority") or 4)
    except (TypeError, ValueError) as error:
        raise TaskError("priorytet: 1–4") from error
    if priority not in (1, 2, 3, 4):
        raise TaskError("priorytet: 1–4")
    out["priority"] = priority
    status = str(merged.get("status") or "todo")
    if status not in {s["id"] for s in project_statuses(project)} | {s["id"] for s in DEFAULT_STATUSES}:
        raise TaskError(f"status {status!r} nie istnieje w tym projekcie")
    out["status"] = status
    out["due"] = _due(merged.get("due"))
    out["deadline"] = _day(merged.get("deadline"), "deadline")
    out["start_date"] = _day(merged.get("start_date"), "start")
    out["estimate_minutes"] = _minutes(merged.get("estimate_minutes"), "szacunek")
    out["spent_minutes"] = _minutes(merged.get("spent_minutes"), "czas") or 0
    energy = merged.get("energy") or None
    if energy not in (None, "high", "low"):
        raise TaskError("energia: high albo low")
    out["energy"] = energy
    out["location"] = _text(merged.get("location"), "miejsce", 300)
    out["color"] = merged.get("color") or None
    out["links"] = _links(merged.get("links"))
    for key in ("urgent", "important"):
        value = merged.get(key)
        out[key] = None if value is None else bool(value)
    out["waiting_for"] = _text(merged.get("waiting_for"), "czekam na", 200)
    out["reminders"] = _reminders(merged.get("reminders"))
    out["custom"] = _custom(project, merged.get("custom"))
    out["my_day"] = _day(merged.get("my_day"), "mój dzień")
    out["top3"] = _day(merged.get("top3"), "3 najważniejsze")
    out["milestone"] = bool(merged.get("milestone"))
    out["private"] = bool(merged.get("private"))
    out["sort_order"] = int(merged.get("sort_order") or 0)
    repeat_from = merged.get("repeat_from") or "due"
    if repeat_from not in ("due", "done"):
        raise TaskError("powtarzanie: od terminu albo od ukończenia")
    out["repeat_from"] = repeat_from
    out["shift_rule"] = _shift_rule(db, merged.get("shift_rule"))
    rrule = (merged.get("rrule") or "").strip() or None
    if rrule and out["shift_rule"]:
        raise TaskError("powtarzanie: albo reguła, albo wg grafiku")
    if out["shift_rule"] and not data.get("due") and (base is None or base.shift_rule != out["shift_rule"]):
        # pierwszy termin cyklu wg grafiku to najbliższy pasujący dzień (np. wolny), a nie po prostu dziś
        today = local_now(db).date()
        first = first_shift_day(db, out["shift_rule"], today)
        clock = out["due"][10:] if out["due"] else ""
        out["due"] = (first or today).isoformat() + clock
    if (rrule or out["shift_rule"]) and not out["due"]:
        out["due"] = local_now(db).date().isoformat()  # seria potrzebuje pierwszego terminu
    if rrule:
        try:
            rrule = normalize_rrule(rrule, None, len(out["due"]) == 10)
        except RecurrenceError as error:
            raise TaskError(str(error)) from error
    out["rrule"] = rrule
    previous_rule = (base.rrule, base.repeat_anchor) if base else (None, None)
    if rrule and (rrule != previous_rule[0] or not previous_rule[1]):
        # Nowa reguła = nowy początek serii. Ręczna zmiana terminu przesuwa tylko to jedno wystąpienie.
        out["repeat_anchor"] = out["due"]
    elif not rrule:
        out["repeat_anchor"] = None
    if out["start_date"] and out["deadline"] and out["deadline"] < out["start_date"]:
        raise TaskError("deadline nie może być przed startem")
    return out


# --- projekty, obszary, listy, sekcje -------------------------------------------------------------------


def _check_project(db: Session, values: dict, base: TaskProject | None = None) -> dict:
    out: dict = {}
    if "name" in values or base is None:
        out["name"] = _text(values.get("name"), "nazwa", 120, required=True)
    if "kind" in values:
        if values["kind"] not in ("area", "project", "list"):
            raise TaskError("rodzaj: area | project | list")
        out["kind"] = values["kind"]
    if "parent_id" in values:
        parent_id = values["parent_id"]
        if parent_id:
            parent = get_project(db, int(parent_id))
            node = parent
            while node is not None:
                if base is not None and node.id == base.id:
                    raise TaskError("projekt nie może być w samym sobie")
                node = db.get(TaskProject, node.parent_id) if node.parent_id else None
            out["parent_id"] = parent.id
        else:
            out["parent_id"] = None
    if "status" in values:
        if values["status"] not in ("active", "done", "archived"):
            raise TaskError("status projektu: active | done | archived")
        out["status"] = values["status"]
    for key in ("start_date", "due_date"):
        if key in values:
            out[key] = _day(values[key], key)
    if "statuses" in values:
        statuses = values["statuses"]
        if statuses:
            if not isinstance(statuses, list) or not 1 <= len(statuses) <= 20:
                raise TaskError("statusy: od 1 do 20")
            ids = set()
            clean = []
            for s in statuses:
                sid = re.sub(r"[^a-z0-9_-]", "", str(s.get("id") or s.get("name") or "").lower())[:30]
                if not sid or sid in ids:
                    raise TaskError("statusy: każdy potrzebuje unikalnego id")
                ids.add(sid)
                clean.append({"id": sid, "name": _text(s.get("name") or sid, "status", 40), "done": bool(s.get("done"))})
            if not any(s["done"] for s in clean):
                raise TaskError("statusy: przynajmniej jeden oznacza „zrobione”")
            out["statuses"] = clean
        else:
            out["statuses"] = None
    if "fields" in values:
        fields = values["fields"] or []
        if not isinstance(fields, list) or len(fields) > 30:
            raise TaskError("pola własne: do 30")
        clean = []
        for f in fields:
            if f.get("type") not in FIELD_TYPES:
                raise TaskError(f"pole własne: typ {sorted(FIELD_TYPES)}")
            fid = str(f.get("id") or uuid.uuid4().hex[:8])[:30]
            clean.append({"id": fid, "name": _text(f.get("name"), "nazwa pola", 60, required=True), "type": f["type"], "options": [str(o)[:60] for o in f.get("options") or []][:50]})
        out["fields"] = clean
    if "goal_id" in values:
        goal_id = values["goal_id"]
        if goal_id and db.get(Goal, int(goal_id)) is None:
            raise TaskError("nie ma takiego celu")
        out["goal_id"] = int(goal_id) if goal_id else None
    if "wip" in values:
        out["wip"] = {str(k): int(v) for k, v in (values["wip"] or {}).items() if v}
    if "view" in values:
        if values["view"] not in ("list", "board", "table", "gantt", "calendar", "matrix"):
            raise TaskError("widok: list | board | table | gantt | calendar | matrix")
        out["view"] = values["view"]
    for key, limit in (("color", 20), ("icon", 30)):
        if key in values and values[key] is not None:
            out[key] = _text(values[key], key, limit)
    if "description" in values:
        out["description"] = _text(values["description"], "opis", 20_000)
    for key in ("private", "caldav"):
        if key in values and values[key] is not None:
            out[key] = bool(values[key])
    if "sort_order" in values and values["sort_order"] is not None:
        out["sort_order"] = int(values["sort_order"])
    return out


def projects(db: Session, include_archived: bool = True) -> list[TaskProject]:
    query = select(TaskProject).where(TaskProject.deleted_at.is_(None)).order_by(TaskProject.sort_order, TaskProject.id)
    rows = list(db.scalars(query))
    return rows if include_archived else [p for p in rows if p.status != "archived"]


def descendants(db: Session, project_id: int) -> set[int]:
    rows = projects(db)
    children: dict[int | None, list[int]] = {}
    for p in rows:
        children.setdefault(p.parent_id, []).append(p.id)
    out, stack = {project_id}, [project_id]
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in out:
                out.add(child)
                stack.append(child)
    return out


def create_project(db: Session, values: dict, source: str = "user") -> TaskProject:
    data = _check_project(db, {"kind": "project", **values})
    data.setdefault("sort_order", (db.scalar(select(func.max(TaskProject.sort_order))) or 0) + 1)
    project = Changes(db, f"Nowy {'obszar' if data.get('kind') == 'area' else 'projekt'}: {data['name']}", source).create("task.project", TaskProject(**data, created_at=utcnow()))
    db.commit()
    return project


def update_project(db: Session, project_id: int, values: dict, source: str = "user") -> TaskProject:
    project = get_project(db, project_id)
    data = _check_project(db, values, project)
    Changes(db, f"Zmiana projektu: {project.name}", source).update("task.project", project, {**data, "sync_token": project.sync_token + 1})
    db.commit()
    return project


def delete_project(db: Session, project_id: int, source: str = "user") -> None:
    """Do kosza: projekt z podprojektami i zadaniami (da się przywrócić albo cofnąć w historii)."""
    project = get_project(db, project_id)
    ids = descendants(db, project_id)
    group = Changes(db, f"Usunięto projekt: {project.name}", source)
    now = utcnow()
    for task in db.scalars(select(Task).where(Task.project_id.in_(ids), Task.deleted_at.is_(None))):
        group.update("task.task", task, {"deleted_at": now})
    for row in db.scalars(select(TaskProject).where(TaskProject.id.in_(ids))):
        group.update("task.project", row, {"deleted_at": now, "sync_token": row.sync_token + 1})
    db.commit()


def project_dict(project: TaskProject, counts: dict[int, tuple[int, int]] | None = None) -> dict:
    out = to_dict(project)
    out["statuses"] = project_statuses(project)
    out["custom_statuses"] = bool(project.statuses)
    if counts is not None:
        done, total = counts.get(project.id, (0, 0))
        out["done"], out["total"] = done, total
        out["progress"] = round(done / total, 3) if total else 0.0
    return out


def project_counts(db: Session) -> dict[int, tuple[int, int]]:
    """(zrobione, wszystkie) zadania na projekt; anulowane się nie liczą."""
    rows = db.execute(
        select(Task.project_id, Task.completed_at.is_not(None), func.count())
        .where(Task.deleted_at.is_(None), Task.project_id.is_not(None), Task.status != "cancelled")
        .group_by(Task.project_id, Task.completed_at.is_not(None))
    )
    out: dict[int, list[int]] = {}
    for project_id, closed, count in rows:
        pair = out.setdefault(project_id, [0, 0])
        pair[1] += count
        if closed:
            pair[0] += count
    return {k: (v[0], v[1]) for k, v in out.items()}


def sections(db: Session, project_id: int) -> list[TaskSection]:
    return list(db.scalars(select(TaskSection).where(TaskSection.project_id == project_id).order_by(TaskSection.sort_order, TaskSection.id)))


def save_section(db: Session, project_id: int, name: str, section_id: int | None = None, sort_order: int | None = None) -> TaskSection:
    get_project(db, project_id)
    name = _text(name, "nazwa sekcji", 120, required=True)
    group = Changes(db, f"Sekcja: {name}")
    if section_id:
        section = db.get(TaskSection, section_id)
        if section is None or section.project_id != project_id:
            raise LookupError("nie ma takiej sekcji")
        group.update("task.section", section, {"name": name, **({"sort_order": sort_order} if sort_order is not None else {})})
    else:
        order = sort_order if sort_order is not None else (db.scalar(select(func.max(TaskSection.sort_order)).where(TaskSection.project_id == project_id)) or 0) + 1
        section = group.create("task.section", TaskSection(project_id=project_id, name=name, sort_order=order))
    db.commit()
    return section


def delete_section(db: Session, section_id: int) -> None:
    section = db.get(TaskSection, section_id)
    if section is None:
        raise LookupError("nie ma takiej sekcji")
    group = Changes(db, f"Usunięto sekcję: {section.name}")
    for task in db.scalars(select(Task).where(Task.section_id == section_id)):
        group.update("task.task", task, {"section_id": None})
    group.delete("task.section", section)
    db.commit()


# --- zadania ---------------------------------------------------------------------------------------------


def _bump(db: Session, *project_ids: int | None) -> None:
    """Numer wersji listy zadań (CalDAV w telefonie): zmiana w projekcie albo w skrzynce."""
    for project_id in set(project_ids):
        if project_id:
            project = db.get(TaskProject, project_id)
            if project is not None:
                project.sync_token += 1
    token = (db.scalar(select(func.max(Task.changed_token))) or 0) + 1
    return token


def _touch(task: Task, token: int) -> None:
    task.updated_at = utcnow()
    task.changed_token = token


def list_key(project_id: int | None) -> str:
    return str(project_id) if project_id else "inbox"


def record_move(db: Session, task: Task, old_project_id: int | None, token: int) -> None:
    """Zadanie przeszło do innej listy: telefon musi je usunąć ze starej (ślad dla synchronizacji CalDAV)."""
    if old_project_id != task.project_id and task.dav_name:
        db.add(TaskTombstone(list_key=list_key(old_project_id), dav_name=task.dav_name, token=token, deleted_at=utcnow()))


def create_task(db: Session, data: dict, source: str = "user", group: Changes | None = None) -> Task:
    values = clean_task(db, data)
    uid = str(data.get("uid") or f"{uuid.uuid4()}@osobisty-asystent")
    if db.scalar(select(Task.id).where(Task.uid == uid)) is not None:
        raise TaskError("zadanie o tym UID już istnieje")
    if not data.get("sort_order"):
        values["sort_order"] = (db.scalar(select(func.max(Task.sort_order))) or 0) + 1
    if _status_done(db.get(TaskProject, values["project_id"]) if values["project_id"] else None, values["status"]):
        values["completed_at"] = utcnow()
    own = group is None
    group = group or Changes(db, f"Nowe zadanie: {values['title']}", source)
    token = _bump(db, values["project_id"])
    task = Task(**values, uid=uid, dav_name=f"{re.sub(r'[^A-Za-z0-9@._-]', '_', uid)}.ics", created_at=utcnow(), updated_at=utcnow(), changed_token=token)
    group.create("task.task", task)
    for dep in data.get("dependencies") or []:
        _add_dependency(db, group, task.id, int(dep["depends_on_id"] if isinstance(dep, dict) else dep), *(_dep_kind(dep)))
    if own:
        db.commit()
        from . import taskrules  # noqa: PLC0415 (automatyzacje importują ten moduł)

        taskrules.on_event(db, "created", task)
    return task


def _dep_kind(dep) -> tuple[str, int]:
    if isinstance(dep, dict):
        return str(dep.get("kind") or "FS"), int(dep.get("lag_days") or 0)
    return "FS", 0


def update_task(db: Session, task_id: int, data: dict, source: str = "user", summary: str | None = None) -> Task:
    task = get_task(db, task_id)
    if "completed" in data:
        wanted = bool(data.pop("completed"))
        if wanted and is_open(task):
            complete_task(db, task_id, source)
        elif not wanted and not is_open(task):
            reopen_task(db, task_id, source)
        task = get_task(db, task_id)
        if not data:
            return task
    old_project = task.project_id
    values = clean_task(db, data, task)
    project = db.get(TaskProject, values["project_id"]) if values["project_id"] else None
    group = Changes(db, summary or f"Zmiana zadania: {task.title}", source)
    if values["status"] != task.status and _status_done(project, values["status"]) and is_open(task):
        db.flush()
        group.update("task.task", task, {k: v for k, v in values.items() if k != "status"})
        _complete(db, task, group, status=values["status"])
    else:
        if not _status_done(project, values["status"]) and not is_open(task):
            values["completed_at"] = None
        group.update("task.task", task, values)
    token = _bump(db, old_project, task.project_id)
    if values["project_id"] != old_project:
        # podzadania idą razem z rodzicem
        for child in _children(db, task.id):
            child_old = child.project_id
            group.update("task.task", child, {"project_id": values["project_id"], "section_id": None})
            _touch(child, token)
            record_move(db, child, child_old, token)
    _touch(task, token)
    record_move(db, task, old_project, token)
    db.commit()
    return task


def _children(db: Session, task_id: int) -> list[Task]:
    out, stack = [], [task_id]
    while stack:
        for child in db.scalars(select(Task).where(Task.parent_id == stack.pop(), Task.deleted_at.is_(None))):
            out.append(child)
            stack.append(child.id)
    return out


def bulk_update(db: Session, ids: list[int], data: dict, source: str = "user") -> int:
    """Edycja zbiorcza (projekt, termin, priorytet, etykieta, status) jedną operacją z jednym „Cofnij”."""
    if not ids:
        return 0
    group = Changes(db, f"Edycja zbiorcza: {len(ids)} zadań", source)
    add_labels = _labels(data.pop("add_labels", None))
    remove_labels = {x.casefold() for x in _labels(data.pop("remove_labels", None))}
    for task_id in ids:
        task = get_task(db, task_id)
        changes_for = dict(data)
        if add_labels or remove_labels:
            labels = [x for x in task.labels if x.casefold() not in remove_labels]
            changes_for["labels"] = labels + [x for x in add_labels if x.casefold() not in {y.casefold() for y in labels}]
        old_project = task.project_id
        values = clean_task(db, changes_for, task)
        group.update("task.task", task, values)
        token = _bump(db, old_project, task.project_id)
        _touch(task, token)
        record_move(db, task, old_project, token)
    db.commit()
    return len(ids)


def delete_task(db: Session, task_id: int, source: str = "user") -> None:
    task = get_task(db, task_id)
    group = Changes(db, f"Usunięto zadanie: {task.title}", source)
    now = utcnow()
    token = _bump(db, task.project_id)
    for row in [task, *_children(db, task.id)]:
        group.update("task.task", row, {"deleted_at": now, "changed_token": token})
    db.commit()


def restore_task(db: Session, task_id: int, source: str = "user") -> Task:
    task = get_task(db, task_id, include_deleted=True)
    if task.deleted_at is None:
        return task
    group = Changes(db, f"Przywrócono zadanie: {task.title}", source)
    values: dict = {"deleted_at": None}
    if task.project_id and (project := db.get(TaskProject, task.project_id)) is not None and project.deleted_at is not None:
        values["project_id"] = None  # projekt dalej w koszu: zadanie wraca do skrzynki
        values["section_id"] = None
    token = _bump(db, values.get("project_id", task.project_id))
    group.update("task.task", task, {**values, "changed_token": token})
    for child in db.scalars(select(Task).where(Task.parent_id == task.id, Task.deleted_at.is_not(None))):
        group.update("task.task", child, {**values, "changed_token": token})
    db.commit()
    return task


def trash(db: Session) -> list[dict]:
    projects_in_trash = list(db.scalars(select(TaskProject).where(TaskProject.deleted_at.is_not(None)).order_by(TaskProject.deleted_at.desc())))
    hidden = {p.id for p in projects_in_trash}  # zadania usuniętego projektu wracają razem z nim
    rows = [
        t
        for t in db.scalars(select(Task).where(Task.deleted_at.is_not(None), Task.parent_id.is_(None)).order_by(Task.deleted_at.desc()).limit(500))
        if t.project_id not in hidden
    ]
    return [
        *({"kind": "project", "id": p.id, "title": p.name, "deleted_at": p.deleted_at.isoformat()} for p in projects_in_trash),
        *({"kind": "task", "id": t.id, "title": t.title, "project_id": t.project_id, "deleted_at": t.deleted_at.isoformat()} for t in rows),
    ]


def restore_project(db: Session, project_id: int, source: str = "user") -> TaskProject:
    project = db.get(TaskProject, project_id)
    if project is None:
        raise LookupError("nie ma takiego projektu")
    group = Changes(db, f"Przywrócono projekt: {project.name}", source)
    stamp = project.deleted_at
    if project.parent_id and (parent := db.get(TaskProject, project.parent_id)) is not None and parent.deleted_at is not None:
        group.update("task.project", project, {"parent_id": None})
    ids = descendants(db, project_id)
    for row in db.scalars(select(TaskProject).where(TaskProject.id.in_(ids), TaskProject.deleted_at == stamp)):
        group.update("task.project", row, {"deleted_at": None, "sync_token": row.sync_token + 1})
    for task in db.scalars(select(Task).where(Task.project_id.in_(ids), Task.deleted_at == stamp)):
        group.update("task.task", task, {"deleted_at": None})
    db.commit()
    return project


def purge(db: Session, now: datetime | None = None) -> int:
    """Kosz po 30 dniach: usuwa na stałe (bez historii, tak jak opróżnianie kosza)."""
    limit = (now or utcnow()) - timedelta(days=TRASH_DAYS)
    count = 0
    token = (db.scalar(select(func.max(Task.changed_token))) or 0) + 1
    for task in db.scalars(select(Task).where(Task.deleted_at.is_not(None), Task.deleted_at < limit)):
        if task.dav_name:
            db.add(TaskTombstone(list_key=list_key(task.project_id), dav_name=task.dav_name, token=token, deleted_at=utcnow()))
        db.delete(task)
        count += 1
    for project in db.scalars(select(TaskProject).where(TaskProject.deleted_at.is_not(None), TaskProject.deleted_at < limit)):
        db.delete(project)
        count += 1
    db.commit()
    return count


# --- odhaczanie i powtarzanie ----------------------------------------------------------------------------


def _shift_match(rule: dict, day: date, days: dict) -> bool:
    codes = set(rule.get("codes") or [])
    today_codes, working = days.get(day, (set(), False))
    if rule["on"] == "off":
        return not working
    if rule["on"] == "codes":
        return bool(today_codes & codes)
    yesterday, _ = days.get(day - timedelta(days=1), (set(), False))
    tomorrow, _ = days.get(day + timedelta(days=1), (set(), False))
    if rule["on"] == "after":  # pierwszy dzień po bloku (np. po nockach)
        return bool(yesterday & codes) and not (today_codes & codes)
    if rule["on"] == "before":  # dzień przed pierwszą zmianą bloku (np. przed nockami)
        return bool(tomorrow & codes) and not (today_codes & codes)
    return bool(today_codes & codes) and not (yesterday & codes)  # first: pierwszy dzień bloku


def shift_days(db: Session, calendar_id: int, first: date, last: date) -> dict[date, tuple[set[str], bool]]:
    from .events import _ShiftDays  # noqa: PLC0415

    return _ShiftDays(db).get(calendar_id, first, last)


def first_shift_day(db: Session, rule: dict, start: date, days: int = 400) -> date | None:
    """Najbliższy dzień od `start` (włącznie) pasujący do reguły wg grafiku."""
    found = shift_days(db, rule["calendar_id"], start - timedelta(days=1), start + timedelta(days=days))
    day = start
    while day <= start + timedelta(days=days):
        if _shift_match(rule, day, found):
            return day
        day += timedelta(days=1)
    return None


def next_due(db: Session, task: Task, done_day: date, today: date) -> str | None:
    """Następny termin zadania cyklicznego albo None, gdy seria się skończyła."""
    current = parse_local(task.due)
    has_time = isinstance(current, datetime)
    clock = current.time() if has_time else time()
    if task.shift_rule:
        base = due_day(task) if task.repeat_from == "due" else done_day
        rule = task.shift_rule
        days = shift_days(db, rule["calendar_id"], base, base + timedelta(days=400))
        day = base + timedelta(days=1)
        while day <= base + timedelta(days=400):
            if day >= today and _shift_match(rule, day, days):
                return (datetime.combine(day, clock).isoformat(timespec="seconds")) if has_time else day.isoformat()
            day += timedelta(days=1)
        return None
    if not task.rrule:
        return None
    if task.repeat_from == "done":
        parts = rrule_parts(task.rrule)
        until = parts.pop("UNTIL", None)
        parts.pop("COUNT", None)
        start = datetime.combine(done_day, clock)
        series = Series(start, ";".join(f"{k}={v}" for k, v in parts.items()))
        found = series.starts_between(start + timedelta(seconds=1), start + timedelta(days=MAX_NEXT_DAYS))
        nxt = found[0] if found else None
        if nxt and until and nxt.strftime("%Y%m%dT%H%M%S" if "T" in until else "%Y%m%d") > until:
            return None
    else:
        anchor = parse_local(task.repeat_anchor or task.due)
        anchor_dt = anchor if isinstance(anchor, datetime) else datetime.combine(anchor, time())
        current_dt = current if has_time else datetime.combine(current, time())
        lower = max(current_dt + timedelta(seconds=1), datetime.combine(today, time()))
        found = Series(anchor_dt, task.rrule).starts_between(lower, lower + timedelta(days=MAX_NEXT_DAYS))
        nxt = found[0] if found else None
    if nxt is None:
        return None
    return nxt.isoformat(timespec="seconds") if has_time else nxt.date().isoformat()


def _stop_timers(db: Session, group: Changes, task_id: int | None = None) -> None:
    query = select(TimeEntry).where(TimeEntry.ended_at.is_(None))
    if task_id is not None:
        query = query.where(TimeEntry.task_id == task_id)
    now = utcnow()
    for entry in db.scalars(query):
        minutes = max(0, round((now - entry.started_at).total_seconds() / 60))
        group.update("task.time", entry, {"ended_at": now, "minutes": minutes})
        task = db.get(Task, entry.task_id)
        if task is not None:
            group.update("task.task", task, {"spent_minutes": task.spent_minutes + minutes})


def _complete(db: Session, task: Task, group: Changes, status: str = "done") -> str | None:
    """Odhacza zadanie w ramach operacji `group`. Zwraca nowy termin zadania cyklicznego (albo None)."""
    _stop_timers(db, group, task.id)
    now = local_now(db)
    group.create(
        "task.completion",
        TaskCompletion(task_id=task.id, title=task.title, due=task.due, estimate_minutes=task.estimate_minutes, spent_minutes=task.spent_minutes, completed_at=utcnow()),
    )
    nxt = next_due(db, task, now.date(), now.date()) if is_recurring(task) and status != "cancelled" else None
    if nxt:
        reset = [{**item, "done": False} for item in task.checklist]
        group.update("task.task", task, {"due": nxt, "status": "todo", "checklist": reset, "spent_minutes": 0, "my_day": None, "top3": None, "completed_at": None})
        for child in _children(db, task.id):
            if not is_open(child):
                group.update("task.task", child, {"completed_at": None, "status": "todo"})
        return nxt
    group.update("task.task", task, {"status": status, "completed_at": utcnow()})
    for child in _children(db, task.id):
        if is_open(child):
            group.update("task.task", child, {"status": status, "completed_at": utcnow()})
    return None


def complete_task(db: Session, task_id: int, source: str = "user", status: str = "done") -> dict:
    task = get_task(db, task_id)
    if not is_open(task):
        raise TaskError("zadanie jest już zamknięte")
    group = Changes(db, f"{'Anulowano' if status == 'cancelled' else 'Zrobione'}: {task.title}", source)
    nxt = _complete(db, task, group, status)
    _touch(task, _bump(db, task.project_id))
    db.commit()
    from . import taskrules  # noqa: PLC0415

    taskrules.on_event(db, "completed", task)
    return {"id": task.id, "next_due": nxt, "group_id": group.group_id}


def reopen_task(db: Session, task_id: int, source: str = "user") -> Task:
    task = get_task(db, task_id)
    if is_open(task):
        return task
    group = Changes(db, f"Przywrócono do zrobienia: {task.title}", source)
    group.update("task.task", task, {"status": "todo", "completed_at": None})
    _touch(task, _bump(db, task.project_id))
    db.commit()
    return task


def skip_occurrence(db: Session, task_id: int, source: str = "user") -> Task:
    """„Pomiń to wystąpienie”: termin na następne, bez zapisu ukończenia."""
    task = get_task(db, task_id)
    if not is_recurring(task):
        raise TaskError("to nie jest zadanie cykliczne")
    today = local_now(db).date()
    nxt = next_due(db, task, max(today, due_day(task) or today), today)
    group = Changes(db, f"Pominięto wystąpienie: {task.title}", source)
    if nxt is None:
        group.update("task.task", task, {"status": "cancelled", "completed_at": utcnow()})
    else:
        group.update("task.task", task, {"due": nxt})
    _touch(task, _bump(db, task.project_id))
    db.commit()
    return task


def postpone_overdue(db: Session, target: str | None = None, source: str = "user") -> int:
    """„Przenieś zaległe” na wskazany dzień (domyślnie dziś), z zachowaniem godziny."""
    today = local_now(db).date()
    day = date.fromisoformat(target) if target else today
    group = Changes(db, f"Przeniesiono zaległe na {day.isoformat()}", source)
    count = 0
    for task in db.scalars(select(Task).where(Task.deleted_at.is_(None), Task.completed_at.is_(None), Task.due.is_not(None))):
        if due_day(task) < today:
            new = day.isoformat() + task.due[10:]
            group.update("task.task", task, {"due": new})
            _touch(task, _bump(db, task.project_id))
            count += 1
    db.commit()
    return count


# --- zależności, komentarze, czas -----------------------------------------------------------------------


def _would_cycle(db: Session, task_id: int, depends_on_id: int) -> bool:
    """Czy depends_on_id (pośrednio) zależy już od task_id."""
    stack, seen = [depends_on_id], set()
    while stack:
        current = stack.pop()
        if current == task_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        stack.extend(db.scalars(select(TaskDependency.depends_on_id).where(TaskDependency.task_id == current)))
    return False


def _add_dependency(db: Session, group: Changes, task_id: int, depends_on_id: int, kind: str = "FS", lag: int = 0) -> TaskDependency:
    if kind not in ("FS", "SS", "FF"):
        raise TaskError("zależność: FS, SS albo FF")
    if task_id == depends_on_id:
        raise TaskError("zadanie nie może zależeć od siebie")
    get_task(db, depends_on_id)
    if _would_cycle(db, task_id, depends_on_id):
        raise TaskError("ta zależność tworzy pętlę")
    existing = db.scalar(select(TaskDependency).where(TaskDependency.task_id == task_id, TaskDependency.depends_on_id == depends_on_id))
    if existing:
        return group.update("task.dependency", existing, {"kind": kind, "lag_days": int(lag)})
    return group.create("task.dependency", TaskDependency(task_id=task_id, depends_on_id=depends_on_id, kind=kind, lag_days=int(lag)))


def add_dependency(db: Session, task_id: int, depends_on_id: int, kind: str = "FS", lag: int = 0, source: str = "user") -> TaskDependency:
    task = get_task(db, task_id)
    group = Changes(db, f"Zależność: {task.title}", source)
    dep = _add_dependency(db, group, task_id, depends_on_id, kind, lag)
    db.commit()
    return dep


def remove_dependency(db: Session, dependency_id: int, source: str = "user") -> None:
    dep = db.get(TaskDependency, dependency_id)
    if dep is None:
        raise LookupError("nie ma takiej zależności")
    Changes(db, "Usunięto zależność", source).delete("task.dependency", dep)
    db.commit()


def dependencies(db: Session, task_ids: list[int] | None = None) -> list[TaskDependency]:
    query = select(TaskDependency)
    if task_ids is not None:
        query = query.where(TaskDependency.task_id.in_(task_ids) | TaskDependency.depends_on_id.in_(task_ids))
    return list(db.scalars(query))


def blocked_ids(db: Session, rows: list[Task] | None = None) -> set[int]:
    """Zadania, które czekają na niezakończone poprzedniki (FS/FF) albo nierozpoczęte (SS)."""
    state = {t.id: t for t in (rows if rows is not None else db.scalars(select(Task).where(Task.deleted_at.is_(None))))}
    out = set()
    for dep in db.scalars(select(TaskDependency)):
        before = state.get(dep.depends_on_id) or db.get(Task, dep.depends_on_id)
        if before is None or before.deleted_at is not None:
            continue
        if dep.kind == "SS":
            if is_open(before) and before.status == "todo" and before.spent_minutes == 0:
                out.add(dep.task_id)
        elif is_open(before):
            out.add(dep.task_id)
    return out


def add_comment(db: Session, task_id: int, text: str, source: str = "user") -> TaskComment:
    task = get_task(db, task_id)
    text = _text(text, "komentarz", 20_000, required=True)
    comment = Changes(db, f"Komentarz: {task.title}", source).create("task.comment", TaskComment(task_id=task_id, text=text, created_at=utcnow()))
    db.commit()
    return comment


def delete_comment(db: Session, comment_id: int, source: str = "user") -> None:
    comment = db.get(TaskComment, comment_id)
    if comment is None:
        raise LookupError("nie ma takiego komentarza")
    Changes(db, "Usunięto komentarz", source).delete("task.comment", comment)
    db.commit()


def comments(db: Session, task_id: int) -> list[TaskComment]:
    return list(db.scalars(select(TaskComment).where(TaskComment.task_id == task_id).order_by(TaskComment.id)))


def start_timer(db: Session, task_id: int, kind: str = "timer") -> TimeEntry:
    task = get_task(db, task_id)
    if kind not in ("timer", "pomodoro"):
        raise TaskError("timer: timer albo pomodoro")
    group = Changes(db, f"Start: {task.title}")
    _stop_timers(db, group)  # naraz liczy się jedno zadanie
    entry = group.create("task.time", TimeEntry(task_id=task_id, started_at=utcnow(), kind=kind))
    if task.status == "todo":
        group.update("task.task", task, {"status": "doing"})
        _touch(task, _bump(db, task.project_id))
    db.commit()
    return entry


def stop_timer(db: Session) -> TimeEntry | None:
    running = db.scalar(select(TimeEntry).where(TimeEntry.ended_at.is_(None)))
    if running is None:
        return None
    group = Changes(db, "Stop timera")
    _stop_timers(db, group)
    db.commit()
    return running


def add_time(db: Session, task_id: int, minutes: int, day: str | None = None) -> TimeEntry:
    task = get_task(db, task_id)
    minutes = _minutes(minutes, "czas") or 0
    if minutes <= 0:
        raise TaskError("czas: więcej niż 0 minut")
    group = Changes(db, f"Czas: {task.title} +{minutes} min")
    end = utcnow() if not day else datetime.combine(date.fromisoformat(day), time(12), _zone(db))
    entry = group.create("task.time", TimeEntry(task_id=task_id, started_at=end - timedelta(minutes=minutes), ended_at=end, minutes=minutes, kind="manual"))
    group.update("task.task", task, {"spent_minutes": task.spent_minutes + minutes})
    db.commit()
    return entry


def running_timer(db: Session) -> dict | None:
    entry = db.scalar(select(TimeEntry).where(TimeEntry.ended_at.is_(None)))
    if entry is None:
        return None
    task = db.get(Task, entry.task_id)
    return {"id": entry.id, "task_id": entry.task_id, "title": task.title if task else "", "kind": entry.kind, "started_at": entry.started_at.isoformat()}


def time_entries(db: Session, task_id: int) -> list[TimeEntry]:
    return list(db.scalars(select(TimeEntry).where(TimeEntry.task_id == task_id).order_by(TimeEntry.started_at.desc())))


# --- mój dzień i 3 najważniejsze ----------------------------------------------------------------------


def set_my_day(db: Session, task_id: int, on: bool, day: str | None = None) -> Task:
    task = get_task(db, task_id)
    day = _day(day, "dzień") or local_now(db).date().isoformat()
    group = Changes(db, f"{'Mój dzień' if on else 'Usunięto z Mojego dnia'}: {task.title}")
    group.update("task.task", task, {"my_day": day if on else None, **({} if on else {"top3": None})})
    db.commit()
    return task


def set_top3(db: Session, task_id: int, on: bool, day: str | None = None) -> Task:
    task = get_task(db, task_id)
    day = _day(day, "dzień") or local_now(db).date().isoformat()
    if on:
        chosen = db.scalar(select(func.count()).select_from(Task).where(Task.top3 == day, Task.deleted_at.is_(None), Task.id != task_id)) or 0
        if chosen >= 3:
            raise TaskError("na ten dzień są już 3 najważniejsze zadania")
    group = Changes(db, f"{'3 najważniejsze' if on else 'Usunięto z 3 najważniejszych'}: {task.title}")
    group.update("task.task", task, {"top3": day if on else None, **({"my_day": day} if on else {})})
    db.commit()
    return task


# --- historia, filtry, szablony ------------------------------------------------------------------------


def history(db: Session, limit: int = 100) -> list[dict]:
    return changes.history(db, ENTITIES.keys(), limit)


def task_history(db: Session, task_id: int, limit: int = 50) -> list[dict]:
    """Dziennik zmian jednego zadania (pola przed i po)."""
    from ..models import ChangeLog  # noqa: PLC0415

    rows = db.scalars(select(ChangeLog).where(ChangeLog.entity == "task.task", ChangeLog.entity_id == task_id).order_by(ChangeLog.id.desc()).limit(limit))
    out = []
    for row in rows:
        before, after = row.before or {}, row.after or {}
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k) and k not in ("updated_at", "changed_token", "sort_order"))
        out.append({"at": row.at.isoformat(), "summary": row.summary, "source": row.source, "action": row.action, "fields": changed, "undone": row.undone, "group_id": row.group_id})
    return out


def undo(db: Session, group_id: str) -> str:
    def after(group: Changes, rows) -> None:
        token = (db.scalar(select(func.max(Task.changed_token))) or 0) + 1
        for row in rows:
            if row.entity == "task.task":
                task = db.get(Task, row.entity_id)
                if task is not None:
                    task.changed_token = token
                    left = (row.after or {}).get("project_id")
                    if row.action == "update" and left != task.project_id:
                        record_move(db, task, left, token)
                    if task.project_id and (project := db.get(TaskProject, task.project_id)) is not None:
                        project.sync_token += 1

    return changes.undo(db, group_id, after)


def _named(db: Session, model, entity: str, values: dict, row_id: int | None, label: str):
    group = Changes(db, f"{label}: {values.get('name', '')}")
    if row_id:
        row = db.get(model, row_id)
        if row is None:
            raise LookupError("nie ma takiego elementu")
        group.update(entity, row, values)
    else:
        row = group.create(entity, model(**values))
    db.commit()
    return row


def save_filter(db: Session, values: dict, filter_id: int | None = None) -> TaskFilter:
    from . import taskquery  # noqa: PLC0415

    data = {"name": _text(values.get("name"), "nazwa", 80, required=True), "query": _text(values.get("query"), "zapytanie", 2000, required=True)}
    taskquery.compile_query(data["query"])  # błąd składni od razu, nie przy otwarciu widoku
    for key in ("view", "group_by", "sort_by", "color"):
        if values.get(key) is not None:
            data[key] = str(values[key])[:20]
    if values.get("sort_order") is not None:
        data["sort_order"] = int(values["sort_order"])
    return _named(db, TaskFilter, "task.filter", data, filter_id, "Filtr")


def delete_named(db: Session, model, entity: str, row_id: int, label: str) -> None:
    row = db.get(model, row_id)
    if row is None:
        raise LookupError("nie ma takiego elementu")
    Changes(db, f"Usunięto {label}").delete(entity, row)
    db.commit()


# --- słowniki dla API ------------------------------------------------------------------------------------


def eisenhower(task: Task, today: date) -> tuple[bool, bool]:
    """(pilne, ważne): własny wybór albo z terminów i priorytetu."""
    important = task.important if task.important is not None else task.priority <= 2
    if task.urgent is not None:
        urgent = task.urgent
    else:
        soon = today + timedelta(days=2)
        urgent = bool((task.due and due_day(task) <= soon) or (task.deadline and date.fromisoformat(task.deadline) <= today + timedelta(days=3)))
    return urgent, important


def task_dict(task: Task, today: date, blocked: set[int] | None = None, counts: dict[int, tuple[int, int]] | None = None) -> dict:
    out = {key: getattr(task, key) for key in TASK_FIELDS}
    urgent, important = eisenhower(task, today)
    done_sub, total_sub = (counts or {}).get(task.id, (0, 0))
    checklist_done = sum(1 for item in task.checklist if item["done"])
    out.update(
        id=task.id,
        uid=task.uid,
        repeat_anchor=task.repeat_anchor,
        completed=task.completed_at is not None,
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
        created_at=task.created_at.isoformat(),
        updated_at=task.updated_at.isoformat(),
        deleted_at=task.deleted_at.isoformat() if task.deleted_at else None,
        recurring=is_recurring(task),
        overdue=bool(task.due and task.completed_at is None and due_day(task) < today),
        blocked=task.id in (blocked or set()) or task.status == "blocked",
        is_urgent=urgent,
        is_important=important,
        subtasks_done=done_sub,
        subtasks_total=total_sub,
        checklist_done=checklist_done,
        block_event_id=task.block_event_id,
        baseline_start=task.baseline_start,
        baseline_due=task.baseline_due,
    )
    return out


def subtask_counts(rows: list[Task]) -> dict[int, tuple[int, int]]:
    out: dict[int, list[int]] = {}
    for task in rows:
        if task.parent_id and task.status != "cancelled":
            pair = out.setdefault(task.parent_id, [0, 0])
            pair[1] += 1
            if task.completed_at is not None:
                pair[0] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def all_tasks(db: Session, include_closed: bool = False) -> list[Task]:
    query = select(Task).where(Task.deleted_at.is_(None))
    if not include_closed:
        query = query.where(Task.completed_at.is_(None))
    return list(db.scalars(query.order_by(Task.sort_order, Task.id)))
