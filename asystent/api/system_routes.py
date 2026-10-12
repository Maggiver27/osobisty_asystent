"""Stan systemu, pogoda, dane pulpitu i kopie zapasowe."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import __version__
from ..models import Event
from ..services import agenda, backups, demo, settings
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
    data = demo.dashboard(today, tz)
    # Pulpit przechodzi na prawdziwe dane moduł po module: gdy masz już kalendarz, spotkanie jest z niego.
    if db.scalar(select(Event.id).where(Event.deleted_at.is_(None)).limit(1)) is not None:
        data["next_meeting"] = agenda.next_meeting(db)
    return data


@router.get("/backups", dependencies=[Depends(require_session)])
def list_backups(request: Request, db: Session = Depends(get_db)) -> dict:
    config = request.app.state.config
    jobs = request.app.state.jobs
    return {
        "directory": str(config.backup_dir),
        "copy_to": settings.get(db, "backup.copy_to"),
        "keep": settings.get(db, "backup.keep"),
        "last_error": jobs.last_backup_error,
        "items": [b.as_dict() for b in backups.list_backups(config.backup_dir)],
    }


@router.post("/backups", dependencies=[Depends(require_session)])
def backup_now(request: Request) -> dict:
    config = request.app.state.config
    try:
        path = request.app.state.db.backup(config.backup_dir, "reczna")
    except OSError as error:
        raise HTTPException(500, f"kopia nie powiodła się: {error}") from error
    return next(b.as_dict() for b in backups.list_backups(config.backup_dir) if b.path == path)


@router.get("/backups/{name}", dependencies=[Depends(require_session)])
def download_backup(name: str, request: Request) -> FileResponse:
    path = backups.find(request.app.state.config.backup_dir, name)
    if path is None:
        raise HTTPException(404, "nie ma takiej kopii")
    return FileResponse(path, media_type="application/vnd.sqlite3", filename=name)
