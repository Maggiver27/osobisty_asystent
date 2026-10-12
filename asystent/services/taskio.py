"""Import i eksport zadań (ZAD-91…93): JSON (pełna kopia), CSV, Markdown, iCalendar (VTODO) i migracja z Todoist.

Todoist: z tokenem API (Ustawienia → Integracje → Token API w Todoist) albo z pliku CSV wyeksportowanego
z projektu. Zadania z Todoist dostają UID `todoist-<id>`, więc ponowny import ich nie dubluje.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Goal, Habit, HabitLog, Task, TaskComment, TaskDependency, TaskFilter, TaskProject, TaskRule, TaskSection, TaskTemplate
from . import quickadd, settings, vtodo
from . import tasks as T
from .changes import Changes, to_dict

FORMAT = "osobisty-asystent/zadania"
TODOIST = "https://api.todoist.com/api/v1"
CSV_COLUMNS = ["title", "project", "section", "parent", "due", "deadline", "start_date", "priority", "labels", "status", "estimate_minutes", "energy", "notes", "completed"]
HEADER_ALIASES = {
    "tytuł": "title", "tytul": "title", "zadanie": "title", "task": "title", "content": "title", "name": "title",
    "projekt": "project", "sekcja": "section", "rodzic": "parent", "termin": "due", "due date": "due", "date": "due",
    "priorytet": "priority", "etykiety": "labels", "tags": "labels", "opis": "notes", "description": "notes",
    "szacunek": "estimate_minutes", "energia": "energy", "start": "start_date", "zrobione": "completed",
}  # fmt: skip


class ImportError_(ValueError):
    pass


# --- JSON -------------------------------------------------------------------------------------------------


def export_json(db: Session) -> dict:
    models = {
        "projects": TaskProject, "sections": TaskSection, "tasks": Task, "dependencies": TaskDependency, "comments": TaskComment,
        "filters": TaskFilter, "rules": TaskRule, "templates": TaskTemplate, "goals": Goal, "habits": Habit, "habit_logs": HabitLog,
    }  # fmt: skip
    out: dict = {"format": FORMAT, "version": 1, "exported_at": datetime.now(ZoneInfo("UTC")).isoformat()}
    for key, model in models.items():
        query = select(model)
        if hasattr(model, "deleted_at"):
            query = query.where(model.deleted_at.is_(None))
        out[key] = [to_dict(row) for row in db.scalars(query)]
    return out


def import_json(db: Session, data: dict, source: str = "import") -> dict:
    """Dokłada dane z kopii (nowe numery, te same UID). Zadania o istniejącym UID są pomijane."""
    if data.get("format") != FORMAT:
        raise ImportError_("to nie jest kopia zadań z Osobistego asystenta")
    group = Changes(db, "Import zadań z pliku", source)
    goal_ids: dict[int, int] = {}
    for row in data.get("goals", []):
        goal = group.create("task.goal", Goal(**{k: row[k] for k in ("name", "period", "description", "key_results", "color", "status") if k in row}))
        goal_ids[row["id"]] = goal.id
    project_ids: dict[int, int] = {}
    pending = list(data.get("projects", []))
    while pending:
        progressed = False
        for row in list(pending):
            if row.get("parent_id") and row["parent_id"] not in project_ids:
                continue
            values = {k: row[k] for k in ("kind", "name", "color", "icon", "description", "status", "start_date", "due_date", "statuses", "fields", "wip", "view", "private", "caldav", "sort_order") if k in row}
            values["parent_id"] = project_ids.get(row.get("parent_id"))
            values["goal_id"] = goal_ids.get(row.get("goal_id"))
            project_ids[row["id"]] = group.create("task.project", TaskProject(**values)).id
            pending.remove(row)
            progressed = True
        if not progressed:
            raise ImportError_("projekty w pliku mają zapętlone rodzicielstwo")
    section_ids = {}
    for row in data.get("sections", []):
        if row["project_id"] in project_ids:
            section_ids[row["id"]] = group.create("task.section", TaskSection(project_id=project_ids[row["project_id"]], name=row["name"], sort_order=row.get("sort_order", 0))).id
    task_ids: dict[int, int] = {}
    skipped = 0
    rows = sorted(data.get("tasks", []), key=lambda r: (r.get("parent_id") is not None, r["id"]))
    for row in rows:
        if db.scalar(select(Task.id).where(Task.uid == row["uid"])) is not None:
            skipped += 1
            continue
        values = {k: row[k] for k in T.TASK_FIELDS if k in row and k not in ("project_id", "section_id", "parent_id")}
        values["project_id"] = project_ids.get(row.get("project_id"))
        values["section_id"] = section_ids.get(row.get("section_id"))
        values["parent_id"] = task_ids.get(row.get("parent_id"))
        task = T.create_task(db, {**values, "uid": row["uid"]}, source, group=group)
        if row.get("completed_at"):
            task.completed_at = datetime.fromisoformat(row["completed_at"])
        task_ids[row["id"]] = task.id
    for row in data.get("dependencies", []):
        if row["task_id"] in task_ids and row["depends_on_id"] in task_ids:
            group.create("task.dependency", TaskDependency(task_id=task_ids[row["task_id"]], depends_on_id=task_ids[row["depends_on_id"]], kind=row.get("kind", "FS"), lag_days=row.get("lag_days", 0)))
    for row in data.get("comments", []):
        if row["task_id"] in task_ids:
            group.create("task.comment", TaskComment(task_id=task_ids[row["task_id"]], text=row["text"], created_at=datetime.fromisoformat(row["created_at"])))
    for key, model, entity in (("filters", TaskFilter, "task.filter"), ("templates", TaskTemplate, "task.template")):
        for row in data.get(key, []):
            group.create(entity, model(**{k: v for k, v in row.items() if k != "id"}))
    habit_ids = {}
    for row in data.get("habits", []):
        habit_ids[row["id"]] = group.create("task.habit", Habit(**{k: v for k, v in row.items() if k not in ("id", "created_at")})).id
    for row in data.get("habit_logs", []):
        if row["habit_id"] in habit_ids:
            group.create("task.habitlog", HabitLog(habit_id=habit_ids[row["habit_id"]], day=row["day"], count=row.get("count", 1), note=row.get("note", "")))
    db.commit()
    return {"projects": len(project_ids), "tasks": len(task_ids), "skipped": skipped}


# --- CSV i Markdown -------------------------------------------------------------------------------------


def _project_names(db: Session) -> dict[int, str]:
    return {p.id: p.name for p in T.projects(db)}


def export_csv(db: Session, rows: list[Task] | None = None) -> str:
    rows = rows if rows is not None else T.all_tasks(db, include_closed=True)
    names = _project_names(db)
    sections = {s.id: s.name for s in db.scalars(select(TaskSection))}
    titles = {t.id: t.title for t in rows}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for t in rows:
        writer.writerow([
            _safe(t.title), _safe(names.get(t.project_id, "")), _safe(sections.get(t.section_id, "")), _safe(titles.get(t.parent_id, "")),
            t.due or "", t.deadline or "", t.start_date or "", t.priority, _safe(", ".join(t.labels)), t.status, t.estimate_minutes or "",
            t.energy or "", _safe(t.notes), "tak" if t.completed_at else "nie",
        ])  # fmt: skip
    return "﻿" + buffer.getvalue()


def _safe(value: str) -> str:
    text = value or ""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def import_csv(db: Session, text: str, source: str = "import") -> dict:
    """CSV z nagłówkiem (kolumny PL albo EN, jak w eksporcie). Projekty i sekcje tworzone w razie potrzeby."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    if not reader.fieldnames:
        raise ImportError_("pusty plik CSV")
    columns = {name: HEADER_ALIASES.get(name.strip().lower(), name.strip().lower()) for name in reader.fieldnames}
    if "title" not in columns.values():
        if {"type", "content"} <= {c.strip().lower() for c in reader.fieldnames}:
            return import_todoist_csv(db, text, None, source)
        raise ImportError_("brak kolumny z tytułem (title / tytuł)")
    group = Changes(db, "Import zadań z CSV", source)
    projects = {p.name.casefold(): p for p in T.projects(db)}
    created = 0
    by_title: dict[str, Task] = {}
    now = T.local_now(db)
    for raw in reader:
        row = {columns[k]: (v or "").strip() for k, v in raw.items() if k is not None}
        if not row.get("title"):
            continue
        data: dict = {"title": row["title"].lstrip("'")}
        if row.get("project"):
            project = projects.get(row["project"].casefold())
            if project is None:
                project = group.create("task.project", TaskProject(**T._check_project(db, {"name": row["project"], "kind": "project"})))
                projects[project.name.casefold()] = project
            data["project_id"] = project.id
        for key in ("due", "deadline", "start_date", "status", "energy", "notes"):
            if row.get(key):
                data[key] = row[key]
        if row.get("due") and not row["due"][:4].isdigit():
            parsed = quickadd.parse(row["due"], now)  # „jutro”, „every day”…
            data["due"] = parsed.day.isoformat() if parsed.day else None
            if parsed.rrule:
                data["rrule"] = parsed.rrule
        if row.get("priority"):
            text_priority = row["priority"].lower().lstrip("p")
            data["priority"] = int(text_priority) if text_priority.isdigit() and 1 <= int(text_priority) <= 4 else 4
        if row.get("labels"):
            data["labels"] = [x.strip() for x in row["labels"].replace(";", ",").split(",") if x.strip()]
        if row.get("estimate_minutes", "").isdigit():
            data["estimate_minutes"] = int(row["estimate_minutes"])
        if row.get("parent") and row["parent"] in by_title:
            data["parent_id"] = by_title[row["parent"]].id
        task = T.create_task(db, data, source, group=group)
        if row.get("completed", "").lower() in ("tak", "yes", "true", "1", "x"):
            T._complete(db, task, group)
        by_title[task.title] = task
        created += 1
    db.commit()
    return {"tasks": created}


