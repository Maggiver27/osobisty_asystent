"""Składanie aplikacji: baza, usługi, trasy API i panel (zbudowany frontend)."""

from __future__ import annotations

import asyncio
import contextlib
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import __version__
from .api import ai_routes, auth_routes, caldav, caldav_tasks, calendar_routes, library_routes, notify_routes, planning_routes, settings_routes, shift_routes, system_routes, task_routes
from .config import Config
from .db import Database
from .services import jobs as background
from .services.health import HealthService
from .services.holidays import HolidayService
from .services.notify import Notifier
from .services.weather import WeatherService

# Zmiany w tych miejscach mogą zmienić zaplanowane powiadomienia.
_AFFECTS_NOTIFICATIONS = ("/api/shifts", "/api/settings", "/api/calendar", "/api/tasks", "/api/planner", "/api/ai", "/dav/")


def create_app(
    config: Config | None = None,
    weather: WeatherService | None = None,
    holidays: HolidayService | None = None,
    notifier: Notifier | None = None,
) -> FastAPI:
    config = config or Config.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(config.db_path)
        db.migrate(config.backup_dir)
        app.state.db = db
        app.state.health = HealthService(config, db)
        jobs = asyncio.create_task(background.run(config, db, app.state.holidays, app.state.notifier, app.state.jobs)) if config.background_jobs else None
        yield
        if jobs is not None:
            jobs.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await jobs
        db.dispose()

    app = FastAPI(title="Osobisty asystent", version=__version__, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.config = config
    app.state.weather = weather or WeatherService(config.weather_url)
    app.state.holidays = holidays or HolidayService(config.data_dir / "holidays-uk.json")
    app.state.notifier = notifier or Notifier()
    app.state.jobs = background.JobsStatus()

    @app.middleware("http")
    async def resync_notifications(request: Request, call_next):
        response = await call_next(request)
        if request.method != "GET" and response.status_code < 400 and request.url.path.startswith(_AFFECTS_NOTIFICATIONS):
            app.state.notifier.poke()
        return response

    app.include_router(auth_routes.router)
    app.include_router(settings_routes.router)
    app.include_router(system_routes.router)
    app.include_router(shift_routes.router)
    app.include_router(shift_routes.public)
    app.include_router(notify_routes.router)
    app.include_router(calendar_routes.router)
    app.include_router(calendar_routes.public)
    app.include_router(planning_routes.router)  # przed task_routes: /api/tasks/goals to nie numer zadania
    app.include_router(planning_routes.plan_router)
    app.include_router(task_routes.router)
    app.include_router(library_routes.router)
    app.include_router(ai_routes.router)
    app.include_router(caldav.manage)
    app.include_router(caldav_tasks.router)  # przed caldav.router: /dav/calendars/zadania-… to nie numer kalendarza
    app.include_router(caldav.router)
    _mount_frontend(app, config.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serwuje zbudowany panel. Nieznane ścieżki (np. /grafik) dostają index.html (routing w przeglądarce)."""
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "nie ma takiego adresu API")
        if not index.exists():
            raise HTTPException(503, "panel nie jest zbudowany: uruchom budowanie frontendu (npm run build)")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
