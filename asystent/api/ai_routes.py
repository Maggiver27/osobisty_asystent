"""API asystenta AI (etap 5): rozmowa, propozycje do zatwierdzenia, dziennik, status modeli, briefing, grafik ze zdjęcia."""

from __future__ import annotations

import base64
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AiAction, AiLog
from ..services import ai_agent, ai_tools, ai_vision, briefing, shifts
from .deps import get_db, require_session

router = APIRouter(prefix="/api/ai", tags=["asystent AI"], dependencies=[Depends(require_session)])


def services(request: Request) -> ai_agent.Services:
    state = request.app.state
    return ai_agent.Services(
        ollama_url=state.config.ollama_url,
        holidays=state.holidays,
        weather=state.weather,
        ollama_transport=getattr(state, "ollama_transport", None),
        anthropic_client=getattr(state, "anthropic_client", None),
    )


def _ctx(db: Session, svc: ai_agent.Services) -> ai_tools.Ctx:
    return ai_tools.Ctx(db=db, holidays=svc.holidays, weather=svc.weather, now=datetime.now(ZoneInfo("UTC")))


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None
    cloud: bool = False  # „zapytaj mocniejszy model” (tylko w trybie hybryda)


class ApproveIn(BaseModel):
    content_hash: str = Field(min_length=64, max_length=64)


class RotaPhotoIn(BaseModel):
    calendar_id: int
    image: str = Field(max_length=12 * 1024 * 1024)  # base64 (bez nagłówka data:)
    month: str | None = None
    cloud: bool = False


class RotaApplyIn(BaseModel):
    calendar_id: int
    rows: list[dict] = Field(max_length=62)


@router.get("/status")
def status(request: Request, db: Session = Depends(get_db)) -> dict:
    return ai_agent.status(db, services(request))


@router.post("/chat")
def chat(request: Request, body: ChatIn, db: Session = Depends(get_db)) -> dict:
    try:
        return ai_agent.chat(db, services(request), body.text, body.conversation_id, body.cloud)
    except ai_agent.AiError as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/conversations")
def conversations(db: Session = Depends(get_db)) -> list[dict]:
    return ai_agent.conversations(db)


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return ai_agent.conversation(db, conversation_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        ai_agent.delete_conversation(db, conversation_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return {"deleted": conversation_id}


@router.get("/actions")
def actions(status: str | None = "pending", db: Session = Depends(get_db)) -> list[dict]:
    ai_agent.expire(db)
    query = select(AiAction).order_by(AiAction.id.desc()).limit(100)
    if status:
        query = query.where(AiAction.status == status)
    return [ai_agent.action_dict(a) for a in db.scalars(query)]


@router.post("/actions/{action_id}/approve")
def approve(action_id: int, body: ApproveIn, request: Request, db: Session = Depends(get_db)) -> dict:
    try:
        action = ai_agent.approve(db, _ctx(db, services(request)), action_id, body.content_hash)
    except ai_agent.AiError as error:
        raise HTTPException(409, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return ai_agent.action_dict(action)


@router.post("/actions/{action_id}/reject")
def reject(action_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return ai_agent.action_dict(ai_agent.reject(db, action_id))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/log")
def log(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(AiLog).order_by(AiLog.id.desc()).limit(min(max(limit, 1), 500)))
    return [{"id": r.id, "at": r.at.isoformat(), "kind": r.kind, "title": r.title, "detail": r.detail, "data": r.data} for r in rows]


@router.get("/log/verify")
def verify(db: Session = Depends(get_db)) -> dict:
    return ai_agent.verify_log(db)


@router.get("/briefing")
def get_briefing(request: Request, db: Session = Depends(get_db)) -> dict:
    return briefing.text(db, services(request))


@router.get("/next")
def next_action(request: Request, db: Session = Depends(get_db)) -> dict:
    return ai_tools.co_teraz(_ctx(db, services(request)), {})


@router.post("/rota-photo")
def rota_photo(request: Request, body: RotaPhotoIn, db: Session = Depends(get_db)) -> dict:
    try:
        image = base64.b64decode(body.image.split(",", 1)[-1], validate=True)
    except ValueError as error:
        raise HTTPException(422, "obraz: nieprawidłowe base64") from error
    try:
        return ai_vision.read_rota(db, services(request), image, body.calendar_id, body.month, body.cloud)
    except (ai_vision.VisionError, shifts.ShiftError) as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/rota-photo/apply")
def rota_apply(body: RotaApplyIn, db: Session = Depends(get_db)) -> dict:
    try:
        count = ai_vision.apply_rows(db, body.calendar_id, [r for r in body.rows if r.get("changed", True)])
    except (shifts.ShiftError, ValueError, KeyError) as error:
        raise HTTPException(422, str(error)) from error
    ai_agent.write_log(db, "executed", f"Grafik ze zdjęcia: zapisano {count} dni", data={"calendar_id": body.calendar_id})
    return {"days": count}