def export_markdown(db: Session, project_id: int | None = None) -> str:
    """Lista zadań jako Markdown (checkboxy), np. do notatek albo wiadomości."""
    names = _project_names(db)
    rows = [t for t in T.all_tasks(db, include_closed=True) if project_id is None or t.project_id in T.descendants(db, project_id)]
    children: dict[int | None, list[Task]] = {}
    for t in rows:
        children.setdefault(t.parent_id if t.parent_id in {r.id for r in rows} else None, []).append(t)
    lines = [f"# {names.get(project_id, 'Zadania')}", ""]

    def walk(parent: int | None, depth: int) -> None:
        for t in children.get(parent, []):
            mark = "x" if t.completed_at else " "
            extra = []
            if t.due:
                extra.append(f"📅 {t.due.replace('T', ' ')[:16]}")
            if t.priority < 4:
                extra.append(f"P{t.priority}")
            extra.extend(f"#{label}" for label in t.labels)
            lines.append(f"{'  ' * depth}- [{mark}] {t.title}" + (f" ({', '.join(extra)})" if extra else ""))
            for item in t.checklist:
                lines.append(f"{'  ' * (depth + 1)}- [{'x' if item['done'] else ' '}] {item['text']}")
            walk(t.id, depth + 1)

    walk(None, 0)
    return "\n".join(lines) + "\n"


