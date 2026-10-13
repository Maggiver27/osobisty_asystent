"""API projektów (oś czasu, raport, szablony), celów, nawyków, przeglądu tygodnia, statystyk, importu/eksportu
zadań i planera. Dołączane przed task_routes, bo /api/tasks/{id} złapałoby /api/tasks/goals itp."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Goal, Habit, ProjectNote, Task, TaskTemplate
from ..services import planner, projects, reports, taskio, taskquery
from ..services import tasks as T
from ..services.changes import to_dict
from .deps import get_db, require_session
from .task_routes import errors

router = APIRouter(prefix="/api/tasks", tags=["projekty i planer"], dependencies=[Depends(require_session)])
plan_router = APIRouter(prefix="/api/planner", tags=["projekty i planer"], dependencies=[Depends(require_session)])


def _io(fn):
    try:
        return errors(fn)
    except taskio.ImportError_ as error:
        raise HTTPException(422, str(error)) from error


class NoteIn(BaseModel):
    kind: str = "risk"
    title: str = Field(min_length=1, max_length=300)
    detail: str = ""
    status: str = "open"
    level: str = ""
    day: str | None = None


class NamedIn(BaseModel):
    name: str | None = None


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: str = "task"
    data: dict = {}


class UseTemplateIn(BaseModel):
    start: str | None = None
    name: str | None = None
    project_id: int | None = None


class GoalIn(BaseModel):
    name: str
    period: str = ""
    description: str = ""
    key_results: list[dict] = []
    color: str | None = None
    status: str = "active"


class HabitIn(BaseModel):
    name: str
    icon: str = ""
    color: str | None = None
    period: str = "week"
    target: int = 1
    minutes: int = 0
    when: str = "any"
    preferred_time: str = ""
    archived: bool = False


class HabitLogIn(BaseModel):
    day: str | None = None
    count: int = Field(default=1, ge=0, le=20)


class TextImportIn(BaseModel):
    text: str = Field(max_length=10 * 1024 * 1024)
    project_id: int | None = None


class TodoistIn(BaseModel):
    token: str | None = None
    csv: str | None = Field(default=None, max_length=10 * 1024 * 1024)
    project: str | None = None


class PlanIn(BaseModel):
    first: str | None = None
    days: int = Field(default=7, ge=1, le=31)
    task_ids: list[int] | None = None
    habits: bool = True


class ApplyIn(BaseModel):
    proposals: list[dict] = Field(max_length=200)
    calendar_id: int | None = None


# --- projekty -----------------------------------------------------------------------------------------


@router.get("/projects/{project_id}/schedule")
def schedule(project_id: int, db: Session = Depends(get_db)) -> dict:
    return errors(lambda: projects.schedule(db, project_id))


@router.post("/projects/{project_id}/baseline")
def baseline(project_id: int, db: Session = Depends(get_db)) -> dict:
    return {"tasks": errors(lambda: projects.set_baseline(db, project_id))}


@router.get("/projects/{project_id}/report")
def report(project_id: int, db: Session = Depends(get_db)) -> dict:
    return errors(lambda: projects.report(db, project_id))


@router.post("/projects/{project_id}/notes")
def add_note(project_id: int, body: NoteIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.save_note(db, project_id, body.model_dump())))


@router.patch("/project-notes/{note_id}")
def patch_note(note_id: int, body: NoteIn, db: Session = Depends(get_db)) -> dict:
    note = db.get(ProjectNote, note_id)
    if note is None:
        raise HTTPException(404, "nie ma takiej notatki")
    return to_dict(errors(lambda: projects.save_note(db, note.project_id, body.model_dump(), note_id)))


@router.delete("/project-notes/{note_id}")
def delete_note(note_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, ProjectNote, "task.note", note_id, "notatkę projektu"))
    return {"deleted": note_id}


@router.post("/projects/{project_id}/template")
def project_template(project_id: int, body: NamedIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.template_from_project(db, project_id, body.name)))


# --- szablony, cele, nawyki ---------------------------------------------------------------------------


@router.get("/templates")
def templates(db: Session = Depends(get_db)) -> list[dict]:
    from sqlalchemy import select  # noqa: PLC0415

    return [to_dict(t) for t in db.scalars(select(TaskTemplate).order_by(TaskTemplate.name))]


@router.post("/templates")
def add_template(body: TemplateIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.save_template(db, body.model_dump())))


@router.patch("/templates/{template_id}")
def patch_template(template_id: int, body: TemplateIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.save_template(db, body.model_dump(), template_id)))


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, TaskTemplate, "task.template", template_id, "szablon"))
    return {"deleted": template_id}


@router.post("/templates/{template_id}/use")
def use_template(template_id: int, body: UseTemplateIn, db: Session = Depends(get_db)) -> dict:
    return errors(lambda: projects.use_template(db, template_id, body.start, body.name, body.project_id))


@router.get("/goals")
def goals(db: Session = Depends(get_db)) -> list[dict]:
    return projects.goals(db)


@router.post("/goals")
def add_goal(body: GoalIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.save_goal(db, body.model_dump())))


@router.patch("/goals/{goal_id}")
def patch_goal(goal_id: int, body: GoalIn, db: Session = Depends(get_db)) -> dict:
    return to_dict(errors(lambda: projects.save_goal(db, body.model_dump(), goal_id)))


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, Goal, "task.goal", goal_id, "cel"))
    return {"deleted": goal_id}


@router.get("/habits")
def habits(archived: bool = False, db: Session = Depends(get_db)) -> list[dict]:
    return projects.habits(db, archived)


@router.post("/habits")
def add_habit(body: HabitIn, db: Session = Depends(get_db)) -> dict:
    habit = errors(lambda: projects.save_habit(db, body.model_dump()))
    return projects.habit_stats(db, habit)


@router.patch("/habits/{habit_id}")
def patch_habit(habit_id: int, body: HabitIn, db: Session = Depends(get_db)) -> dict:
    habit = errors(lambda: projects.save_habit(db, body.model_dump(), habit_id))
    return projects.habit_stats(db, habit)


@router.delete("/habits/{habit_id}")
def delete_habit(habit_id: int, db: Session = Depends(get_db)) -> dict:
    errors(lambda: T.delete_named(db, Habit, "task.habit", habit_id, "nawyk"))
    return {"deleted": habit_id}


@router.post("/habits/{habit_id}/log")
def log_habit(habit_id: int, body: HabitLogIn, db: Session = Depends(get_db)) -> dict:
    return errors(lambda: projects.log_habit(db, habit_id, body.day, body.count))


# --- przegląd, statystyki, import i eksport ---------------------------------------------------------------


@router.get("/review")
def review(db: Session = Depends(get_db)) -> dict:
    return projects.weekly_review(db)


class PinIn(BaseModel):
    day: str
    task_ids: list[int] = Field(max_length=3)


def _report(request: Request, db: Session, span: str, anchor: str | None) -> dict:
    if span not in ("week", "month"):
        raise HTTPException(422, "okres: week albo month")
    try:
        day = date.fromisoformat(anchor) if anchor else None
    except ValueError as error:
        raise HTTPException(422, "nieprawidłowa data") from error
    try:
        return reports.period_report(db, request.app.state.holidays, span, day)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/period")
def period(request: Request, span: str = "week", anchor: str | None = None, db: Session = Depends(get_db)) -> dict:
    return _report(request, db, span, anchor)


@router.get("/period.pdf")
def period_pdf(request: Request, span: str = "week", anchor: str | None = None, db: Session = Depends(get_db)) -> Response:
    report = _report(request, db, span, anchor)
    name = f"raport-{span}-{report['start']}.pdf"
    return Response(reports.render_pdf(report), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/priorities")
def priorities(day: str | None = None, db: Session = Depends(get_db)) -> dict:
    try:
        anchor = date.fromisoformat(day) if day else T.local_now(db).date()
    except ValueError as error:
        raise HTTPException(422, "nieprawidłowa data") from error
    return reports.suggest_priorities(db, anchor)


@router.post("/priorities/pin")
def pin_priorities(body: PinIn, db: Session = Depends(get_db)) -> dict:
    try:
        date.fromisoformat(body.day)
    except ValueError as error:
        raise HTTPException(422, "nieprawidłowa data") from error
    wanted = list(dict.fromkeys(body.task_ids))[:3]
    current = db.scalars(select(Task).where(Task.top3 == body.day, Task.deleted_at.is_(None))).all()
    for task in current:
        if task.id not in wanted:
            errors(lambda task_id=task.id: T.set_top3(db, task_id, False, body.day))
    pinned = []
    for task_id in wanted:
        task = errors(lambda task_id=task_id: T.set_top3(db, task_id, True, body.day))
        pinned.append(task.id)
    return {"day": body.day, "ids": pinned}


@router.get("/stats")
def stats(days: int = 30, db: Session = Depends(get_db)) -> dict:
    return projects.stats(db, min(max(days, 7), 366))


def _download(body: bytes | str, media: str, name: str) -> Response:
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export.json")
def export_json(db: Session = Depends(get_db)) -> Response:
    import json  # noqa: PLC0415

    return _download(json.dumps(taskio.export_json(db), ensure_ascii=False, indent=1), "application/json", "zadania.json")


@router.post("/import.json")
def import_json(data: dict, db: Session = Depends(get_db)) -> dict:
    return _io(lambda: taskio.import_json(db, data))


@router.get("/export.csv")
def export_csv(query: str | None = None, db: Session = Depends(get_db)) -> Response:
    rows = errors(lambda: taskquery.run(db, query)[0]) if query else None
    return _download(taskio.export_csv(db, rows), "text/csv; charset=utf-8", "zadania.csv")


@router.post("/import.csv")
def import_csv(body: TextImportIn, db: Session = Depends(get_db)) -> dict:
    return _io(lambda: taskio.import_csv(db, body.text))


@router.get("/export.md")
def export_markdown(project: int | None = None, db: Session = Depends(get_db)) -> Response:
    return _download(errors(lambda: taskio.export_markdown(db, project)), "text/markdown; charset=utf-8", "zadania.md")


@router.get("/export.ics")
def export_ics(project: int | None = None, db: Session = Depends(get_db)) -> Response:
    return _download(taskio.export_ics(db, project), "text/calendar; charset=utf-8", "zadania.ics")


@router.post("/import.ics")
def import_ics(body: TextImportIn, db: Session = Depends(get_db)) -> dict:
    return _io(lambda: taskio.import_ics(db, body.text, body.project_id))


@router.post("/import/todoist")
def import_todoist(request: Request, body: TodoistIn, db: Session = Depends(get_db)) -> dict:
    if body.csv:
        return _io(lambda: taskio.import_todoist_csv(db, body.csv, body.project))
    transport = getattr(request.app.state, "http_transport", None)
    return _io(lambda: taskio.import_todoist(db, body.token or "", transport))


# --- planer ---------------------------------------------------------------------------------------------


def _day(value: str | None, db: Session) -> date:
    if not value:
        return T.local_now(db).date()
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise HTTPException(422, "nieprawidłowa data") from error


@plan_router.get("/day")
def day(day: str | None = None, db: Session = Depends(get_db)) -> dict:
    return planner.day_summary(db, _day(day, db))


@plan_router.post("/plan")
def plan(body: PlanIn, db: Session = Depends(get_db)) -> dict:
    return planner.plan(db, _day(body.first, db), body.days, body.task_ids, body.habits)


@plan_router.post("/apply")
def apply(body: ApplyIn, db: Session = Depends(get_db)) -> dict:
    created = errors(lambda: planner.apply(db, body.proposals, body.calendar_id))
    return {"events": created}


@plan_router.get("/slots")
def slots(minutes: int = 60, first: str | None = None, last: str | None = None, db: Session = Depends(get_db)) -> list[dict]:
    start = _day(first, db)
    end = _day(last, db) if last else start + timedelta(days=13)
    return planner.find_slots(db, min(max(minutes, 5), 600), start, end)
