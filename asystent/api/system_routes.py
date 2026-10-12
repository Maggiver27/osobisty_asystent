"""Stan systemu, pogoda i dane pulpitu."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from .. import __version__
from ..services import demo, settings
from .deps import get_db, require_session

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health/live")
def live() -> dict:
    """Publiczny test „czy serwer żyje” (dla instalatora i monitoringu), bez żadnych danych."""
    return {"ok": True, "version": __version__}


def _weather(request: Request, db: Session) -> dict:
    values = settings.get_all(db)
    return request.app.state.weather.get(
        values["location.latitude"], values["location.longitude"], values["location.timezone"], values["location.name"]
    )


@router.get("/health", dependencies=[Depends(require_session)])
def health(request: Request, db: Session = Depends(get_db)) -> dict:
    weather = _weather(request, db)
    report = request.app.state.health.report(settings.get(db, "ai.mode"), weather.get("available"))
    return {**report, "version": __version__}


@router.get("/weather", dependencies=[Depends(require_session)])
def weather(request: Request, db: Session = Depends(get_db)) -> dict:
    return _weather(request, db)


@router.get("/dashboard", dependencies=[Depends(require_session)])
def dashboard(db: Session = Depends(get_db)) -> dict:
    tz = settings.get(db, "location.timezone")
    today = datetime.now(ZoneInfo(tz)).date()
    return demo.dashboard(today, tz)