# --- iCalendar (VTODO) ----------------------------------------------------------------------------------


def export_ics(db: Session, project_id: int | None = None) -> bytes:
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    rows = [t for t in T.all_tasks(db, include_closed=True) if project_id is None or t.project_id == project_id]
    return vtodo.tasks_ics(db, rows, zone)


def import_ics(db: Session, data: bytes | str, project_id: int | None = None, source: str = "import") -> dict:
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    try:
        items = vtodo.parse(data, zone)
    except vtodo.VtodoError as error:
        raise ImportError_(str(error)) from error
    created = skipped = 0
    for item in sorted(items, key=lambda i: i.get("parent_uid") is not None):
        if not item["uid"] or db.scalar(select(Task.id).where(Task.uid == item["uid"])) is not None:
            skipped += 1
            continue
        vtodo.save_from_phone(db, item, project_id, None, f"{item['uid']}.ics".replace("/", "_"), source)
        created += 1
    return {"tasks": created, "skipped": skipped}


# --- Todoist ------------------------------------------------------------------------------------------


def _todoist_get(client: httpx.Client, path: str) -> list[dict]:
    out, cursor = [], None
    for _ in range(200):
        params = {"limit": 200, **({"cursor": cursor} if cursor else {})}
        response = client.get(f"{TODOIST}/{path}", params=params)
        if response.status_code == 401:
            raise ImportError_("Todoist odrzucił token API")
        response.raise_for_status()
        body = response.json()
        if isinstance(body, list):
            return body
        out.extend(body.get("results", []))
        cursor = body.get("next_cursor")
        if not cursor:
            break
    return out


