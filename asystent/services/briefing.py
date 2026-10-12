"""Briefing dnia (BRF): liczby liczy kod (zmiana, wydarzenia, zadania, pogoda, odliczanie, ostrzeżenia planera),
a tekst powstaje z szablonu albo – gdy włączysz – pisze go lokalny model (wynik z pamięci na cały dzień)."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import TaskCompletion

from . import agenda, events, planner, settings, shifts, taskquery
from .ai_llm import LlmError

_cache: dict[tuple[str, str], str] = {}
_lock = threading.Lock()


def facts(db: Session, holidays, weather=None, now: datetime | None = None) -> dict:
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    now = now or datetime.now(zone)
    today = now.astimezone(zone).date()
    start = datetime.combine(today, datetime.min.time(), zone)
    occs = [o for o in events.occurrences(db, start, start + timedelta(days=1)) if o.event.status != "cancelled"]
    timed = [o for o in occs if not o.event.all_day]
    meetings = [o for o in timed if o.event.attendees or "meet.google" in (o.event.url + o.event.description) or "zoom.us" in (o.event.url + o.event.description) or "teams.microsoft" in (o.event.url + o.event.description)]
    rows = taskquery.view(db, "today")["tasks"]
    iso = today.isoformat()
    top3 = [t for t in taskquery.view(db, "my_day")["tasks"] if t.top3 == iso]
    try:
        now_next = shifts.now_and_next(db, now)
    except shifts.ShiftError:
        now_next = {}
    summary = planner.day_summary(db, today)
    weather_today = None
    if weather is not None:
        values = settings.get_all(db)
        data = weather.get(values["location.latitude"], values["location.longitude"], values["location.timezone"], values["location.name"])
        if data.get("available"):
            weather_today = {"temperature": data["current"]["temperature"], "code": data["current"]["code"], "max": data["daily"][0]["max"] if data["daily"] else None, "rain": data["daily"][0]["precipitation"] if data["daily"] else None}
    first = min(timed, key=lambda o: o.start) if timed else None
    upcoming = next((o for o in sorted(timed, key=lambda o: o.start) if o.start > now), None)
    return {
        "day": iso,
        "shift_now": now_next.get("current"),
        "shift_next": now_next.get("next"),
        "off_block": now_next.get("off_block"),
        "after_night": summary["after_night"],
        "events": len(timed),
        "all_day": [o.event.summary for o in occs if o.event.all_day][:5],
        "meetings": len(meetings),
        "first_event": {"title": first.event.summary, "start": first.start.isoformat()} if first else None,
        "next_event": {"title": upcoming.event.summary, "start": upcoming.start.isoformat()} if upcoming else None,
        "tasks": len(rows),
        "done_today": db.scalar(select(func.count()).select_from(TaskCompletion).where(TaskCompletion.completed_at >= start)) or 0,
        "overdue": sum(1 for t in rows if t.due and t.due[:10] < iso),
        "top3": [t.title for t in top3] or [t.title for t in rows if t.priority == 1][:3],
        "free_minutes": min(summary["capacity"], summary["free_minutes"]),
        "overloaded": summary["overloaded"],
        "weather": weather_today,
        "countdowns": agenda.countdowns(db)[:3],
    }


def template_text(f: dict, language: str, name: str = "") -> str:
    zone_hm = lambda iso: datetime.fromisoformat(iso).strftime("%H:%M")  # noqa: E731 (godziny są już w strefie użytkownika)
    if language == "en":
        parts = []
        if f["shift_now"]:
            parts.append(f"You're on {f['shift_now']['name']} until {zone_hm(f['shift_now']['end'])}.")
        elif f["after_night"]:
            parts.append("After nights – keep today light.")
        parts.append(f"{f['tasks']} task(s) for today" + (f", {f['overdue']} overdue" if f["overdue"] else "") + f", {f['events']} event(s).")
        if f["top3"]:
            parts.append("Priorities: " + "; ".join(f["top3"]) + ".")
        if f["overloaded"]:
            parts.append("That's more than your free time – consider moving something.")
        return " ".join(parts)
    parts = []
    if f["shift_now"]:
        parts.append(f"Jesteś na zmianie {f['shift_now']['name']} do {zone_hm(f['shift_now']['end'])}.")
    elif f["shift_next"] and f["shift_next"]["start"][:10] == f["day"]:
        parts.append(f"Dziś zmiana {f['shift_next']['name']} od {zone_hm(f['shift_next']['start'])}.")
    elif f["after_night"]:
        parts.append("Dzień po nockach – zaplanuj lżej i odpocznij.")
    elif f["off_block"]:
        parts.append(f"Wolne – dzień {f['off_block']['day']} z {f['off_block']['of']}.")
    parts.append(f"Na dziś: {f['tasks']} zadań" + (f" (zaległe: {f['overdue']})" if f["overdue"] else "") + f" i {f['events']} wydarzeń.")
    if f["top3"]:
        parts.append("Najważniejsze: " + "; ".join(f["top3"]) + ".")
    if f["next_event"]:
        parts.append(f"Następne: {f['next_event']['title']} o {zone_hm(f['next_event']['start'])}.")
    if f["overloaded"]:
        parts.append("To więcej niż masz wolnego czasu – warto coś przesunąć.")
    return " ".join(parts)


def text(db: Session, services, now: datetime | None = None) -> dict:
    """Briefing z liczbami i tekstem; tekst AI tylko gdy włączony i Ollama działa (inaczej szablon)."""
    language = settings.get(db, "ui.language")
    f = facts(db, services.holidays, services.weather, now)
    base = template_text(f, language, settings.get(db, "profile.name"))
    out = {"facts": f, "text": base, "ai": False}
    if not settings.get(db, "ai.briefing_ai"):
        return out
    key = (f["day"], base)
    with _lock:
        if key in _cache:
            return {**out, "text": _cache[key], "ai": True}
    from . import ai_agent  # noqa: PLC0415

    provider, _note = ai_agent.provider_for(db, services)
    prompt = (
        "Napisz 2–3 zdania porannego briefingu dla osoby pracującej na zmiany, na podstawie WYŁĄCZNIE tych faktów "
        f"(nie dodawaj nic od siebie), {'po polsku' if language == 'pl' else 'in English'}, ciepło i konkretnie:\n{base}"
    )
    try:
        reply = provider.chat("Jesteś zwięzłym, życzliwym asystentem.", [{"role": "user", "content": prompt}], [], language=language)
        ai_agent._record_usage(db, reply, "briefing")
    except LlmError:
        return out
    phrased = reply.text.strip() or base
    with _lock:
        _cache[key] = phrased
    return {**out, "text": phrased, "ai": True}
