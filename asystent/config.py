"""Konfiguracja uruchomieniowa z zmiennych środowiskowych.

Ustawienia użytkownika (imię, język, lokalizacja…) są w bazie, patrz services/settings.py.
Tutaj tylko to, co musi być znane przed otwarciem bazy.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _default_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "OsobistyAsystent"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "osobisty-asystent"


@dataclass(frozen=True)
class Config:
    data_dir: Path = field(default_factory=_default_data_dir)
    host: str = "127.0.0.1"
    port: int = 8765
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"
    session_days: int = 30
    weather_url: str = "https://api.open-meteo.com/v1/forecast"
    ollama_url: str = "http://127.0.0.1:11434"
    background_jobs: bool = True  # powiadomienia i odświeżanie świąt; testy wyłączają

    @property
    def db_path(self) -> Path:
        return self.data_dir / "asystent.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @classmethod
    def from_env(cls) -> Config:
        env = os.environ
        defaults = cls()
        return cls(
            data_dir=Path(env["ASYSTENT_DATA_DIR"]) if env.get("ASYSTENT_DATA_DIR") else defaults.data_dir,
            host=env.get("ASYSTENT_HOST", defaults.host),
            port=int(env.get("ASYSTENT_PORT", defaults.port)),
            frontend_dist=Path(env["ASYSTENT_FRONTEND_DIST"]) if env.get("ASYSTENT_FRONTEND_DIST") else defaults.frontend_dist,
            ollama_url=env.get("ASYSTENT_OLLAMA_URL", defaults.ollama_url),
            background_jobs=env.get("ASYSTENT_BACKGROUND_JOBS", "1") != "0",
        )