def _todoist_due(due: dict | None, now: datetime) -> tuple[str | None, str | None]:
    if not due:
        return None, None
    value = due.get("datetime") or due.get("date")
    rrule = None
    if due.get("is_recurring") and due.get("string"):
        rrule = quickadd.parse(due["string"], now).rrule
    if value and len(value) > 10:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is not None:
            moment = moment.astimezone(ZoneInfo(due.get("timezone") or "UTC")).replace(tzinfo=None)
        return moment.isoformat(timespec="seconds"), rrule
    return value, rrule


def import_todoist(db: Session, token: str, transport: httpx.BaseTransport | None = None, source: str = "todoist") -> dict:
    """Jednorazowa migracja z Todoist przez API v1: projekty, sekcje, zadania, podzadania, etykiety, terminy."""
    token = token.strip()
    if not token:
        raise ImportError_("podaj token API z Todoist (Ustawienia → Integracje → Dla programistów)")
    with httpx.Client(timeout=30, transport=transport, headers={"Authorization": f"Bearer {token}"}) as client:
        try:
            projects = _todoist_get(client, "projects")
            sections = _todoist_get(client, "sections")
            items = _todoist_get(client, "tasks")
        except httpx.HTTPError as error:
            raise ImportError_(f"nie udało się połączyć z Todoist: {error}") from error
    return _store_todoist(db, projects, sections, items, source)


