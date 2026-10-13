"""Raport tygodnia i miesiąca z danych, które już są: grafik, zadania, cele, spotkania.

Bez wydatków, snu, zobowiązań i banku — tych modułów nie ma. PDF jest podsumowaniem do wydruku.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import HabitLog, Task, TaskCompletion, TimeEntry
from . import agenda, events, projects, settings, shifts
from . import tasks as T
from .recurrence import aware

HEAVY_MINUTES = 8 * 60


def bounds(anchor: date, span: str, week_start: str) -> tuple[date, date]:
    """Początek włącznie i koniec wyłącznie."""
    if span == "week":
        weekday = anchor.weekday()  # poniedziałek = 0
        offset = weekday if week_start != "sunday" else (weekday + 1) % 7
        start = anchor - timedelta(days=offset)
        return start, start + timedelta(days=7)
    if span != "month":
        raise ValueError("okres: week albo month")
    start = anchor.replace(day=1)
    if start.month == 12:
        return start, date(start.year + 1, 1, 1)
    return start, date(start.year, start.month + 1, 1)


def previous_bounds(start: date, end: date, span: str) -> tuple[date, date]:
    if span == "week":
        return start - timedelta(days=7), start
    prev_end = start
    prev_start = (start - timedelta(days=1)).replace(day=1)
    return prev_start, prev_end


def _window(db: Session, start: date, end: date) -> tuple[datetime, datetime, ZoneInfo]:
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    return aware(datetime.combine(start, time()), zone), aware(datetime.combine(end, time()), zone), zone


def _tasks(db: Session, start: date, end: date, zone: ZoneInfo) -> dict:
    begin, finish, _ = _window(db, start, end)
    completions = list(db.scalars(select(TaskCompletion).where(TaskCompletion.completed_at >= begin, TaskCompletion.completed_at < finish)))
    spent = db.scalar(select(func.coalesce(func.sum(TimeEntry.minutes), 0)).where(TimeEntry.started_at >= begin, TimeEntry.started_at < finish)) or 0
    by_priority = {str(n): 0 for n in range(1, 5)}
    for row in completions:
        task = db.get(Task, row.task_id)
        priority = task.priority if task is not None else 4
        by_priority[str(priority)] = by_priority.get(str(priority), 0) + 1
    today = T.local_now(db).date()
    open_rows = T.all_tasks(db)
    open_by_priority = {str(n): 0 for n in range(1, 5)}
    quadrants = {"do": 0, "plan": 0, "delegate": 0, "drop": 0}
    overdue = 0
    for task in open_rows:
        open_by_priority[str(task.priority)] += 1
        if task.due and T.due_day(task) < today:
            overdue += 1
        urgent, important = T.eisenhower(task, today)
        key = {(True, True): "do", (False, True): "plan", (True, False): "delegate", (False, False): "drop"}[(urgent, important)]
        quadrants[key] += 1
    top3 = []
    day = start
    while day < end:
        iso = day.isoformat()
        titles = [task.title for task in open_rows if task.top3 == iso]
        top3.append({"day": iso, "titles": titles})
        day += timedelta(days=1)
    return {
        "completed": len(completions),
        "completed_titles": [row.title for row in completions[:12]],
        "spent_minutes": int(spent),
        "by_priority": by_priority,
        "open": len(open_rows),
        "open_by_priority": open_by_priority,
        "overdue": overdue,
        "quadrants": quadrants,
        "top3": top3,
    }


def _shifts(db: Session, holidays, start: date, end: date) -> dict:
    totals = {"worked_minutes": 0, "shifts": 0, "nights": 0, "leave_days": 0, "sick_days": 0, "overtime_minutes": 0, "pay_gross": 0.0, "currency": None}
    last = end - timedelta(days=1)
    for calendar in shifts.calendars(db):
        if calendar.owner != "me":
            continue
        try:
            piece = shifts.stats(db, holidays, calendar.id, start, last)
        except (shifts.ShiftError, LookupError):
            continue
        for key in ("worked_minutes", "shifts", "nights", "leave_days", "sick_days", "overtime_minutes"):
            totals[key] += piece[key]
        pay = piece.get("pay")
        if pay:
            totals["pay_gross"] = round(totals["pay_gross"] + pay["gross"], 2)
            totals["currency"] = totals["currency"] or pay["currency"]
    allowance = []
    for calendar in shifts.calendars(db):
        if calendar.owner != "me":
            continue
        try:
            status = shifts.leave_status(db, calendar.id, start)
        except (shifts.ShiftError, LookupError):
            continue
        if status:
            allowance.append({"calendar_id": calendar.id, "name": calendar.name, **status})
    totals["leave"] = allowance
    return totals


def _calendar(db: Session, start: date, end: date) -> dict:
    begin, finish, _ = _window(db, start, end)
    stats = agenda.stats(db, begin, finish)
    meetings = 0
    meeting_minutes = 0
    for occ in events.occurrences(db, begin, finish):
        event = occ.event
        if event.all_day or event.status == "cancelled" or event.busy == "free":
            continue
        url, _platform = agenda._meeting_link(event)
        people = [a for a in event.attendees or [] if not a.get("organizer")]
        if not url and not people:
            continue
        meetings += 1
        start_at = occ.start if isinstance(occ.start, datetime) else begin
        end_at = occ.end if isinstance(occ.end, datetime) else finish
        meeting_minutes += max(0, int((min(end_at, finish) - max(start_at, begin)).total_seconds() // 60))
    return {**stats, "meetings": meetings, "meeting_minutes": meeting_minutes}


def _habits(db: Session, start: date, end: date) -> list[dict]:
    rows = []
    for habit in projects.habits(db):
        done = db.scalar(
            select(func.coalesce(func.sum(HabitLog.count), 0)).where(
                HabitLog.habit_id == habit["id"], HabitLog.day >= start.isoformat(), HabitLog.day < end.isoformat()
            )
        ) or 0
        rows.append({"id": habit["id"], "name": habit["name"], "done": int(done), "target": habit["target"], "period": habit["period"]})
    return rows


def _heavy(db: Session, holidays, start: date, end: date, zone: ZoneInfo) -> list[dict]:
    begin, finish, _ = _window(db, start, end)
    per_day: dict[str, int] = {}
    reasons: dict[str, list[str]] = {}
    for calendar in shifts.calendars(db):
        if calendar.owner != "me":
            continue
        try:
            _loaded, items = shifts.instances(db, calendar, start, end - timedelta(days=1))
        except (shifts.ShiftError, LookupError):
            continue
        for item in items:
            if not item.shift.is_work:
                continue
            iso = item.day.isoformat()
            minutes = int(item.worked.total_seconds() // 60)
            per_day[iso] = per_day.get(iso, 0) + minutes
            reasons.setdefault(iso, [])
            if "grafik" not in reasons[iso]:
                reasons[iso].append("grafik")
    for occ in events.occurrences(db, begin, finish):
        if occ.event.all_day or occ.event.busy == "free" or not isinstance(occ.start, datetime):
            continue
        iso = occ.start.astimezone(zone).date().isoformat()
        minutes = max(0, int((occ.end - occ.start).total_seconds() // 60)) if isinstance(occ.end, datetime) else 0
        per_day[iso] = per_day.get(iso, 0) + minutes
        reasons.setdefault(iso, [])
        if "kalendarz" not in reasons[iso]:
            reasons[iso].append("kalendarz")
    return [{"day": day, "minutes": minutes, "because": reasons.get(day, [])} for day, minutes in sorted(per_day.items()) if minutes >= HEAVY_MINUTES]


def _suggestions(tasks: dict, calendar: dict, goals: list[dict], heavy: list[dict], span: str) -> list[str]:
    codes = []
    if tasks["overdue"]:
        codes.append("overdue")
    if calendar["meeting_minutes"] >= 180:
        codes.append("meetings")
    if heavy:
        codes.append("heavy")
    empty_top3 = sum(1 for day in tasks["top3"] if not day["titles"])
    if empty_top3 >= (3 if span == "week" else 10):
        codes.append("top3")
    if any(goal["status"] == "active" and goal["progress"] < 0.25 for goal in goals):
        codes.append("goals")
    return codes


def _metrics(db: Session, holidays, start: date, end: date) -> dict:
    _begin, _finish, zone = _window(db, start, end)
    task_part = _tasks(db, start, end, zone)
    calendar = _calendar(db, start, end)
    goal_rows = [goal for goal in projects.goals(db) if goal["status"] == "active"]
    heavy = _heavy(db, holidays, start, end, zone)
    return {
        "tasks": task_part,
        "shifts": _shifts(db, holidays, start, end),
        "calendar": {
            "total_minutes": calendar["total_minutes"],
            "meeting_minutes": calendar["meeting_minutes"],
            "meetings": calendar["meetings"],
            "by_category": calendar["by_category"],
        },
        "goals": [{"id": goal["id"], "name": goal["name"], "progress": goal["progress"]} for goal in goal_rows],
        "habits": _habits(db, start, end),
        "heavy_days": heavy,
        "time": {
            "work_minutes": 0,  # filled below
            "meeting_minutes": calendar["meeting_minutes"],
            "task_minutes": task_part["spent_minutes"],
            "calendar_minutes": calendar["total_minutes"],
        },
    }


def period_report(db: Session, holidays, span: str, anchor: date | None = None) -> dict:
    if anchor is None:
        anchor = T.local_now(db).date()
    week_start = settings.get(db, "calendar.week_start")
    start, end = bounds(anchor, span, week_start)
    current = _metrics(db, holidays, start, end)
    current["time"]["work_minutes"] = current["shifts"]["worked_minutes"]
    prev_start, prev_end = previous_bounds(start, end, span)
    previous = _metrics(db, holidays, prev_start, prev_end)
    previous["time"]["work_minutes"] = previous["shifts"]["worked_minutes"]
    focus = _focus(db, start, end)
    return {
        "span": span,
        "start": start.isoformat(),
        "end": (end - timedelta(days=1)).isoformat(),
        "previous_start": prev_start.isoformat(),
        "previous_end": (prev_end - timedelta(days=1)).isoformat(),
        **current,
        "focus": focus,
        "suggestions": _suggestions(current["tasks"], current["calendar"], projects.goals(db), current["heavy_days"], span),
        "compare": {
            "completed": current["tasks"]["completed"] - previous["tasks"]["completed"],
            "worked_minutes": current["shifts"]["worked_minutes"] - previous["shifts"]["worked_minutes"],
            "meeting_minutes": current["calendar"]["meeting_minutes"] - previous["calendar"]["meeting_minutes"],
            "pay_gross": round(current["shifts"]["pay_gross"] - previous["shifts"]["pay_gross"], 2),
        },
    }


def _focus(db: Session, start: date, end: date) -> list[dict]:
    """Trzy najważniejsze otwarte zadania w okresie: pilne i ważne, potem P1."""
    today = T.local_now(db).date()
    ranked = []
    for task in T.all_tasks(db):
        due = T.due_day(task)
        in_period = due is not None and start <= due < end
        urgent, important = T.eisenhower(task, today)
        if not in_period and task.priority > 2 and not (urgent and important):
            continue
        ranked.append((not (urgent and important), task.priority, due or date.max, task.id, task))
    ranked.sort()
    return [{"id": task.id, "title": task.title, "priority": task.priority, "due": task.due, "urgent": T.eisenhower(task, today)[0], "important": T.eisenhower(task, today)[1]} for *_, task in ranked[:3]]


def suggest_priorities(db: Session, day: date) -> dict:
    """Propozycja trzech najważniejszych na wskazany dzień. Nic nie zapisuje."""
    today = T.local_now(db).date()
    chosen = [task for task in T.all_tasks(db) if task.top3 == day.isoformat()]
    ranked = []
    for task in T.all_tasks(db):
        if task.id in {item.id for item in chosen}:
            continue
        urgent, important = T.eisenhower(task, today)
        due = T.due_day(task)
        due_today = due == day
        ranked.append((not due_today, not (urgent and important), task.priority, due or date.max, task.id, task, urgent, important))
    ranked.sort()
    suggested = []
    for *_, task, urgent, important in ranked[: max(0, 3 - len(chosen))]:
        suggested.append({"id": task.id, "title": task.title, "priority": task.priority, "due": task.due, "urgent": urgent, "important": important})
    return {"day": day.isoformat(), "chosen": [{"id": task.id, "title": task.title} for task in chosen], "suggested": suggested}


_ASCII = str.maketrans({"ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n", "ó": "o", "ś": "s", "ź": "z", "ż": "z", "Ą": "A", "Ć": "C", "Ę": "E", "Ł": "L", "Ń": "N", "Ó": "O", "Ś": "S", "Ź": "Z", "Ż": "Z"})


def _pdf_escape(text: str) -> str:
    cleaned = text.translate(_ASCII).encode("latin-1", "replace").decode("latin-1")
    return cleaned.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def report_lines(report: dict) -> list[str]:
    tasks = report["tasks"]
    shift = report["shifts"]
    calendar = report["calendar"]
    lines = [
        f"Raport {report['span']}: {report['start']} - {report['end']}",
        f"Poprzedni okres: {report['previous_start']} - {report['previous_end']}",
        f"Ukonczone zadania: {tasks['completed']} ({report['compare']['completed']:+d})",
        f"Otwarte: {tasks['open']}, zalegle: {tasks['overdue']}, czas zadan: {tasks['spent_minutes']} min",
        f"Priorytety ukonczonych P1-P4: {tasks['by_priority']['1']}/{tasks['by_priority']['2']}/{tasks['by_priority']['3']}/{tasks['by_priority']['4']}",
        f"Macierz: zrob teraz {tasks['quadrants']['do']}, zaplanuj {tasks['quadrants']['plan']}, deleguj {tasks['quadrants']['delegate']}, odpusc {tasks['quadrants']['drop']}",
        f"Grafik: {shift['worked_minutes']} min, zmiany {shift['shifts']}, nocki {shift['nights']}, urlop {shift['leave_days']} dni",
        f"Wyplata brutto: {shift['pay_gross']} {shift['currency'] or ''}".rstrip(),
        f"Spotkania: {calendar['meetings']} ({calendar['meeting_minutes']} min), kalendarz: {calendar['total_minutes']} min",
    ]
    if report["goals"]:
        lines.append("Cele: " + "; ".join(f"{goal['name']} {round(goal['progress'] * 100)}%" for goal in report["goals"][:6]))
    if report["heavy_days"]:
        lines.append("Ciezkie dni: " + ", ".join(day["day"] for day in report["heavy_days"]))
    if report["focus"]:
        lines.append("Priorytety okresu: " + "; ".join(item["title"] for item in report["focus"]))
    return lines


def render_pdf(report: dict) -> bytes:
    """Prosty PDF (jedna czcionka podstawowa). Polskie znaki są w panelu; w pliku bez czcionki systemowej — bez ogonków."""
    lines = report_lines(report)
    pages: list[list[str]] = []
    chunk: list[str] = []
    for line in lines:
        chunk.append(line[:110])
        if len(chunk) == 40:
            pages.append(chunk)
            chunk = []
    if chunk or not pages:
        pages.append(chunk or ["Raport"])
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font_id = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    content_ids = []
    for page in pages:
        commands = ["BT", "/F1 11 Tf", "50 800 Td", "16 TL"]
        for index, line in enumerate(page):
            if index:
                commands.append("T*")
            commands.append(f"({_pdf_escape(line)}) Tj")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1", "replace")
        content_ids.append(add(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"))
    for content_id in content_ids:
        page_ids.append(
            add(
                f"<< /Type /Page /Parent 0 0 R /MediaBox [0 0 595 842] /Contents {content_id} 0 R "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
            )
        )
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    pages_id = add(f"<< /Type /Pages /Count {len(page_ids)} /Kids [{kids}] >>".encode())
    # Parent 0 0 R is rewritten below once the pages object id is known.
    catalog_id = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())
    fixed = []
    for body in objects:
        fixed.append(body.replace(b"/Parent 0 0 R", f"/Parent {pages_id} 0 R".encode()))
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(fixed, start=1):
        offsets.append(len(out))
        out.extend(f"{index} 0 obj\n".encode())
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(fixed) + 1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(fixed) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(out)
