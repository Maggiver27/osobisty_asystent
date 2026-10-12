"""Dziennik zmian z „Cofnij”, wspólny dla grafiku i kalendarza.

Jedna operacja użytkownika (albo asystenta) to grupa wpisów z tym samym group_id. Cofnięcie grupy
odtwarza stan sprzed operacji i samo trafia do dziennika (więc też da się je cofnąć).
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import date, datetime

from sqlalchemy import Date as SADate
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ChangeLog, UTCDateTime, utcnow

# nazwa encji w dzienniku -> model; moduły rejestrują swoje encje przy imporcie
REGISTRY: dict[str, type] = {}


class ChangeError(ValueError):
    pass


def register(entities: dict[str, type]) -> None:
    REGISTRY.update(entities)


def to_dict(row) -> dict:
    out = {}
    for column in sa_inspect(type(row)).columns:
        value = getattr(row, column.key)
        if isinstance(value, (date, datetime)):
            value = value.isoformat()
        out[column.key] = value
    return out


def from_dict(model, data: dict) -> dict:
    values = {}
    for column in sa_inspect(model).columns:
        if column.key not in data:
            continue
        value = data[column.key]
        if value is not None and isinstance(column.type, UTCDateTime):
            value = datetime.fromisoformat(value)
        elif value is not None and isinstance(column.type, SADate):
            value = date.fromisoformat(value)
        values[column.key] = value
    return values


class Changes:
    """Jedna operacja: zbiera wpisy dziennika pod wspólnym group_id."""

    def __init__(self, db: Session, summary: str, source: str = "user"):
        self.db = db
        self.summary = summary[:200]
        self.source = source
        self.group_id = str(uuid.uuid4())

    def _log(self, entity: str, entity_id: int, action: str, before: dict | None, after: dict | None) -> None:
        self.db.add(
            ChangeLog(
                group_id=self.group_id,
                entity=entity,
                entity_id=entity_id,
                action=action,
                before=before,
                after=after,
                summary=self.summary,
                source=self.source,
                at=utcnow(),
            )
        )

    def create(self, entity: str, row):
        self.db.add(row)
        self.db.flush()
        self._log(entity, row.id, "create", None, to_dict(row))
        return row

    def update(self, entity: str, row, values: dict):
        before = to_dict(row)
        for key, value in values.items():
            setattr(row, key, value)
        self.db.flush()
        self._log(entity, row.id, "update", before, to_dict(row))
        return row

    def delete(self, entity: str, row) -> None:
        self._log(entity, row.id, "delete", to_dict(row), None)
        self.db.delete(row)
        self.db.flush()


def history(db: Session, entities: Collection[str], limit: int = 100) -> list[dict]:
    """Ostatnie operacje dotyczące podanych encji (np. tylko grafiku albo tylko kalendarza)."""
    query = select(ChangeLog).where(ChangeLog.entity.in_(list(entities))).order_by(ChangeLog.id.desc()).limit(limit * 5)
    groups: dict[str, dict] = {}
    for row in db.scalars(query):
        group = groups.setdefault(
            row.group_id,
            {"group_id": row.group_id, "summary": row.summary, "source": row.source, "at": row.at.isoformat(), "undone": row.undone, "changes": 0},
        )
        group["changes"] += 1
    return list(groups.values())[:limit]


def undo(db: Session, group_id: str, after=None) -> str:
    """Cofa grupę. `after(changes, rows)` pozwala modułowi dopisać skutki uboczne (np. numer wersji kalendarza)."""
    rows = list(db.scalars(select(ChangeLog).where(ChangeLog.group_id == group_id).order_by(ChangeLog.id.desc())))
    if not rows:
        raise ChangeError("nie ma takiej zmiany")
    if rows[0].undone:
        raise ChangeError("ta zmiana jest już cofnięta")
    changes = Changes(db, f"Cofnięto: {rows[0].summary}", "undo")
    for row in rows:  # od najnowszej, żeby zależności wracały w dobrej kolejności
        model = REGISTRY[row.entity]
        current = db.get(model, row.entity_id)
        if row.action == "create" and current is not None:
            changes.delete(row.entity, current)
        elif row.action == "delete" and current is None:
            changes.create(row.entity, model(**from_dict(model, row.before)))
        elif row.action == "update" and current is not None:
            changes.update(row.entity, current, from_dict(model, row.before))
        row.undone = True
    if after is not None:
        after(changes, rows)
    db.commit()
    return changes.group_id