def _store_todoist(db: Session, projects: list[dict], sections: list[dict], items: list[dict], source: str) -> dict:
    now = T.local_now(db)
    group = Changes(db, "Import z Todoist", source)
    existing = {p.name.casefold(): p for p in T.projects(db)}
    project_ids: dict[str, int | None] = {}
    for p in sorted(projects, key=lambda p: (p.get("parent_id") is not None, p.get("child_order", 0))):
        if p.get("inbox_project") or p.get("is_inbox_project"):
            project_ids[str(p["id"])] = None
            continue
        match = existing.get(p["name"].casefold())
        if match is None:
            values = T._check_project(db, {"name": p["name"][:120], "kind": "project"})
            values["parent_id"] = project_ids.get(str(p.get("parent_id"))) if p.get("parent_id") else None
            match = group.create("task.project", TaskProject(**values))
            existing[match.name.casefold()] = match
        project_ids[str(p["id"])] = match.id
    section_ids: dict[str, int] = {}
    for s in sections:
        project_id = project_ids.get(str(s.get("project_id")))
        if project_id:
            section_ids[str(s["id"])] = group.create("task.section", TaskSection(project_id=project_id, name=s["name"][:120], sort_order=s.get("section_order", 0))).id
    task_ids: dict[str, int] = {}
    created = skipped = 0
    pending = list(items)
    for _ in range(20):  # podzadania po rodzicach
        rest = []
        for item in pending:
            parent = str(item.get("parent_id")) if item.get("parent_id") else None
            if parent and parent not in task_ids and any(str(i["id"]) == parent for i in items):
                rest.append(item)
                continue
            uid = f"todoist-{item['id']}"
            known = db.scalar(select(Task.id).where(Task.uid == uid))
            if known is not None:
                task_ids[str(item["id"])] = known  # podzadania już zaimportowanego rodzica też są pomijane
                skipped += 1
                continue
            due, rrule = _todoist_due(item.get("due"), now)
            duration = item.get("duration") or {}
            data = {
                "uid": uid,
                "title": (item.get("content") or "(bez tytułu)")[:500],
                "notes": item.get("description") or "",
                "project_id": project_ids.get(str(item.get("project_id"))),
                "section_id": section_ids.get(str(item.get("section_id"))) if item.get("section_id") else None,
                "parent_id": task_ids.get(parent) if parent else None,
                "labels": item.get("labels") or [],
                "priority": 5 - int(item.get("priority") or 1),  # Todoist: 4 = najwyższy
                "due": due,
                "rrule": rrule,
                "deadline": (item.get("deadline") or {}).get("date"),
                "estimate_minutes": duration.get("amount") * (1440 if duration.get("unit") == "day" else 1) if duration.get("amount") else None,
            }
            task_ids[str(item["id"])] = T.create_task(db, data, source, group=group).id
            created += 1
        if not rest:
            break
        pending = rest
    db.commit()
    return {"projects": sum(1 for v in project_ids.values() if v), "sections": len(section_ids), "tasks": created, "skipped": skipped}


def import_todoist_csv(db: Session, text: str, project_name: str | None = None, source: str = "todoist") -> dict:
    """Plik CSV z Todoist (Szablon → Eksportuj jako plik CSV): TYPE, CONTENT, DESCRIPTION, PRIORITY, INDENT, DATE."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    rows = [{(k or "").strip().upper(): (v or "").strip() for k, v in row.items()} for row in reader]
    name = project_name or "Z Todoist"
    projects = [{"id": "csv", "name": name}]
    sections: list[dict] = []
    items: list[dict] = []
    current_section = None
    parents: dict[int, str] = {}
    now = T.local_now(db)
    for index, row in enumerate(rows):
        kind = row.get("TYPE", "task").lower()
        if kind == "section":
            current_section = f"s{index}"
            sections.append({"id": current_section, "project_id": "csv", "name": row.get("CONTENT") or "Sekcja"})
            continue
        if kind != "task" or not row.get("CONTENT"):
            continue
        content = row["CONTENT"]
        labels = [w[1:] for w in content.split() if w.startswith("@") and len(w) > 1]
        title = " ".join(w for w in content.split() if not (w.startswith("@") and len(w) > 1))
        indent = int(row.get("INDENT") or 1)
        item_id = "csv-" + hashlib.sha1(f"{name}|{index}|{content}".encode()).hexdigest()[:12]  # CSV nie ma numerów zadań
        parents[indent] = item_id
        parsed = quickadd.parse(row["DATE"], now) if row.get("DATE") else None
        due = None
        if parsed and parsed.day:
            due = parsed.day.isoformat() + (f"T{parsed.start.strftime('%H:%M')}:00" if parsed.start else "")
        items.append(
            {
                "id": item_id,
                "content": title,
                "description": row.get("DESCRIPTION", ""),
                "project_id": "csv",
                "section_id": current_section,
                "parent_id": parents.get(indent - 1) if indent > 1 else None,
                "labels": labels,
                "priority": int(row.get("PRIORITY") or 1),
                "due": {"date": due, "is_recurring": bool(parsed and parsed.rrule), "string": row.get("DATE")} if due else None,
            }
        )
    result = _store_todoist(db, projects, sections, items, source)
    return result
