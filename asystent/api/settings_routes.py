"""Ustawienia: odczyt, zmiana, historia i cofanie."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..models import SettingChange
from ..services import settings
from .deps import get_db, require_session

router = APIRouter(prefix="/api/settings", tags=["ustawienia"], dependencies=[Depends(require_session)])


def _change(change: SettingChange) -> dict:
    return {
        "id": change.id,
        "key": change.key,
        "old_value": settings.masked(change.key, change.old_value),
        "new_value": settings.masked(change.key, change.new_value),
        "source": change.source,
        "reverts_id": change.reverts_id,
        "changed_at": change.changed_at.isoformat(),
    }


@router.get("")
def read_all(db: Session = Depends(get_db)) -> dict:
    return settings.get_all(db)


@router.put("")
def update(changes: dict[str, object], db: Session = Depends(get_db)) -> dict:
    try:
        recorded = settings.update(db, changes)
    except settings.SettingsError as error:
        raise HTTPException(422, str(error)) from error
    return {"settings": settings.get_all(db), "changes": [_change(c) for c in recorded]}


@router.get("/history")
def history(limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return [_change(c) for c in settings.history(db, min(max(limit, 1), 500))]


@router.post("/history/{change_id}/undo")
def undo(change_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        change = settings.undo(db, change_id)
    except settings.SettingsError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    return {"settings": settings.get_all(db), "change": _change(change)}
