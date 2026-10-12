"""API zadań i projektów (etap 4)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Task, TaskFilter, TaskRule, TaskSection
from ..services import taskquery, taskquick, taskrules
from ..services import tasks as T
from ..services.changes import ChangeError, to_dict
from .deps import get_db, require_session

router = APIRouter(prefix="/api/tasks", tags=["zadania"], dependencies=[Depends(require_session)])

View = Literal["today", "upcoming", "overdue", "inbox", "nodate", "waiting", "someday", "my_day", "next", "done", "all"]


def errors(fn):
    try:
        return fn()
    except (T.TaskError, taskquery.QueryError, ChangeError) as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def _out(db: Session, rows: list[Task], ctx: taskquery.Ctx | None = None) -> list[dict]:
    ctx = ctx or taskquery.context(db, rows)
    counts = T.subtask_counts(T.all_tasks(db, include_closed=True))
    return [T.task_dict(t, ctx.today, ctx.blocked, counts) for t in rows]


class ProjectIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    kind: Literal["area", "project", "list"] | None = None
    parent_id: int | None = None
    color: str | None = None
    icon: str | None = None
    description: str | None = None
    status: Literal["active", "done", "archived"] | None = None
    start_date: str | None = None
    due_date: str | None = None
    goal_id: int | None = None
    statuses: list[dict] | None = None
    fields: list[dict] | None = None
    wip: dict | None = None
    view: str | None = None
    private: bool | None = None
    caldav: bool | None = None
    sort_order: int | None = None


class SectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sort_order: int | None = None


class BulkIn(BaseModel):
    ids: list[int] = Field(max_length=1000)
    data: dict


class QuickIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    create: bool = False
    defaults: dict = {}


class DependencyIn(BaseModel):
    depends_on_id: int
    kind: Literal["FS", "SS", "FF"] = "FS"
    lag_days: int = Field(default=0, ge=-365, le=365)


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class FlagIn(BaseModel):
    on: bool = True
    day: str | None = None


class TimeIn(BaseModel):
    minutes: int = Field(gt=0, le=24 * 60)
    day: str | None = None


class TimerIn(BaseModel):
    kind: Literal["timer", "pomodoro"] = "timer"


class FilterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    query: str = Field(min_length=1, max_length=2000)
    view: str | None = None
    group_by: str | None = None
    sort_by: str | None = None
    color: str | None = None
    sort_order: int | None = None


class RuleIn(BaseModel):
    name: str
    trigger: Literal["created", "completed", "daily"]
    query: str = ""
    actions: list[dict]
    enabled: bool = True


class PostponeIn(BaseModel):
    day: str | None = None


# --- przegląd, projekty, sekcje -----------------------------------------------------------------------


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    counts = T.project_counts(db)
    rows = T.all_tasks(db)
    labels: dict[str, int] = {}
    for task in rows:
        for label in task.labels:
            labels[label] = labels.get(label, 0) + 1
    return {
        "today": T.local_now(db).date().isoformat(),
        "projects": [T.project_dict(p, counts) for p in T.projects(db)],
        "sections": [to_dict(s) for s in db.scalars(select(TaskSection).order_by(TaskSection.sort_order, TaskSection.id))],
        "filters": [to_dict(f) for f in db.scalars(select(TaskFilter).order_by(TaskFilter.sort_order, TaskFilter.id))],
        "counts": taskquery.counts(db),
        "labels": [{"name": k, "count": v} for k, v in sorted(labels.items(), key=lambda x: (-x[1], x[0].casefold()))],
        "timer": T.running_timer(db),
        "statuses": T.DEFAULT_STATUSES,
    }


@router.post("/projects")
def create_project(body: ProjectIn, db: Session = Depends(get_db)) -> dict:
    project = errors(lambda: T.create_project(db, body.model_dump(exclude_none=True)))
    return T.project_dict(project, T.project_counts(db))


@router.patch("/projects/{project_id}")
def patch_project(project_id: int, body: ProjectIn, db: Session = Depends(get_db)) -> dict:
    values = body.model_dump(exclude_unset=True)
    project = errors(lambda: T.update_project(db, project_id, values))
    return T.project_dict(project, T.project_counts(db))


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_project(db, project_id))
    return {"deleted": project_id}


@router.post("/projects/{project_id}/restore")
def restore_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return T.project_dict(errors(lambda: T.restore_project(db, project_id)), T.project_counts(db))


@router.post("/projects/{project_id}/sections")
def add_section(project_id: int, body: SectionIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.save_section(db, project_id, body.name, sort_order=body.sort_order)))


@router.patch("/sections/{section_id}")
def patch_section(section_id: int, body: SectionIn, db: Session = Depends(get_db)) -> dict:
    section = db.get(TaskSection, section_id)
    if section is None:
        raise HTTPException(404, "nie ma takiej sekcji")
    return to_dict(errors(lambda: T.save_section(db, section.project_id, body.name, section_id, body.sort_order)))


@router.delete("/sections/{section_id}")
def delete_section(section_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_section(db, section_id))
    return {"deleted": section_id}


# --- listy zadań --------------------------------------------------------------------------------------


@router.get("")
def list_tasks(
    view: View | None = None,
    project: int | None = None,
    query: str | None = None,
    label: str | None = None,
    closed: bool = False,
    days: int = 14,
    db: Session = Depends(get_db),
) -> dict:
    if query is not None or label is not None:
        text = query if query is not None else f'@"{label}"'
        rows, ctx = errors(lambda: taskquery.run(db, text))
        return {"tasks": _out(db, rows, ctx), "today": ctx.today.isoformat()}
    if project is not None:
        ids = errors(lambda: T.descendants(db, T.get_project(db, project).id))
        rows = [t for t in T.all_tasks(db, include_closed=closed) if t.project_id in ids]
        ctx = taskquery.context(db, rows)
        return {"tasks": _out(db, rows, ctx), "today": ctx.today.isoformat()}
    result = errors(lambda: taskquery.view(db, view or "today", min(max(days, 1), 366)))
    return {"tasks": _out(db, result["tasks"], result["ctx"]), "today": result["today"]}


@router.post("/quick")
def quick(body: QuickIn, db: Session = Depends(get_db)) -> dict:
    now = T.local_now(db)
    if not body.create:
        return taskquick.parse(db, body.text, now)
    task, preview = errors(lambda: taskquick.create_from_text(db, body.text, now, body.defaults))
    return {**preview, "created": _out(db, [task])[0]}


@router.post("/bulk")
def bulk(body: BulkIn, db: Session = Depends(get_db)) -> dict:
    return {"updated": errors(lambda: T.bulk_update(db, body.ids, dict(body.data)))}


@router.post("/postpone-overdue")
def postpone(body: PostponeIn, db: Session = Depends(get_db)) -> dict:
    return {"moved": errors(lambda: T.postpone_overdue(db, body.day))}


@router.get("/trash")
def trash(db: Session = Depends(get_db)) -> list[dict]:
    return T.trash(db)


@router.post("/trash/{task_id}/restore")
def restore(task_id: int, db: Session = Depends(get_db)) -> dict:
    task = errors(lambda: T.restore_task(db, task_id))
    return _out(db, [task])[0]


@router.get("/history")
def history(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    return T.history(db, min(max(limit, 1), 200))


@router.post("/history/{group_id}/undo")
def undo(group_id: str, db: Session = Depends(get_db)) -> dict:
    return {"group_id": errors(lambda: T.undo(db, group_id))}


@router.get("/timer")
def timer(db: Session = Depends(get_db)) -> dict | None:
    return T.running_timer(db)


@router.post("/timer/stop")
def stop_timer(db: Session = Depends(get_db)) -> dict:
    entry = T.stop_timer(db)
    return {"stopped": to_dict(entry) if entry else None}


@router.delete("/dependencies/{dependency_id}")
def remove_dependency(dependency_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.remove_dependency(db, dependency_id))
    return {"deleted": dependency_id}


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_comment(db, comment_id))
    return {"deleted": comment_id}


# --- filtry i automatyzacje ------------------------------------------------------------------------------


@router.get("/filters")
def filters(db: Session = Depends(get_db)) -> list[dict]:
    return [to_dict(f) for f in db.scalars(select(TaskFilter).order_by(TaskFilter.sort_order, TaskFilter.id))]


@router.post("/filters")
def add_filter(body: FilterIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.save_filter(db, body.model_dump(exclude_none=True))))


@router.patch("/filters/{filter_id}")
def patch_filter(filter_id: int, body: FilterIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.save_filter(db, body.model_dump(exclude_none=True), filter_id)))


@router.delete("/filters/{filter_id}")
def delete_filter(filter_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, TaskFilter, "task.filter", filter_id, "filtr"))
    return {"deleted": filter_id}


@router.get("/rules")
def rules(db: Session = Depends(get_db)) -> list[dict]:
    return [to_dict(r) for r in db.scalars(select(TaskRule).order_by(TaskRule.id))]


@router.post("/rules")
def add_rule(body: RuleIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: taskrules.save_rule(db, body.model_dump())))


@router.patch("/rules/{rule_id}")
def patch_rule(rule_id: int, body: RuleIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: taskrules.save_rule(db, body.model_dump(), rule_id)))


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, TaskRule, "task.rule", rule_id, "regułę"))
    return {"deleted": rule_id}


@router.post("/rules/run-daily")
def run_daily(db: Session = Depends(get_db)) -> dict:
    return {"applied": taskrules.run_daily(db)}


# --- jedno zadanie --------------------------------------------------------------------------------------


@router.post("")
def create_task(data: dict, db: Session = Depends(get_db)) -> dict:
    task = errors(lambda: T.create_task(db, data))
    return _out(db, [task])[0]


@router.get("/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)) -> dict:
    task = errors(lambda: T.get_task(db, task_id, include_deleted=True))
    out = _out(db, [task])[0]
    all_rows = T.all_tasks(db, include_closed=True)
    titles = {t.id: (t.title, t.completed_at is not None) for t in all_rows}
    out["subtasks"] = _out(db, sorted((t for t in all_rows if t.parent_id == task_id), key=lambda t: (t.sort_order, t.id)))
    out["dependencies"] = [
        {**to_dict(d), "title": titles.get(d.depends_on_id if d.task_id == task_id else d.task_id, ("?", False))[0], "direction": "before" if d.task_id == task_id else "after",
         "done": titles.get(d.depends_on_id, ("", False))[1]}
        for d in T.dependencies(db, [task_id])
    ]  # fmt: skip
    out["comments"] = [to_dict(c) for c in T.comments(db, task_id)]
    out["time_entries"] = [to_dict(e) for e in T.time_entries(db, task_id)]
    out["history"] = T.task_history(db, task_id)
    return out


@router.patch("/{task_id}")
def patch_task(task_id: int, data: dict, db: Session = Depends(get_db)) -> dict:
    task = errors(lambda: T.update_task(db, task_id, data))
    return _out(db, [task])[0]


@router.delete("/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_task(db, task_id))
    return {"deleted": task_id}


@router.post("/{task_id}/complete")
def complete(task_id: int, db: Session = Depends(get_db)) -> dict:
    result = errors(lambda: T.complete_task(db, task_id))
    return {**result, "task": _out(db, [T.get_task(db, task_id)])[0]}


@router.post("/{task_id}/cancel")
def cancel(task_id: int, db: Session = Depends(get_db)) -> dict:
    result = errors(lambda: T.complete_task(db, task_id, status="cancelled"))
    return {**result, "task": _out(db, [T.get_task(db, task_id)])[0]}


@router.post("/{task_id}/reopen")
def reopen(task_id: int, db: Session = Depends(get_db)) -> dict:
    return _out(db, [errors(lambda: T.reopen_task(db, task_id))])[0]


@router.post("/{task_id}/skip")
def skip(task_id: int, db: Session = Depends(get_db)) -> dict:
    return _out(db, [errors(lambda: T.skip_occurrence(db, task_id))])[0]


@router.post("/{task_id}/my-day")
def my_day(task_id: int, body: FlagIn, db: Session = Depends(get_db)) -> dict:
    return _out(db, [errors(lambda: T.set_my_day(db, task_id, body.on, body.day))])[0]


@router.post("/{task_id}/top3")
def top3(task_id: int, body: FlagIn, db: Session = Depends(get_db)) -> dict:
    return _out(db, [errors(lambda: T.set_top3(db, task_id, body.on, body.day))])[0]


@router.post("/{task_id}/dependencies")
def add_dependency(task_id: int, body: DependencyIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.add_dependency(db, task_id, body.depends_on_id, body.kind, body.lag_days)))


@router.post("/{task_id}/comments")
def add_comment(task_id: int, body: TextIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.add_comment(db, task_id, body.text)))


@router.post("/{task_id}/timer/start")
def start_timer(task_id: int, body: TimerIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.start_timer(db, task_id, body.kind)))


@router.post("/{task_id}/time")
def add_time(task_id: int, body: TimeIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: T.add_time(db, task_id, body.minutes, body.day)))
