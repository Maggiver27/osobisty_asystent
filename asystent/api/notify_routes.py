"""Powiadomienia na telefon (ntfy): stan, test, synchronizacja, nowy temat."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..services import notify, settings
from .deps import get_db, require_session

router = APIRouter(prefix="/api/notify", tags=["powiadomienia"], dependencies=[Depends(require_session)])


@router.get("/status")
def status(request: Request, db: Session = Depends(get_db)) -> dict:
    return notify.status(db, request.app.state.notifier)


@router.post("/test")
def test(request: Request, db: Session = Depends(get_db)) -> dict:
    if not settings.get(db, "notify.ntfy_topic"):
        raise HTTPException(409, "najpierw ustaw temat ntfy")
    try:
        request.app.state.notifier.send_test(db)
    except notify.NotifyError as error:
        raise HTTPException(502, str(error)) from error
    return {"ok": True}


@router.post("/sync")
def sync(request: Request, db: Session = Depends(get_db)) -> dict:
    return request.app.state.notifier.sync(db, request.app.state.holidays)


@router.post("/topic")
def new_topic(db: Session = Depends(get_db)) -> dict:
    """Losuje nowy, trudny do odgadnięcia temat (temat w ntfy działa jak hasło)."""
    topic = notify.new_topic()
    settings.update(db, {"notify.ntfy_topic": topic})
    server = settings.get(db, "notify.ntfy_server")
    return {"topic": topic, "subscribe_url": f"{server}/{topic}"}
