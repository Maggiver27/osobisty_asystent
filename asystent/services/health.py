"""Stan systemu: statusy LOCAL / PRIVATE / READY z mockupu i szczegółowe kontrole."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field

import httpx
from sqlalchemy import text

from ..config import Config
from ..db import Database

GB = 1024**3


@dataclass
class Check:
    id: str
    status: str  # ok | warn | error | off
    detail: str
    critical: bool = False


@dataclass
class _Cached:
    value: object = None
    at: float = 0.0


@dataclass
class HealthService:
    config: Config
    db: Database
    _gpu: _Cached = field(default_factory=_Cached)
    _ollama: _Cached = field(default_factory=_Cached)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def report(self, ai_mode: str, weather_ok: bool | None) -> dict:
        checks = [self._database(), self._disk(), self._ollama_check(), self._gpu_check()]
        if weather_ok is not None:
            checks.append(Check("weather", "ok" if weather_ok else "warn", "pogoda dostępna" if weather_ok else "brak połączenia z serwisem pogody"))
        ready = all(c.status != "error" for c in checks if c.critical)
        return {
            "local": True,  # serwer działa na Twoim komputerze
            "private": ai_mode == "local",
            "ready": ready,
            "ai_mode": ai_mode,
            "checks": [c.__dict__ for c in checks],
        }

    def _database(self) -> Check:
        try:
            with self.db.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            current, head = self.db.current_revision(), self.db.head_revision()
        except Exception as error:  # noqa: BLE001 - każdy błąd bazy to stan „error”
            return Check("database", "error", f"baza niedostępna: {error}", critical=True)
        if current != head:
            return Check("database", "error", f"schemat bazy nieaktualny ({current} ≠ {head})", critical=True)
        return Check("database", "ok", f"baza działa, schemat {current}", critical=True)

    def _disk(self) -> Check:
        free = shutil.disk_usage(self.config.data_dir).free
        if free < 1 * GB:
            return Check("disk", "error", f"mało miejsca: {free / GB:.1f} GB", critical=True)
        if free < 5 * GB:
            return Check("disk", "warn", f"wolne miejsce: {free / GB:.1f} GB", critical=True)
        return Check("disk", "ok", f"wolne miejsce: {free / GB:.0f} GB", critical=True)

    def _cached(self, slot: _Cached, ttl: float, compute):
        with self._lock:
            if slot.value is not None and time.monotonic() - slot.at < ttl:
                return slot.value
        value = compute()
        with self._lock:
            slot.value, slot.at = value, time.monotonic()
        return value

    def _ollama_check(self) -> Check:
        def compute() -> Check:
            try:
                response = httpx.get(f"{self.config.ollama_url}/api/version", timeout=2)
                response.raise_for_status()
                return Check("ollama", "ok", f"Ollama {response.json().get('version', '')}".strip())
            except (httpx.HTTPError, ValueError):
                return Check("ollama", "off", "Ollama nie odpowiada (AI będzie potrzebne od etapu 5)")

        return self._cached(self._ollama, 30, compute)

    def _gpu_check(self) -> Check:
        def compute() -> Check:
            exe = shutil.which("nvidia-smi")
            if exe is None:
                return Check("gpu", "off", "brak nvidia-smi")
            query = "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total"
            try:
                out = subprocess.run([exe, query, "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3, check=True).stdout
                name, temp, util, used, total = [part.strip() for part in out.splitlines()[0].split(",")]
            except (subprocess.SubprocessError, OSError, ValueError, IndexError):
                return Check("gpu", "warn", "nie udało się odczytać karty")
            status = "warn" if int(temp) >= 85 else "ok"
            return Check("gpu", status, f"{name}: {temp}°C, obciążenie {util}%, pamięć {int(used) / 1024:.1f}/{int(total) / 1024:.0f} GB")

        return self._cached(self._gpu, 30, compute)
