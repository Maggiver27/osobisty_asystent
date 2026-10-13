"""Notatki spotkania przypięte do wydarzenia: agenda, przebieg, ustalenia i zadania do zatwierdzenia.

Nagrywanie z mikrofonu i pobieranie transkrypcji z Zoom / Meet zostają przy kontach (na końcu).
Tutaj wklejasz transkrypcję albo piszesz notatki, a asystent wyciąga propozycje — nic nie wysyła.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import MeetingNote, utcnow
from . import events, tasks as T
from .changes import to_dict

DECISION = re.compile(r"^\s*(?:[-*•]\s*)?(?:decyzja|ustalenie|decision)\s*[:\-–]\s*(.+)$", re.IGNORECASE)
TASK = re.compile(r"^\s*(?:[-*•]\s*)?(?:zadanie|task|todo|action|do zrobienia)\s*[:\-–]\s*(.+)$", re.IGNORECASE)
QUESTION = re.compile(r"^\s*(?:[-*•]\s*)?(?:pytanie|question|otwarte)\s*[:\-–]\s*(.+)$", re.IGNORECASE)
# „Powinniśmy” nie jest decyzją — zostaje w notatce, dopóki ktoś tego nie zapisze wprost.


def _note(db: Session, event_id: int) -> MeetingNote | None:
    return db.scalar(select(MeetingNote).where(MeetingNote.event_id == event_id))


def for_event(db: Session, event_id: int) -> dict | None:
    row = _note(db, event_id)
    return None if row is None else _out(row)


def _out(row: MeetingNote) -> dict:
    data = to_dict(row)
    data.pop("id", None)
    return data


def _points(items: list) -> list[dict]:
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        minutes = item.get("minutes")
        if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes < 0:
            minutes = None
        out.append({"title": title[:300], "minutes": minutes})
    return out[:30]


def _decisions(items: list) -> list[dict]:
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        kind = item.get("kind") if item.get("kind") in ("decision", "task", "question") else "decision"
        out.append({
            "text": text[:500],
            "quote": str(item.get("quote") or text)[:500],
            "kind": kind,
            "accepted": bool(item.get("accepted")),
            "task_id": item.get("task_id") if isinstance(item.get("task_id"), int) else None,
        })
    return out[:40]


def save(db: Session, event_id: int, data: dict) -> dict:
    events.get_event(db, event_id)
    row = _note(db, event_id)
    values = {
        "agenda": _points(data.get("agenda") if "agenda" in data else (row.agenda if row else [])),
        "notes": str(data.get("notes") if "notes" in data else (row.notes if row else ""))[:20000],
        "transcript": str(data.get("transcript") if "transcript" in data else (row.transcript if row else ""))[:200000],
        "decisions": _decisions(data.get("decisions") if "decisions" in data else (row.decisions if row else [])),
        "updated_at": utcnow(),
    }
    if row is None:
        row = MeetingNote(event_id=event_id, **values)
        db.add(row)
    else:
        for key, value in values.items():
            setattr(row, key, value)
    db.commit()
    return _out(row)


def extract(db: Session, event_id: int) -> dict:
    """Propozycje z notatek i wklejonej transkrypcji. Nie tworzy zadań, dopóki ich nie zatwierdzisz."""
    row = _note(db, event_id)
    if row is None:
        events.get_event(db, event_id)
        raise events.EventError("najpierw zapisz notatki albo transkrypcję")
    found = list(row.decisions or [])
    seen = {item["text"].casefold() for item in found}
    for line in f"{row.notes}\n{row.transcript}".splitlines():
        kind, match = None, None
        for candidate, pattern in (("decision", DECISION), ("task", TASK), ("question", QUESTION)):
            match = pattern.match(line)
            if match:
                kind = candidate
                break
        if match is None or kind is None:
            continue
        text = match.group(1).strip()
        if not text or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        found.append({"text": text[:500], "quote": line.strip()[:500], "kind": kind, "accepted": False, "task_id": None})
    row.decisions = _decisions(found)
    row.updated_at = utcnow()
    db.commit()
    return _out(row)


def accept(db: Session, event_id: int) -> dict:
    """Z zatwierdzonych punktów „zadanie” powstają zadania. Decyzje zostają przy spotkaniu."""
    row = _note(db, event_id)
    if row is None:
        raise LookupError("nie ma notatek tego spotkania")
    event = events.get_event(db, event_id)
    updated = []
    created = 0
    for item in row.decisions or []:
        if item.get("kind") == "task" and item.get("accepted") and not item.get("task_id"):
            task = T.create_task(db, {"title": item["text"], "notes": f"Ze spotkania: {event.summary}\n{item.get('quote', '')}", "priority": 2, "due": event.start_local[:10]})
            item = {**item, "task_id": task.id}
            created += 1
        updated.append(item)
    row.decisions = updated
    row.updated_at = utcnow()
    db.commit()
    return {**_out(row), "created_tasks": created}
