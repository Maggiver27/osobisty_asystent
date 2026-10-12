"""Logowanie do panelu: hasło (scrypt), sesje w ciasteczku, blokada po nieudanych próbach."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AuthSession, Credential, LoginAttempt, utcnow

PASSWORD_MIN_LENGTH = 8
MAX_FAILURES_PER_IP = 5
MAX_FAILURES_TOTAL = 20
LOCK_WINDOW = timedelta(minutes=15)
TOUCH_INTERVAL = timedelta(minutes=1)

_SCRYPT = {"n": 2**15, "r": 8, "p": 1}


class AuthError(Exception):
    pass


class LockedOut(AuthError):
    def __init__(self, retry_after: int):
        super().__init__("zbyt wiele nieudanych prób")
        self.retry_after = retry_after


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, maxmem=64 * 1024 * 1024, **_SCRYPT)
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    expected = base64.b64decode(digest)
    actual = hashlib.scrypt(
        password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected), maxmem=64 * 1024 * 1024
    )
    return hmac.compare_digest(actual, expected)


def is_configured(db: Session) -> bool:
    return db.scalar(select(func.count()).select_from(Credential)) > 0


def _check_password_rules(password: str) -> None:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise AuthError(f"hasło musi mieć co najmniej {PASSWORD_MIN_LENGTH} znaków")


def set_password(db: Session, password: str) -> None:
    """Ustawia albo zmienia hasło i unieważnia wszystkie sesje."""
    _check_password_rules(password)
    credential = db.scalar(select(Credential))
    if credential is None:
        db.add(Credential(password_hash=hash_password(password), created_at=utcnow(), updated_at=utcnow()))
    else:
        credential.password_hash = hash_password(password)
        credential.updated_at = utcnow()
    for session in db.scalars(select(AuthSession).where(AuthSession.revoked.is_(False))):
        session.revoked = True
    db.commit()


def _retry_after(db: Session, ip: str, now: datetime) -> int | None:
    since = now - LOCK_WINDOW
    failures = select(LoginAttempt.at).where(LoginAttempt.success.is_(False), LoginAttempt.at >= since)
    per_ip = list(db.scalars(failures.where(LoginAttempt.ip == ip).order_by(LoginAttempt.at.desc())))
    total = list(db.scalars(failures.order_by(LoginAttempt.at.desc())))
    for attempts, limit in ((per_ip, MAX_FAILURES_PER_IP), (total, MAX_FAILURES_TOTAL)):
        if len(attempts) >= limit:
            unlock = attempts[limit - 1] + LOCK_WINDOW
            return max(1, int((unlock - now).total_seconds()))
    return None


def verify_current(db: Session, password: str, ip: str) -> None:
    """Sprawdza obecne hasło (np. przy jego zmianie) z tą samą blokadą prób co logowanie."""
    now = utcnow()
    retry_after = _retry_after(db, ip, now)
    if retry_after is not None:
        raise LockedOut(retry_after)
    credential = db.scalar(select(Credential))
    ok = credential is not None and verify_password(password, credential.password_hash)
    db.add(LoginAttempt(ip=ip, success=ok, at=now))
    db.commit()
    if not ok:
        raise AuthError("nieprawidłowe obecne hasło")


@dataclass(frozen=True)
class NewSession:
    token: str
    session: AuthSession


def login(db: Session, password: str, ip: str, user_agent: str, lifetime: timedelta) -> NewSession:
    now = utcnow()
    retry_after = _retry_after(db, ip, now)
    if retry_after is not None:
        raise LockedOut(retry_after)
    credential = db.scalar(select(Credential))
    ok = credential is not None and verify_password(password, credential.password_hash)
    db.add(LoginAttempt(ip=ip, success=ok, at=now))
    if not ok:
        db.commit()
        raise AuthError("nieprawidłowe hasło")
    token = secrets.token_urlsafe(32)
    session = AuthSession(
        token_hash=_token_hash(token),
        ip=ip[:64],
        user_agent=user_agent[:300],
        created_at=now,
        last_seen_at=now,
        expires_at=now + lifetime,
    )
    db.add(session)
    db.commit()
    return NewSession(token, session)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def resolve(db: Session, token: str | None, lifetime: timedelta) -> AuthSession | None:
    """Zwraca ważną sesję dla tokenu z ciasteczka i przedłuża ją (sesja przesuwna)."""
    if not token:
        return None
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    now = utcnow()
    if session is None or session.revoked or session.expires_at <= now:
        return None
    if now - session.last_seen_at >= TOUCH_INTERVAL:
        session.last_seen_at = now
        session.expires_at = now + lifetime
        db.commit()
    return session


def list_sessions(db: Session) -> list[AuthSession]:
    now = utcnow()
    query = select(AuthSession).where(AuthSession.revoked.is_(False), AuthSession.expires_at > now)
    return list(db.scalars(query.order_by(AuthSession.last_seen_at.desc())))


def revoke(db: Session, session_id: int) -> bool:
    session = db.get(AuthSession, session_id)
    if session is None or session.revoked:
        return False
    session.revoked = True
    db.commit()
    return True
