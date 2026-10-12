"""Składanie aplikacji: baza, usługi, trasy API i panel (zbudowany frontend)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import __version__
from .api import auth_routes, settings_routes, shift_routes, system_routes
from .config import Config
from .db import Database
from .services.health import HealthService
from .services.holidays import HolidayService
from .services.weather import WeatherService


def create_app(config: Config | None = None, weather: WeatherService | None = None, holidays: HolidayService | None = None) -> FastAPI:
    config = config or Config.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(config.db_path)
        db.migrate(config.backup_dir)
        app.state.db = db
        app.state.health = HealthService(config, db)
        yield
        db.dispose()

    app = FastAPI(title="Osobisty asystent", version=__version__, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.config = config
    app.state.weather = weather or WeatherService(config.weather_url)
    app.state.holidays = holidays or HolidayService(config.data_dir / "holidays-uk.json")

    app.include_router(auth_routes.router)
    app.include_router(settings_routes.router)
    app.include_router(system_routes.router)
    app.include_router(shift_routes.router)
    app.include_router(shift_routes.public)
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
