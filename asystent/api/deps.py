"""Wspólne zależności API: baza, sesja logowania, ochrona przed CSRF."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..models import AuthSession
from ..services import auth

SESSION_COOKIE = "asystent_session"
CSRF_HEADER = "x-asystent"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.db.session()
    try:
        yield db
    finally:
        db.close()


def session_lifetime(request: Request) -> timedelta:
    return timedelta(days=request.app.state.config.session_days)


def check_csrf(request: Request) -> None:
    """Zmiany wymagają nagłówka X-Asystent, którego obca strona nie może ustawić bez zgody CORS."""
    if request.method in UNSAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "brak nagłówka X-Asystent")


def require_session(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    check_csrf(request)
    session = auth.resolve(db, request.cookies.get(SESSION_COOKIE), session_lifetime(request))
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "zaloguj się")
    return session


LOOPBACK = {"127.0.0.1", "::1"}


def client_ip(request: Request) -> str:
    """Adres klienta. Za lokalnym pośrednikiem (tailscale serve) bierzemy X-Forwarded-For."""
    host = request.client.host if request.client else ""
    forwarded = request.headers.get("x-forwarded-for")
    if host in LOOPBACK and forwarded:
        return forwarded.split(",")[0].strip()
    return host
