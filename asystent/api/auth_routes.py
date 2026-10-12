"""Logowanie: pierwsze ustawienie hasła, logowanie, wylogowanie, sesje, zmiana hasła."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..models import AuthSession
from ..services import auth
from .deps import SESSION_COOKIE, check_csrf, client_ip, get_db, require_session, session_lifetime

router = APIRouter(prefix="/api/auth", tags=["logowanie"])


class PasswordIn(BaseModel):
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


def _set_cookie(request: Request, response: Response, token: str) -> None:
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(session_lifetime(request).total_seconds()),
        httponly=True,
        samesite="strict",
        secure=secure,
        path="/",
    )


def _start_session(request: Request, response: Response, db: Session, password: str) -> dict:
    try:
        new = auth.login(db, password, client_ip(request), request.headers.get("user-agent", ""), session_lifetime(request))
    except auth.LockedOut as error:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(error), headers={"Retry-After": str(error.retry_after)}) from error
    except auth.AuthError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    _set_cookie(request, response, new.token)
    return {"authenticated": True}


@router.get("/status")
def auth_status(request: Request, db: Session = Depends(get_db)) -> dict:
    session = auth.resolve(db, request.cookies.get(SESSION_COOKIE), session_lifetime(request))
    return {"configured": auth.is_configured(db), "authenticated": session is not None}


@router.post("/setup")
def setup(body: PasswordIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    """Pierwsze uruchomienie: ustawienie hasła. Potem ten adres jest zablokowany."""
    check_csrf(request)
    if auth.is_configured(db):
        raise HTTPException(status.HTTP_409_CONFLICT, "hasło jest już ustawione")
    try:
        auth.set_password(db, body.password)
    except auth.AuthError as error:
        raise HTTPException(422, str(error)) from error
    return _start_session(request, response, db, body.password)


@router.post("/login")
def login(body: PasswordIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    check_csrf(request)
    return _start_session(request, response, db, body.password)


@router.post("/logout")
def logout(response: Response, session: AuthSession = Depends(require_session), db: Session = Depends(get_db)) -> dict:
    auth.revoke(db, session.id)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"authenticated": False}


@router.get("/sessions")
def sessions(session: AuthSession = Depends(require_session), db: Session = Depends(get_db)) -> list[dict]:
    return [
        {
            "id": s.id,
            "current": s.id == session.id,
            "user_agent": s.user_agent,
            "ip": s.ip,
            "created_at": s.created_at.isoformat(),
            "last_seen_at": s.last_seen_at.isoformat(),
        }
        for s in auth.list_sessions(db)
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: int, _: AuthSession = Depends(require_session), db: Session = Depends(get_db)) -> dict:
    if not auth.revoke(db, session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "nie ma takiej sesji")
    return {"revoked": session_id}


@router.post("/password")
def change_password(
    body: ChangePasswordIn,
    request: Request,
    response: Response,
    _: AuthSession = Depends(require_session),
    db: Session = Depends(get_db),
) -> dict:
    """Zmiana hasła wylogowuje wszystkie urządzenia, a to bieżące loguje od nowa."""
    try:
        auth.verify_current(db, body.current_password, client_ip(request))
    except auth.LockedOut as error:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(error), headers={"Retry-After": str(error.retry_after)}) from error
    except auth.AuthError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    try:
        auth.set_password(db, body.new_password)
    except auth.AuthError as error:
        raise HTTPException(422, str(error)) from error
    return _start_session(request, response, db, body.new_password)
