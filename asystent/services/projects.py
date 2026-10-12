"""Projekty na poziomie enterprise (ZAD-40…47), szablony, cele, nawyki, przegląd tygodnia i statystyki.

Oś czasu (Gantt) liczy prognozę metodą ścieżki krytycznej: przejście w przód po zależnościach
(FS, SS, FF z opóźnieniem w dniach) daje najwcześniejsze terminy, przejście wstecz – zapas.
Zadania z zerowym zapasem przesuwają koniec projektu (ścieżka krytyczna).
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Goal, Habit, HabitLog, ProjectNote, Task, TaskCompletion, TaskDependency, TaskProject, TaskSection, TaskTemplate, TimeEntry, utcnow
from . import tasks as T
from .changes import Changes, to_dict

DAY_MINUTES = 6 * 60  # przy szacowaniu długości zadania bez dat: 6 h pracy na dzień


# --- oś czasu i ścieżka krytyczna ---------------------------------------------------------------------


def _duration(task: Task) -> int:
    if task.milestone:
        return 0
    if task.start_date and task.due:
        return max(1, (T.due_day(task) - date.fromisoformat(task.start_date)).days + 1)
    if task.estimate_minutes:
        return max(1, math.ceil(task.estimate_minutes / DAY_MINUTES))
    return 1


def schedule(db: Session, project_id: int) -> dict:
    """Prognoza projektu: daty zadań, zapas, ścieżka krytyczna, odchylenie od planu bazowego."""
    project = T.get_project(db, project_id)
    ids = T.descendants(db, project_id)
    rows = [t for t in db.scalars(select(Task).where(Task.project_id.in_(ids), Task.deleted_at.is_(None), Task.status != "cancelled"))]
    today = T.local_now(db).date()
    by_id = {t.id: t for t in rows}
    deps = [d for d in db.scalars(select(TaskDependency).where(TaskDependency.task_id.in_(by_id))) if d.depends_on_id in by_id]
    preds: dict[int, list[TaskDependency]] = defaultdict(list)
    succs: dict[int, list[TaskDependency]] = defaultdict(list)
    for d in deps:
        preds[d.task_id].append(d)
        succs[d.depends_on_id].append(d)
    project_start = date.fromisoformat(project.start_date) if project.start_date else today

    # kolejność topologiczna (Kahn); zależności są bez pętli (pilnuje tego zapis)
    indegree = {t: len(preds[t]) for t in by_id}
    order = [t for t, n in indegree.items() if n == 0]
    i = 0
    while i < len(order):
        for d in succs[order[i]]:
            indegree[d.task_id] -= 1
            if indegree[d.task_id] == 0:
                order.append(d.task_id)
        i += 1

    es: dict[int, date] = {}
    ef: dict[int, date] = {}
    for tid in order:
        task = by_id[tid]
        length = _duration(task)
        span = max(length, 1)
        if task.start_date:
            planned = date.fromisoformat(task.start_date)
        elif task.due:
            planned = T.due_day(task) - timedelta(days=span - 1)
        else:
            planned = max(project_start, today)
        if not T.is_open(task) and task.completed_at is not None:
            done_day = task.completed_at.date()
            es[tid], ef[tid] = min(planned, done_day), done_day
            continue
        start = planned
        for d in preds[tid]:
            p = d.depends_on_id
            if d.kind == "FS":
                start = max(start, ef[p] + timedelta(days=1 + d.lag_days))
            elif d.kind == "SS":
                start = max(start, es[p] + timedelta(days=d.lag_days))
            else:  # FF
                start = max(start, ef[p] + timedelta(days=d.lag_days) - timedelta(days=span - 1))
        if T.is_open(task) and start < today and not task.start_date:
            start = today  # niezaczęte zadanie nie zacznie się wczoraj
        es[tid] = start
        ef[tid] = start + timedelta(days=span - 1) if length else start

    finish = max(ef.values(), default=project_start)
    target = date.fromisoformat(project.due_date) if project.due_date else finish
    end = finish  # ścieżka krytyczna: najdłuższy łańcuch do prognozowanego końca
    ls: dict[int, date] = {}
    lf: dict[int, date] = {}
    for tid in reversed(order):
        task = by_id[tid]
        span = max(_duration(task), 1)
        late_finish = end
        for d in succs[tid]:
            s = d.task_id
            if d.kind == "FS":
                late_finish = min(late_finish, ls[s] - timedelta(days=1 + d.lag_days))
            elif d.kind == "SS":
                late_finish = min(late_finish, ls[s] - timedelta(days=d.lag_days) + timedelta(days=span - 1))
            else:
                late_finish = min(late_finish, lf[s] - timedelta(days=d.lag_days))
        lf[tid] = late_finish
        ls[tid] = late_finish - timedelta(days=span - 1) if _duration(task) else late_finish

    items = []
    for tid in order:
        task = by_id[tid]
        slack = (ls[tid] - es[tid]).days
        baseline_delay = (ef[tid] - date.fromisoformat(task.baseline_due)).days if task.baseline_due else None
        items.append(
            {
                "id": tid,
                "title": task.title,
                "parent_id": task.parent_id,
                "section_id": task.section_id,
                "milestone": task.milestone,
                "completed": not T.is_open(task),
                "start": es[tid].isoformat(),
                "end": ef[tid].isoformat(),
                "planned_start": task.start_date,
                "planned_due": task.due[:10] if task.due else None,
                "baseline_start": task.baseline_start,
                "baseline_due": task.baseline_due,
                "baseline_delay_days": baseline_delay,
                "slack_days": slack,
                "critical": T.is_open(task) and slack <= 0,
                "late": task.due is not None and T.is_open(task) and ef[tid] > T.due_day(task),
                "priority": task.priority,
                "estimate_minutes": task.estimate_minutes,
            }
        )
    items.sort(key=lambda x: (x["start"], x["end"], x["id"]))
    delay = (finish - target).days if project.due_date else 0
    return {
        "project_id": project_id,
        "start": min(es.values(), default=project_start).isoformat(),
        "forecast_end": finish.isoformat(),
        "due_date": project.due_date,
        "delay_days": max(0, delay),
        "items": items,
        "dependencies": [to_dict(d) for d in deps],
        "critical_path": [x["id"] for x in items if x["critical"]],
    }


def set_baseline(db: Session, project_id: int, source: str = "user") -> int:
    """Zapisuje obecną prognozę jako plan bazowy (pierwotne terminy zostają w historii)."""
    plan = schedule(db, project_id)
    group = Changes(db, f"Plan bazowy: {T.get_project(db, project_id).name}", source)
    for item in plan["items"]:
        task = db.get(Task, item["id"])
        group.update("task.task", task, {"baseline_start": item["start"], "baseline_due": item["end"]})
    db.commit()
    return len(plan["items"])


def report(db: Session, project_id: int) -> dict:
    """Raport projektu: postęp, opóźnienia, kamienie milowe, burndown z 8 tygodni, ryzyka i decyzje."""
    project = T.get_project(db, project_id)
    ids = T.descendants(db, project_id)
    rows = list(db.scalars(select(Task).where(Task.project_id.in_(ids), Task.deleted_at.is_(None), Task.status != "cancelled")))
    today = T.local_now(db).date()
    done = [t for t in rows if not T.is_open(t)]
    overdue = [t for t in rows if T.is_open(t) and t.due and T.due_day(t) < today]
    plan = schedule(db, project_id)
    weeks = []
    for back in range(7, -1, -1):
        end = datetime.combine(today - timedelta(days=7 * back), datetime.max.time()).replace(tzinfo=utcnow().tzinfo)
        created = sum(1 for t in rows if t.created_at <= end)
        closed = sum(1 for t in rows if t.completed_at is not None and t.completed_at <= end)
        weeks.append({"week_end": (today - timedelta(days=7 * back)).isoformat(), "remaining": created - closed, "done": closed})
    spent = db.scalar(select(func.coalesce(func.sum(Task.spent_minutes), 0)).where(Task.project_id.in_(ids), Task.deleted_at.is_(None))) or 0
    notes = list(db.scalars(select(ProjectNote).where(ProjectNote.project_id == project_id).order_by(ProjectNote.id)))
    by_status: dict[str, int] = defaultdict(int)
    for t in rows:
        by_status[t.status] += 1
    return {
        "project": T.project_dict(project, T.project_counts(db)),
        "total": len(rows),
        "done": len(done),
        "progress": round(len(done) / len(rows), 3) if rows else 0.0,
        "by_status": dict(by_status),
        "overdue": [{"id": t.id, "title": t.title, "due": t.due} for t in overdue],
        "milestones": [{"id": t.id, "title": t.title, "due": t.due, "done": not T.is_open(t)} for t in rows if t.milestone],
        "forecast_end": plan["forecast_end"],
        "delay_days": plan["delay_days"],
        "critical_path": [x["title"] for x in plan["items"] if x["critical"]],
        "estimate_minutes": sum(t.estimate_minutes or 0 for t in rows),
        "spent_minutes": int(spent),
        "burndown": weeks,
        "risks": [to_dict(n) for n in notes if n.kind == "risk"],
        "decisions": [to_dict(n) for n in notes if n.kind == "decision"],
    }


def save_note(db: Session, project_id: int, values: dict, note_id: int | None = None) -> ProjectNote:
    T.get_project(db, project_id)
    kind = values.get("kind", "risk")
    if kind not in ("risk", "decision"):
        raise T.TaskError("rodzaj: risk albo decision")
    data = {
        "project_id": project_id,
        "kind": kind,
        "title": T._text(values.get("title"), "tytuł", 300, required=True),
        "detail": T._text(values.get("detail"), "opis", 20_000),
        "status": values.get("status") if values.get("status") in ("open", "closed") else "open",
        "level": values.get("level") if values.get("level") in ("low", "medium", "high") else "",
        "day": T._day(values.get("day"), "data") or T.local_now(db).date().isoformat(),
    }
    group = Changes(db, f"{'Ryzyko' if kind == 'risk' else 'Decyzja'}: {data['title']}")
    if note_id:
        note = db.get(ProjectNote, note_id)
        if note is None or note.project_id != project_id:
            raise LookupError("nie ma takiej notatki projektu")
        group.update("task.note", note, data)
    else:
        note = group.create("task.note", ProjectNote(**data, created_at=utcnow()))
    db.commit()
    return note


# --- szablony -----------------------------------------------------------------------------------------


TEMPLATE_TASK_FIELDS = ("title", "notes", "checklist", "labels", "priority", "estimate_minutes", "energy", "reminders", "milestone", "rrule", "repeat_from", "location", "links")


def _offset(value: str | None, base: date) -> int | None:
    return (date.fromisoformat(value[:10]) - base).days if value else None


def template_from_project(db: Session, project_id: int, name: str | None = None) -> TaskTemplate:
    """Projekt → szablon: struktura, sekcje i zadania z terminami jako przesunięciami od startu projektu."""
    project = T.get_project(db, project_id)
    rows = [t for t in db.scalars(select(Task).where(Task.project_id == project_id, Task.deleted_at.is_(None)).order_by(Task.sort_order, Task.id))]
    base = date.fromisoformat(project.start_date) if project.start_date else min((T.due_day(t) for t in rows if t.due), default=T.local_now(db).date())
    sections = T.sections(db, project_id)
    section_index = {s.id: i for i, s in enumerate(sections)}
    index = {t.id: i for i, t in enumerate(rows)}
    items = []
    for task in rows:
        item = {k: getattr(task, k) for k in TEMPLATE_TASK_FIELDS}
        item["due_offset"] = _offset(task.due, base)
        item["due_time"] = task.due[11:16] if task.due and len(task.due) > 10 else None
        item["start_offset"] = _offset(task.start_date, base)
        item["deadline_offset"] = _offset(task.deadline, base)
        item["section"] = section_index.get(task.section_id)
        item["parent"] = index.get(task.parent_id)
        items.append(item)
    deps = [
        {"task": index[d.task_id], "depends_on": index[d.depends_on_id], "kind": d.kind, "lag_days": d.lag_days}
        for d in db.scalars(select(TaskDependency).where(TaskDependency.task_id.in_(index)))
        if d.depends_on_id in index
    ]
    data = {
        "project": {"name": project.name, "color": project.color, "icon": project.icon, "description": project.description, "kind": project.kind, "statuses": project.statuses, "fields": project.fields, "view": project.view},
        "duration_days": (project.due_date and (date.fromisoformat(project.due_date) - base).days) or None,
        "sections": [s.name for s in sections],
        "tasks": items,
        "dependencies": deps,
    }
    group = Changes(db, f"Szablon projektu: {name or project.name}")
    template = group.create("task.template", TaskTemplate(name=(name or project.name)[:80], kind="project", data=data))
    db.commit()
    return template


def save_template(db: Session, values: dict, template_id: int | None = None) -> TaskTemplate:
    name = T._text(values.get("name"), "nazwa", 80, required=True)
    kind = values.get("kind", "task")
    if kind not in ("task", "project"):
        raise T.TaskError("szablon: task albo project")
    data = values.get("data") or {}
    if not isinstance(data, dict):
        raise T.TaskError("szablon: dane jako słownik")
    if kind == "task" and not data.get("title"):
        data["title"] = name
    group = Changes(db, f"Szablon: {name}")
    if template_id:
        row = db.get(TaskTemplate, template_id)
        if row is None:
            raise LookupError("nie ma takiego szablonu")
        group.update("task.template", row, {"name": name, "kind": kind, "data": data})
    else:
        row = group.create("task.template", TaskTemplate(name=name, kind=kind, data=data))
    db.commit()
    return row


def _dated(item: dict, start: date) -> dict:
    out = {k: v for k, v in item.items() if k in TEMPLATE_TASK_FIELDS and v not in (None, "", [])}
    if item.get("due_offset") is not None:
        day = start + timedelta(days=int(item["due_offset"]))
        out["due"] = day.isoformat() + (f"T{item['due_time']}:00" if item.get("due_time") else "")
    if item.get("start_offset") is not None:
        out["start_date"] = (start + timedelta(days=int(item["start_offset"]))).isoformat()
    if item.get("deadline_offset") is not None:
        out["deadline"] = (start + timedelta(days=int(item["deadline_offset"]))).isoformat()
    return out


def use_template(db: Session, template_id: int, start: str | None = None, name: str | None = None, project_id: int | None = None, source: str = "user") -> dict:
    """Szablon → nowe zadanie albo cały projekt z terminami liczonymi od dnia startu."""
    template = db.get(TaskTemplate, template_id)
    if template is None:
        raise LookupError("nie ma takiego szablonu")
    day = date.fromisoformat(start) if start else T.local_now(db).date()
    group = Changes(db, f"Z szablonu: {template.name}", source)
    data = template.data or {}
    if template.kind == "task":
        task = T.create_task(db, {**_dated(data, day), "project_id": project_id}, source, group=group)
        db.commit()
        return {"task_id": task.id}
    spec = data.get("project", {})
    values = T._check_project(db, {**{k: v for k, v in spec.items() if v is not None}, "name": name or spec.get("name") or template.name, "start_date": day.isoformat()})
    if data.get("duration_days"):
        values["due_date"] = (day + timedelta(days=int(data["duration_days"]))).isoformat()
    project = group.create("task.project", TaskProject(**values, created_at=utcnow()))
    sections = [group.create("task.section", TaskSection(project_id=project.id, name=n, sort_order=i)) for i, n in enumerate(data.get("sections", []))]
    created: list[Task] = []
    for item in data.get("tasks", []):
        values = {**_dated(item, day), "project_id": project.id}
        if item.get("section") is not None and item["section"] < len(sections):
            values["section_id"] = sections[item["section"]].id
        if item.get("parent") is not None and item["parent"] < len(created):
            values["parent_id"] = created[item["parent"]].id
        created.append(T.create_task(db, values, source, group=group))
    for dep in data.get("dependencies", []):
        if dep["task"] < len(created) and dep["depends_on"] < len(created):
            T._add_dependency(db, group, created[dep["task"]].id, created[dep["depends_on"]].id, dep.get("kind", "FS"), dep.get("lag_days", 0))
    db.commit()
    return {"project_id": project.id, "tasks": len(created)}


# --- cele ---------------------------------------------------------------------------------------------


def _key_results(value) -> list[dict]:
    if not value:
        return []
    if not isinstance(value, list) or len(value) > 20:
        raise T.TaskError("kluczowe rezultaty: do 20")
    out = []
    for kr in value:
        name = T._text(kr.get("name"), "rezultat", 200, required=True)
        try:
            target = float(kr.get("target") or 0)
            current = float(kr.get("current") or 0)
        except (TypeError, ValueError) as error:
            raise T.TaskError("rezultat: wartości liczbowe") from error
        out.append({"name": name, "target": target, "current": current, "unit": str(kr.get("unit") or "")[:20]})
    return out


def save_goal(db: Session, values: dict, goal_id: int | None = None) -> Goal:
    data = {
        "name": T._text(values.get("name"), "cel", 200, required=True),
        "period": T._text(values.get("period"), "okres", 20),
        "description": T._text(values.get("description"), "opis", 20_000),
        "key_results": _key_results(values.get("key_results")),
        "color": str(values.get("color") or "#f59e0b")[:20],
        "status": values.get("status") if values.get("status") in ("active", "done", "dropped") else "active",
    }
    group = Changes(db, f"Cel: {data['name']}")
    if goal_id:
        goal = db.get(Goal, goal_id)
        if goal is None:
            raise LookupError("nie ma takiego celu")
        group.update("task.goal", goal, data)
    else:
        goal = group.create("task.goal", Goal(**data, created_at=utcnow()))
    db.commit()
    return goal


def goals(db: Session) -> list[dict]:
    counts = T.project_counts(db)
    projects = T.projects(db)
    out = []
    for goal in db.scalars(select(Goal).order_by(Goal.id)):
        linked = [p for p in projects if p.goal_id == goal.id]
        parts = [min(1.0, kr["current"] / kr["target"]) for kr in goal.key_results if kr["target"]]
        for p in linked:
            done, total = counts.get(p.id, (0, 0))
            parts.append(done / total if total else 0.0)
        out.append({**to_dict(goal), "projects": [{"id": p.id, "name": p.name} for p in linked], "progress": round(sum(parts) / len(parts), 3) if parts else 0.0})
    return out


# --- nawyki -------------------------------------------------------------------------------------------


def save_habit(db: Session, values: dict, habit_id: int | None = None) -> Habit:
    period = values.get("period", "week")
    if period not in ("day", "week", "month"):
        raise T.TaskError("okres: day | week | month")
    when = values.get("when", "any")
    if when not in ("any", "off_days", "before_day_shift", "work_days"):
        raise T.TaskError("kiedy: any | off_days | before_day_shift | work_days")
    try:
        target = int(values["target"]) if values.get("target") is not None else 1
        minutes = int(values.get("minutes") or 0)
    except (TypeError, ValueError) as error:
        raise T.TaskError("nawyk: liczby") from error
    if not 1 <= target <= 31 or not 0 <= minutes <= 600:
        raise T.TaskError("nawyk: 1–31 razy, do 600 minut")
    preferred = str(values.get("preferred_time") or "")
    if preferred and (len(preferred) != 5 or preferred[2] != ":"):
        raise T.TaskError("pora: GG:MM")
    data = {
        "name": T._text(values.get("name"), "nawyk", 120, required=True),
        "icon": str(values.get("icon") or "")[:30],
        "color": str(values.get("color") or "#22c55e")[:20],
        "period": period,
        "target": target,
        "minutes": minutes,
        "when": when,
        "preferred_time": preferred,
        "archived": bool(values.get("archived")),
    }
    group = Changes(db, f"Nawyk: {data['name']}")
    if habit_id:
        habit = db.get(Habit, habit_id)
        if habit is None:
            raise LookupError("nie ma takiego nawyku")
        group.update("task.habit", habit, data)
    else:
        habit = group.create("task.habit", Habit(**data, created_at=utcnow()))
    db.commit()
    return habit


def log_habit(db: Session, habit_id: int, day: str | None, count: int = 1) -> dict:
    habit = db.get(Habit, habit_id)
    if habit is None:
        raise LookupError("nie ma takiego nawyku")
    day = T._day(day, "dzień") or T.local_now(db).date().isoformat()
    row = db.scalar(select(HabitLog).where(HabitLog.habit_id == habit_id, HabitLog.day == day))
    group = Changes(db, f"{habit.name}: {day}")
    if count <= 0:
        if row is not None:
            group.delete("task.habitlog", row)
    elif row is None:
        group.create("task.habitlog", HabitLog(habit_id=habit_id, day=day, count=min(count, 20)))
    else:
        group.update("task.habitlog", row, {"count": min(count, 20)})
    db.commit()
    return habit_stats(db, habit)


def _period_start(day: date, period: str) -> date:
    if period == "day":
        return day
    if period == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def _next_period(start: date, period: str) -> date:
    if period == "day":
        return start + timedelta(days=1)
    if period == "week":
        return start + timedelta(days=7)
    return (start.replace(day=28) + timedelta(days=4)).replace(day=1)


def habit_stats(db: Session, habit: Habit) -> dict:
    today = T.local_now(db).date()
    logs = {row.day: row.count for row in db.scalars(select(HabitLog).where(HabitLog.habit_id == habit.id))}
    current_start = _period_start(today, habit.period)

    def done_in(start: date) -> int:
        end = _next_period(start, habit.period)
        return sum(c for d, c in logs.items() if start.isoformat() <= d < end.isoformat())

    streak = 0
    start = current_start
    if done_in(start) >= habit.target:
        streak = 1
    start = _period_start(start - timedelta(days=1), habit.period)
    while done_in(start) >= habit.target and streak < 1000:
        streak += 1
        start = _period_start(start - timedelta(days=1), habit.period)
    last_days = [{"day": (today - timedelta(days=i)).isoformat(), "count": logs.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(83, -1, -1)]
    return {**to_dict(habit), "done": done_in(current_start), "streak": streak, "days": last_days, "total": sum(logs.values())}


def habits(db: Session, include_archived: bool = False) -> list[dict]:
    query = select(Habit).order_by(Habit.id)
    if not include_archived:
        query = query.where(Habit.archived.is_(False))
    return [habit_stats(db, h) for h in db.scalars(query)]


# --- przegląd tygodnia i statystyki -------------------------------------------------------------------


def weekly_review(db: Session) -> dict:
    """Przegląd tygodniowy (GTD) krok po kroku."""
    from . import taskquery  # noqa: PLC0415

    rows = T.all_tasks(db)
    today = T.local_now(db).date()
    ctx = taskquery.context(db, rows)
    projects = [p for p in T.projects(db) if p.status == "active" and p.kind == "project"]
    actionable = {t.project_id for t in rows if t.status in ("todo", "doing") and t.id not in ctx.blocked}
    week_ago = utcnow() - timedelta(days=7)
    completed = db.scalar(select(func.count()).select_from(TaskCompletion).where(TaskCompletion.completed_at >= week_ago)) or 0
    brief = lambda t: {"id": t.id, "title": t.title, "due": t.due, "project_id": t.project_id, "waiting_for": t.waiting_for}  # noqa: E731
    return {
        "completed_last_week": completed,
        "steps": [
            {"id": "inbox", "items": [brief(t) for t in rows if t.project_id is None and t.parent_id is None]},
            {"id": "overdue", "items": [brief(t) for t in rows if t.due and T.due_day(t) < today]},
            {"id": "waiting", "items": [brief(t) for t in rows if t.status == "waiting"]},
            {"id": "stalled_projects", "items": [{"id": p.id, "title": p.name} for p in projects if p.id not in actionable]},
            {"id": "next_week", "items": [brief(t) for t in rows if t.due and today <= T.due_day(t) < today + timedelta(days=7)]},
            {"id": "someday", "items": [brief(t) for t in rows if t.status == "someday"]},
            {"id": "goals", "items": [{"id": g["id"], "title": g["name"], "progress": g["progress"]} for g in goals(db) if g["status"] == "active"]},
        ],
    }


def stats(db: Session, days: int = 30) -> dict:
    today = T.local_now(db).date()
    since = utcnow() - timedelta(days=days)
    completions = list(db.scalars(select(TaskCompletion).where(TaskCompletion.completed_at >= since)))
    zone = T._zone(db)
    per_day: dict[str, int] = defaultdict(int)
    for c in completions:
        per_day[c.completed_at.astimezone(zone).date().isoformat()] += 1
    series = [{"day": (today - timedelta(days=i)).isoformat(), "count": per_day.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(days - 1, -1, -1)]
    streak = 0
    day = today if per_day.get(today.isoformat()) else today - timedelta(days=1)
    all_days = {c.completed_at.astimezone(zone).date() for c in db.scalars(select(TaskCompletion))}
    while day in all_days:
        streak += 1
        day -= timedelta(days=1)
    estimated = [c for c in completions if c.estimate_minutes and c.spent_minutes]
    accuracy = round(sum(c.spent_minutes for c in estimated) / sum(c.estimate_minutes for c in estimated), 2) if estimated else None
    time_rows = db.execute(
        select(Task.project_id, func.sum(TimeEntry.minutes)).join(Task, Task.id == TimeEntry.task_id).where(TimeEntry.started_at >= since).group_by(Task.project_id)
    )
    names = {p.id: p.name for p in T.projects(db)}
    rows = T.all_tasks(db)
    return {
        "days": days,
        "completed": len(completions),
        "per_day": series,
        "streak_days": streak,
        "estimate_ratio": accuracy,  # 1.2 = zadania trwają średnio o 20% dłużej, niż szacujesz
        "time_by_project": [{"project_id": pid, "name": names.get(pid, "Skrzynka" if pid is None else "?"), "minutes": int(m or 0)} for pid, m in time_rows],
        "open": len(rows),
        "overdue": sum(1 for t in rows if t.due and T.due_day(t) < today),
    }
