from datetime import datetime, timedelta, timezone

from alembic import command

from asystent.db import Database


def test_live_is_public(client):
    assert client.get("/api/health/live").json()["ok"] is True


def test_health_report(logged_in):
    report = logged_in.get("/api/health").json()
    assert report["local"] is True
    assert report["private"] is True
    assert report["ready"] is True
    checks = {c["id"]: c for c in report["checks"]}
    assert checks["database"]["status"] == "ok"
    assert checks["ollama"]["status"] == "off"
    assert checks["weather"]["status"] == "ok"
    logged_in.put("/api/settings", json={"ai.mode": "cloud"})
    assert logged_in.get("/api/health").json()["private"] is False


def test_weather_and_cache(logged_in, fake_weather):
    weather = logged_in.get("/api/weather").json()
    assert weather["available"] is True
    assert weather["location"] == "Newark, UK"
    assert weather["current"]["temperature"] == 13.2
    assert weather["daily"][1] == {"date": "2026-10-13", "code": 61, "max": 12.0, "min": 6.1, "precipitation": 80}
    calls = fake_weather.calls
    logged_in.get("/api/weather")
    assert fake_weather.calls == calls  # z pamięci podręcznej


def test_weather_offline(logged_in, fake_weather):
    fake_weather.ok = False
    assert logged_in.get("/api/weather").json() == {"available": False, "location": "Newark, UK"}
    checks = {c["id"]: c for c in logged_in.get("/api/health").json()["checks"]}
    assert checks["weather"]["status"] == "warn"


def test_dashboard_demo(logged_in):
    data = logged_in.get("/api/dashboard").json()
    assert data["demo"] is True
    assert len(data["agenda"]) == 5
    start = datetime.fromisoformat(data["agenda"][0]["start"])
    assert start.tzinfo is not None and (start.hour, start.minute) == (8, 30)
    assert data["next_meeting"]["agenda"][1]["minutes"] == 25


def test_dashboard_next_meeting_comes_from_calendar(logged_in):
    start = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(microsecond=0, tzinfo=None)
    event = {
        "summary": "Przegląd projektu",
        "start": start.isoformat(),
        "end": (start + timedelta(hours=1)).isoformat(),
        "tz": "UTC",
        "description": "Plan na Q4.\n- Postępy (15 min)\n- Ryzyka\nDołącz: https://meet.google.com/abc-defg-hij.",
        "attendees": [{"name": "Sarah", "email": "sarah@example.com"}, {"name": "", "email": "ja@example.com", "organizer": True}],
    }
    # Sam kalendarz bez spotkań: karta pokazuje „brak”, a nie przykład.
    logged_in.post("/api/calendar/events", json={"summary": "Fryzjer", "start": start.isoformat(), "tz": "UTC"})
    assert logged_in.get("/api/dashboard").json()["next_meeting"] is None
    assert logged_in.post("/api/calendar/events", json=event).status_code == 200
    meeting = logged_in.get("/api/dashboard").json()["next_meeting"]
    assert meeting["title"] == "Przegląd projektu" and meeting["platform"] == "meet"
    assert meeting["join_url"] == "https://meet.google.com/abc-defg-hij"
    assert meeting["participants"] == ["Sarah"]
    assert meeting["agenda"] == [{"title": "Postępy", "minutes": 15}, {"title": "Ryzyka", "minutes": None}]
    assert meeting["description"].startswith("Plan na Q4.")


def test_frontend_is_served_with_spa_fallback(client):
    assert "Asystent" in client.get("/").text
    assert "Asystent" in client.get("/grafik").text
    assert client.get("/app.js").text == "console.log(1)"
    assert client.get("/api/nie-ma").status_code == 404
    assert "Asystent" in client.get("/../../etc/passwd").text  # ścieżka spoza panelu = index, nie plik


def test_migrations_match_models(tmp_path):
    db = Database(tmp_path / "m.db")
    assert db.migrate(tmp_path / "backups") is None  # pusta baza: bez kopii
    assert db.current_revision() == db.head_revision()
    cfg = db.alembic_config()
    with db.engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.check(cfg)  # rzuca wyjątek, gdy modele różnią się od migracji
    db.dispose()


def test_backup_is_a_readable_copy(tmp_path):
    db = Database(tmp_path / "b.db")
    db.migrate(tmp_path / "backups")
    copy = db.backup(tmp_path / "backups", "test")
    restored = Database(copy)
    assert restored.current_revision() == db.head_revision()
    db.dispose()
    restored.dispose()


def test_alembic_config_survives_windows_style_paths(tmp_path):
    # Na Windows ścieżka ma „C:”, a w nazwach katalogów może być „%”; ConfigParser nie może się na tym wyłożyć.
    weird = tmp_path / "C%3A" / "dane 100%"
    db = Database(weird / "x.db")
    cfg = db.alembic_config()
    assert cfg.get_main_option("sqlalchemy.url").endswith("dane 100%/x.db")
    db.migrate(weird / "backups")
    assert db.current_revision() == db.head_revision()
    db.dispose()
