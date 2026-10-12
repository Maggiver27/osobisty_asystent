import json

import httpx
import pytest
from fastapi.testclient import TestClient

from asystent.app import create_app
from asystent.config import Config
from asystent.services.weather import WeatherService

PASSWORD = "bardzo-tajne-haslo"

OPEN_METEO = {
    "current": {"temperature_2m": 13.2, "weather_code": 1, "is_day": 1, "wind_speed_10m": 9.5},
    "daily": {
        "time": ["2026-10-12", "2026-10-13"],
        "weather_code": [1, 61],
        "temperature_2m_max": [15.1, 12.0],
        "temperature_2m_min": [7.3, 6.1],
        "precipitation_probability_max": [10, 80],
    },
}


class FakeWeather:
    """Podstawiona odpowiedź Open-Meteo; ok=False udaje brak sieci."""

    def __init__(self):
        self.ok = True
        self.calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if not self.ok:
            raise httpx.ConnectError("brak sieci", request=request)
        return httpx.Response(200, text=json.dumps(OPEN_METEO))


@pytest.fixture
def fake_weather():
    return FakeWeather()


@pytest.fixture
def config(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>Asystent</title>", encoding="utf-8")
    (dist / "app.js").write_text("console.log(1)", encoding="utf-8")
    return Config(data_dir=tmp_path / "data", frontend_dist=dist, ollama_url="http://127.0.0.1:9")


@pytest.fixture
def client(config, fake_weather):
    weather = WeatherService(config.weather_url, transport=httpx.MockTransport(fake_weather.handler))
    with TestClient(create_app(config, weather=weather), headers={"X-Asystent": "1"}) as test_client:
        yield test_client


@pytest.fixture
def logged_in(client):
    response = client.post("/api/auth/setup", json={"password": PASSWORD})
    assert response.status_code == 200, response.text
    return client
