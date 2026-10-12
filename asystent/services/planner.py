"""Planer i dostępność (PLN): wolne okna z grafiku, snu po nocce i kalendarza, a w nich zadania i nawyki.

Plan liczy zwykły kod (deterministycznie: ten sam stan = ten sam plan), a każda propozycja ma uzasadnienie.
Twarde ograniczenia (zmiana z dojazdem, sen po nocce, wydarzenia „zajęty”) nigdy nie są łamane;
preferencje (pora dnia, limit pracy własnej na dzień) są miękkie.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Event, Habit, HabitLog, Task
from . import events, settings, shifts
from . import tasks as T
from .recurrence import aware

WORK = {"work", "on_call", "training"}
DEFAULT_ESTIMATE = 30
PERIOD_TEXT = {"day": "dziennie", "week": "w tygodniu", "month": "w miesiącu"}
MAX_DAYS = 31


@dataclass
class Day:
    day: date
    working: bool = False
    shift_labels: list[str] = field(default_factory=list)
    after_night: bool = False
    before_night: bool = False
    heavy: bool = False
    blocked: list[tuple[datetime, datetime, str]] = field(default_factory=list)
    planned_minutes: int = 0  # bloki planera już w kalendarzu
    capacity: int = 0


@dataclass
class Window:
    start: datetime
    end: datetime
    quality: str  # full | tired

    @property
    def minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)


def _clock(value: str) -> time:
    hour, minute = (int(x) for x in value.split(":"))
    return time(hour, minute)


def _prefs(db: Session) -> dict:
    get = lambda key: settings.get(db, key)  # noqa: E731
    return {
        "zone": ZoneInfo(get("location.timezone")),
        "day_start": _clock(get("planner.day_start")),
        "day_end": _clock(get("planner.day_end")),
        "workday": int(get("planner.max_minutes_workday")),
        "offday": int(get("planner.max_minutes_offday")),
        "commute": int(get("planner.commute_minutes")),
        "min_block": int(get("planner.min_block")),
        "focus": get("planner.focus"),
        "sleep": str(get("calendar.sleep_after_night")),
    }


def days_info(db: Session, first: date, last: date, prefs: dict | None = None) -> dict[date, Day]:
    """Dla każdego dnia: zmiany, zajęte przedziały (zmiana z dojazdem, sen po nocce, wydarzenia) i limit pracy."""
    prefs = prefs or _prefs(db)
    zone = prefs["zone"]
    days = {first + timedelta(days=i): Day(first + timedelta(days=i)) for i in range((last - first).days + 1)}
    commute = timedelta(minutes=prefs["commute"])
    nights_in_row = 0
    shift_items = []
    for calendar in (c for c in shifts.calendars(db) if c.owner == "me"):
        try:
            _, items = shifts.instances(db, calendar, first - timedelta(days=4), last + timedelta(days=1))
        except shifts.ShiftError:
            continue
        shift_items.extend(items)
    shift_items.sort(key=lambda i: (i.day, i.start or datetime.min.replace(tzinfo=zone)))
    night_days: set[date] = set()
    for item in shift_items:
        kind = str(item.kind)
        if kind not in WORK and not item.shift.is_work:
            continue
        info = days.get(item.day)
        if info is not None:
            info.working = True
            info.shift_labels.append(f"{item.shift.code} {item.shift.name}")
        if item.start and item.end:
            for d in {item.start.astimezone(zone).date(), item.end.astimezone(zone).date()}:
                if d in days:
                    days[d].blocked.append((item.start - commute, item.end + commute, item.shift.name))
            if item.end.astimezone(zone).date() > item.start.astimezone(zone).date():
                night_days.add(item.day)
                wake = item.end.astimezone(zone).date()
                if wake in days:
                    days[wake].after_night = True
                    if "-" in prefs["sleep"]:
                        a, b = prefs["sleep"].split("-")
                        sleep_from = aware(datetime.combine(wake, _clock(a)), zone)
                        sleep_to = aware(datetime.combine(wake, _clock(b)), zone)
                        days[wake].blocked.append((max(sleep_from, item.end), sleep_to, "sen po nocce"))
                before = item.day - timedelta(days=1)
                if before in days and item.day - timedelta(days=1) not in night_days:
                    days[before].before_night = True
    # „ciężki tydzień”: po 3 i więcej nockach z rzędu dwa kolejne dni z połową limitu
    for d in sorted(night_days):
        nights_in_row = nights_in_row + 1 if (d - timedelta(days=1)) in night_days else 1
        if nights_in_row >= 3:
            for extra in (1, 2):
                if d + timedelta(days=extra) in days and d + timedelta(days=extra) not in night_days:
                    days[d + timedelta(days=extra)].heavy = True
    window_start = aware(datetime.combine(first, time()), zone)
    window_end = aware(datetime.combine(last + timedelta(days=1), time()), zone)
    for occ in events.occurrences(db, window_start, window_end):
        event = occ.event
        if event.all_day or event.busy == "free" or event.status == "cancelled":
            continue
        start = occ.start - timedelta(minutes=event.buffer_before or 0)
        end = occ.end + timedelta(minutes=event.buffer_after or 0)
        for d in {start.astimezone(zone).date(), end.astimezone(zone).date()}:
            if d in days:
                days[d].blocked.append((start, end, event.summary))
                if (event.extra or {}).get("X-ASYSTENT-TASK") or (event.extra or {}).get("X-ASYSTENT-HABIT"):
                    days[d].planned_minutes += int((occ.end - occ.start).total_seconds() // 60) if start.astimezone(zone).date() == d else 0
    for info in days.values():
        base = prefs["workday"] if info.working else prefs["offday"]
        if info.heavy:
            base //= 2
        info.capacity = max(0, base - info.planned_minutes)
    return days


def free_windows(info: Day, prefs: dict, now: datetime | None = None) -> list[Window]:
    zone = prefs["zone"]
    start = aware(datetime.combine(info.day, prefs["day_start"]), zone)
    end = aware(datetime.combine(info.day, prefs["day_end"]), zone)
    if now is not None:
        start = max(start, now)
    if end <= start:
        return []
    windows = [(start, end)]
    for b_start, b_end, _ in sorted(info.blocked):
        nxt = []
        for w_start, w_end in windows:
            if b_end <= w_start or b_start >= w_end:
                nxt.append((w_start, w_end))
                continue
            if b_start > w_start:
                nxt.append((w_start, b_start))
            if b_end < w_end:
                nxt.append((b_end, w_end))
        windows = nxt
    quality = "tired" if (info.after_night or info.heavy) else "full"
    out = []
    for w_start, w_end in windows:
        # po zmianie tego samego dnia (np. wieczór po dniówce 12 h) siły są mniejsze
        after_shift = any(b_end <= w_start and label not in ("sen po nocce",) for _, b_end, label in info.blocked if info.working)
        out.append(Window(w_start, w_end, "tired" if after_shift and info.working else quality))
    return [w for w in out if w.minutes >= prefs["min_block"]]


def day_summary(db: Session, day: date) -> dict:
    """Dla widoku „Dziś”: zmiana, wolny czas i ile zadań z szacunkiem przypada na ten dzień."""
    prefs = _prefs(db)
    info = days_info(db, day, day, prefs)[day]
    windows = free_windows(info, prefs)
    due_minutes = sum(t.estimate_minutes or 0 for t in T.all_tasks(db) if t.due and T.due_day(t) <= day)
    free = sum(w.minutes for w in windows)
    return {
        "day": day.isoformat(),
        "working": info.working,
        "shifts": info.shift_labels,
        "after_night": info.after_night,
        "heavy": info.heavy,
        "free_minutes": free,
        "capacity": min(info.capacity, free),
        "due_minutes": due_minutes,
        "overloaded": due_minutes > min(info.capacity, free),
    }


def _candidates(db: Session, first: date, last: date, task_ids: list[int] | None) -> list[Task]:
    rows = T.all_tasks(db)
    blocked = T.blocked_ids(db, rows)
    today = T.local_now(db).date()
    out = []
    for task in rows:
        if task_ids is not None and task.id not in task_ids:
            continue
        if task.id in blocked or task.status in ("waiting", "someday", "blocked") or task.milestone:
            continue
        if task.start_date and task.start_date > last.isoformat():
            continue
        if task_ids is None:
            due = T.due_day(task)
            wanted = task.top3 == today.isoformat() or task.my_day == today.isoformat() or (due is not None and due <= last) or task.priority == 1
            if not wanted:
                continue
            if task.block_event_id is not None and db.get(Event, task.block_event_id) is not None:
                continue  # już ma blok w kalendarzu
        out.append(task)
    out.sort(key=lambda t: (t.top3 != today.isoformat(), t.deadline or "9999", T.due_day(t) or date.max, t.priority, -(t.estimate_minutes or DEFAULT_ESTIMATE), t.id))
    return out


def _habit_days(info: Day, when: str) -> bool:
    if when == "off_days":
        return not info.working
    if when == "work_days":
        return info.working
    return True


def plan(db: Session, first: date | None = None, days: int = 7, task_ids: list[int] | None = None, include_habits: bool = True, now: datetime | None = None) -> dict:
    """Propozycje bloków czasu dla zadań (i nawyków) w kolejnych dniach. Nic nie zapisuje."""
    prefs = _prefs(db)
    zone = prefs["zone"]
    now = now or datetime.now(zone)
    first = first or now.astimezone(zone).date()
    last = first + timedelta(days=min(max(days, 1), MAX_DAYS) - 1)
    info = days_info(db, first, last, prefs)
    windows = {d: free_windows(i, prefs, now if d == now.astimezone(zone).date() else None) for d, i in info.items()}
    if prefs["focus"] == "evening":
        for d in windows:
            windows[d].sort(key=lambda w: w.start, reverse=True)
    elif prefs["focus"] == "afternoon":
        for d in windows:
            windows[d].sort(key=lambda w: abs(w.start.astimezone(zone).hour - 14))
    capacity = {d: i.capacity for d, i in info.items()}
    proposals: list[dict] = []
    warnings: list[dict] = []

    def take(day: date, minutes: int, energy: str | None) -> Window | None:
        if capacity[day] < minutes:
            return None
        for w in windows[day]:
            if w.minutes >= minutes and (energy != "high" or w.quality == "full"):
                block = Window(w.start, w.start + timedelta(minutes=minutes), w.quality)
                w.start = block.end
                capacity[day] -= minutes
                windows[day] = [x for x in windows[day] if x.minutes >= prefs["min_block"]]
                return block
        return None

    for task in _candidates(db, first, last, task_ids):
        need = task.estimate_minutes or DEFAULT_ESTIMATE
        limit = T.due_day(task)
        if task.deadline:
            limit = min(limit or date.max, date.fromisoformat(task.deadline))
        start_day = max(first, date.fromisoformat(task.start_date)) if task.start_date else first
        placed: list[Window] = []
        remaining = need
        day = start_day
        while day <= last and remaining > 0:
            chunk = min(remaining, max(prefs["min_block"], max((w.minutes for w in windows[day]), default=0)))
            block = take(day, chunk, task.energy) if chunk >= min(remaining, prefs["min_block"]) else None
            if block is not None:
                placed.append(block)
                remaining -= block.minutes
                continue
            day += timedelta(days=1)
        if remaining > 0:
            if placed:
                for block in placed:  # bez połowicznych planów: oddajemy zajęte okna
                    capacity[block.start.astimezone(zone).date()] += block.minutes
            warnings.append({"type": "no_time", "task_id": task.id, "title": task.title, "message": f"Brak wolnego czasu na „{task.title}” ({need} min) do {last.isoformat()}"})
            continue
        end_day = placed[-1].end.astimezone(zone).date()
        if limit is not None and end_day > limit:
            warnings.append({"type": "deadline_risk", "task_id": task.id, "title": task.title, "message": f"„{task.title}” zmieści się dopiero {end_day.isoformat()}, a termin to {limit.isoformat()}"})
        for block in placed:
            d = block.start.astimezone(zone).date()
            reason = []
            if task.top3:
                reason.append("3 najważniejsze")
            if task.due:
                reason.append(f"termin {task.due[:10]}")
            if task.deadline:
                reason.append(f"deadline {task.deadline}")
            reason.append(f"P{task.priority}")
            day_info = info[d]
            reason.append("dzień ze zmianą" if day_info.working else "dzień wolny")
            if block.quality == "tired":
                reason.append("mniej sił (po nocce albo po zmianie) – zadanie nie wymaga dużej energii")
            elif task.energy == "high":
                reason.append("pełna energia")
            proposals.append(
                {"kind": "task", "task_id": task.id, "title": task.title, "start": block.start.isoformat(), "end": block.end.isoformat(), "minutes": block.minutes, "reason": ", ".join(reason)}
            )

    if include_habits:
        for habit in db.scalars(select(Habit).where(Habit.archived.is_(False), Habit.minutes > 0)):
            done = _habit_done(db, habit, first)
            missing = max(0, habit.target - done) if habit.period != "day" else habit.target
            day = first
            while missing > 0 and day <= last:
                if _habit_days(info[day], habit.when) and not any(p.get("habit_id") == habit.id and p["start"][:10] == day.isoformat() for p in proposals):
                    block = None
                    if habit.preferred_time:
                        wanted = aware(datetime.combine(day, _clock(habit.preferred_time)), zone)
                        for w in windows[day]:
                            if w.start <= wanted and w.end >= wanted + timedelta(minutes=habit.minutes) and capacity[day] >= habit.minutes:
                                rest_after = Window(wanted + timedelta(minutes=habit.minutes), w.end, w.quality)
                                block = Window(wanted, wanted + timedelta(minutes=habit.minutes), w.quality)
                                w.end = wanted
                                windows[day].append(rest_after)
                                windows[day] = [x for x in windows[day] if x.minutes >= prefs["min_block"]]
                                capacity[day] -= habit.minutes
                                break
                    block = block or take(day, habit.minutes, None)
                    if block is not None:
                        proposals.append(
                            {"kind": "habit", "habit_id": habit.id, "title": habit.name, "start": block.start.isoformat(), "end": block.end.isoformat(), "minutes": block.minutes, "reason": f"nawyk {habit.target}× {PERIOD_TEXT[habit.period]}, {'dzień wolny' if not info[day].working else 'dzień ze zmianą'}"}
                        )
                        missing -= 1
                day += timedelta(days=1)

    for d, i in info.items():
        due = sum(t.estimate_minutes or 0 for t in T.all_tasks(db) if t.due and T.due_day(t) == d)
        free = sum(w.minutes for w in free_windows(i, prefs))
        if due > min(i.capacity, free) and due > 0:
            warnings.append({"type": "overloaded", "day": d.isoformat(), "message": f"{d.isoformat()}: {due} min zadań, a wolnego czasu {min(i.capacity, free)} min"})
        if i.heavy:
            warnings.append({"type": "heavy", "day": d.isoformat(), "message": f"{d.isoformat()}: po serii nocek – plan zmniejszony o połowę"})
    proposals.sort(key=lambda p: p["start"])
    return {
        "first": first.isoformat(),
        "last": last.isoformat(),
        "proposals": proposals,
        "warnings": warnings,
        "days": [
            {"day": d.isoformat(), "working": i.working, "shifts": i.shift_labels, "after_night": i.after_night, "heavy": i.heavy, "capacity": i.capacity, "free_minutes": sum(w.minutes for w in free_windows(i, prefs))}
            for d, i in info.items()
        ],
    }


def _habit_done(db: Session, habit: Habit, day: date) -> int:
    from .projects import _next_period, _period_start  # noqa: PLC0415

    start = _period_start(day, habit.period)
    end = _next_period(start, habit.period)
    return sum(row.count for row in db.scalars(select(HabitLog).where(HabitLog.habit_id == habit.id, HabitLog.day >= start.isoformat(), HabitLog.day < end.isoformat())))


def apply(db: Session, proposals: list[dict], calendar_id: int | None = None, source: str = "planer") -> list[int]:
    """Zapisuje wybrane propozycje jako bloki w kalendarzu (każdy można potem przesunąć albo usunąć)."""
    tz = settings.get(db, "location.timezone")
    if calendar_id:
        calendar = events.get_calendar(db, calendar_id)
    else:
        events.ensure_default(db, tz)
        calendar = next(c for c in events.calendars(db) if c.kind == "local")
    zone = ZoneInfo(tz)
    created = []
    for item in proposals:
        start = datetime.fromisoformat(item["start"]).astimezone(zone).replace(tzinfo=None)
        end = datetime.fromisoformat(item["end"]).astimezone(zone).replace(tzinfo=None)
        extra = {"X-ASYSTENT-TASK": str(item["task_id"])} if item.get("kind", "task") == "task" else {"X-ASYSTENT-HABIT": str(item.get("habit_id"))}
        data = {
            "calendar_id": calendar.id,
            "summary": str(item.get("title") or "Blok")[:500],
            "start": start.isoformat(timespec="seconds"),
            "end": end.isoformat(timespec="seconds"),
            "tz": tz,
            "description": f"Zaplanowane przez planer: {item.get('reason', '')}"[:2000],
            "busy": "busy",
            "extra": extra,
        }
        event = events.create_event(db, data, source=source)
        created.append(event.id)
        if item.get("kind", "task") == "task":
            task = db.get(Task, int(item["task_id"]))
            if task is not None and task.block_event_id is None:
                task.block_event_id = event.id
                db.commit()
    return created


def find_slots(db: Session, minutes: int, first: date, last: date, limit: int = 10) -> list[dict]:
    """Najlepsze okna na spotkanie (PLN-12): bez zmian, snu i zajętych wydarzeń; najpierw dni wolne i pełna energia."""
    prefs = _prefs(db)
    info = days_info(db, first, min(last, first + timedelta(days=MAX_DAYS - 1)), prefs)
    now = datetime.now(prefs["zone"])
    found = []
    for d, i in info.items():
        for w in free_windows(i, prefs, now if d == now.date() else None):
            if w.minutes >= minutes:
                score = (0 if w.quality == "full" else 1, 0 if not i.working else 1, d, w.start)
                found.append((score, {"start": w.start.isoformat(), "end": (w.start + timedelta(minutes=minutes)).isoformat(), "window_end": w.end.isoformat(), "quality": w.quality, "working_day": i.working}))
    found.sort(key=lambda x: x[0])
    return [item for _, item in found[:limit]]
