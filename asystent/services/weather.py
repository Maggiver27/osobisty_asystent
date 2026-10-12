"""Pogoda z Open-Meteo (bez klucza). Wynik trzymany w pamięci przez 15 minut."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import httpx

from ..models import utcnow

CACHE_TTL = timedelta(minutes=15)


@dataclass
class WeatherService:
    url: str
    transport: httpx.BaseTransport | None = None  # w testach podstawiamy odpowiedź
    _cache: dict[tuple, tuple[datetime, dict]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def get(self, latitude: float, longitude: float, timezone: str, location: str) -> dict:
        key = (round(latitude, 3), round(longitude, 3), timezone)
        now = utcnow()
        with self._lock:
            cached = self._cache.get(key)
        if cached and now - cached[0] < CACHE_TTL:
            return cached[1]
        try:
            data = self._fetch(latitude, longitude, timezone)
        except (httpx.HTTPError, KeyError, ValueError):
            if cached:
                return {**cached[1], "stale": True}
            return {"available": False, "location": location}
        result = {"available": True, "stale": False, "location": location, "fetched_at": now.isoformat(), **data}
        with self._lock:
            self._cache[key] = (now, result)
        return result

    def _fetch(self, latitude: float, longitude: float, timezone: str) -> dict:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "current": "temperature_2m,weather_code,is_day,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": 14,
        }
        with httpx.Client(timeout=10, transport=self.transport) as client:
            response = client.get(self.url, params=params)
            response.raise_for_status()
            raw = response.json()
        current = raw["current"]
        daily = raw["daily"]
        return {
            "current": {
                "temperature": current["temperature_2m"],
                "code": current["weather_code"],
                "is_day": bool(current["is_day"]),
                "wind": current.get("wind_speed_10m"),
            },
            "daily": [
                {
                    "date": day,
                    "code": daily["weather_code"][i],
                    "max": daily["temperature_2m_max"][i],
                    "min": daily["temperature_2m_min"][i],
                    "precipitation": daily["precipitation_probability_max"][i],
                }
                for i, day in enumerate(daily["time"])
            ],
        }
