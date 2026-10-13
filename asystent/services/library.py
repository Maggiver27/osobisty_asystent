"""Lokalna biblioteka bez kont: notatki, dokumenty, kontakty, pamięć, decyzje, research,
nauka, karty agentów, zakupy, podróże, zdrowie i dom. Wyszukiwanie obejmuje też zadania i wydarzenia.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Event, LibraryItem, Task, utcnow

KINDS = ("note", "document", "memory", "decision", "research", "learning", "agent", "contact", "shopping", "trip", "health", "home")

_TEXT = {
    "note": ("folder", "tags"),
    "document": (),
    "memory": ("source",),
    "decision": ("options",),
    "research": ("sources",),
    "learning": (),
    "agent": (),
    "contact": ("email", "phone", "company", "birthday"),
    "shopping": ("list",),
    "trip": ("place", "start", "end"),
    "health": ("when",),
    "home": ("who", "next"),
}
_FLAGS = {"agent": ("enabled",), "contact": ("vip",), "shopping": ("done",)}


class LibraryError(ValueError):
    pass


def _text(value: object, limit: int) -> str:
    return str(value or "").strip()[:limit]


def clean(kind: str, title: str, body: str = "", extra: dict | None = None) -> dict:
    if kind not in KINDS:
        raise LibraryError("nieznany rodzaj wpisu")
    name = _text(title, 300)
    if not name:
        raise LibraryError("brak tytułu")
    kept: dict = {}
    raw = extra or {}
    for key in _TEXT[kind]:
        if key in raw and raw[key] not in (None, ""):
            kept[key] = _text(raw[key], 500)
    for key in _FLAGS.get(kind, ()):
        if key in raw:
            value = raw[key]
            kept[key] = value if isinstance(value, bool) else str(value).lower() in ("1", "true", "tak", "yes")
    if kind == "health" and "kind" in raw:
        value = _text(raw["kind"], 20)
        if value not in ("visit", "med"):
            raise LibraryError("zdrowie: visit albo med")
        kept["kind"] = value
    return {"kind": kind, "title": name, "body": _text(body, 20000), "extra": kept}


def as_dict(item: LibraryItem) -> dict:
    return {"id": item.id, "kind": item.kind, "title": item.title, "body": item.body, "extra": item.extra or {}, "updated_at": item.updated_at.isoformat()}


def items(db: Session, kind: str) -> list[dict]:
    if kind not in KINDS:
        raise LibraryError("nieznany rodzaj wpisu")
    rows = db.scalars(select(LibraryItem).where(LibraryItem.kind == kind, LibraryItem.deleted_at.is_(None)).order_by(LibraryItem.updated_at.desc(), LibraryItem.id.desc()))
    return [as_dict(row) for row in rows]


def save(db: Session, kind: str, title: str, body: str = "", extra: dict | None = None, item_id: int | None = None) -> dict:
    data = clean(kind, title, body, extra)
    now = utcnow()
    if item_id is None:
        row = LibraryItem(**data, created_at=now, updated_at=now)
        db.add(row)
    else:
        row = db.get(LibraryItem, item_id)
        if row is None or row.deleted_at is not None:
            raise LibraryError("nie ma takiego wpisu")
        if row.kind != kind:
            raise LibraryError("nie zmieniam rodzaju wpisu")
        row.title = data["title"]
        row.body = data["body"]
        row.extra = {**(row.extra or {}), **data["extra"]}
        row.updated_at = now
    db.commit()
    db.refresh(row)
    return as_dict(row)


def remove(db: Session, item_id: int) -> None:
    row = db.get(LibraryItem, item_id)
    if row is None or row.deleted_at is not None:
        raise LibraryError("nie ma takiego wpisu")
    row.deleted_at = utcnow()
    row.updated_at = row.deleted_at
    db.commit()


def memory_lines(db: Session, limit: int = 12) -> list[str]:
    rows = db.scalars(select(LibraryItem).where(LibraryItem.kind == "memory", LibraryItem.deleted_at.is_(None)).order_by(LibraryItem.updated_at.desc()).limit(limit))
    return [f"{row.title}: {row.body}".strip() for row in rows if row.title or row.body]


def search(db: Session, text: str, limit: int = 40) -> list[dict]:
    needle = text.casefold().strip()
    if len(needle) < 2:
        raise LibraryError("wpisz co najmniej 2 znaki")
    hits: list[dict] = []

    def add(source: str, kind: str, item_id: int, title: str, snippet: str) -> None:
        if len(hits) < limit and needle in f"{title} {snippet}".casefold():
            hits.append({"source": source, "kind": kind, "id": item_id, "title": title, "snippet": snippet[:240]})

    for row in db.scalars(select(LibraryItem).where(LibraryItem.deleted_at.is_(None))):
        blob = f"{row.body} {json.dumps(row.extra or {}, ensure_ascii=False)}"
        add("library", row.kind, row.id, row.title, blob)
    for task in db.scalars(select(Task).where(Task.deleted_at.is_(None))):
        add("tasks", "task", task.id, task.title, task.notes or "")
    for event in db.scalars(select(Event).where(Event.deleted_at.is_(None), Event.parent_id.is_(None))):
        add("calendar", "event", event.id, event.summary, f"{event.location} {event.description}")
    return hits
