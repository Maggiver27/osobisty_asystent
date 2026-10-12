import time as clock
from datetime import datetime, timezone

import httpx
from fastapi.testclient import TestClient

from asystent.app import create_app
from asystent.services import notify
from asystent.services.holidays import HolidayService
from asystent.services.notify import Notifier, sequence_id
from asystent.services.settings import SECRET_MASK

from .test_shifts_api import setup_calendar

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=timezone.utc)  # wtorek 13:00 BST; wzorzec 2D 2N 4O od środy 14.10


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def enable(client, topic="asystent-test"):
    assert client.put("/api/settings", json={"notify.ntfy_topic": topic}).status_code == 200


def sync(client, now=NOW) -> dict:
    app = client.app
    with app.state.db.session() as db:
        return app.state.notifier.sync(db, app.state.holidays, now=now)


def test_alarms_and_tomorrow_are_scheduled_ahead(logged_in, fake_ntfy):
    setup_calendar(logged_in)  # D ma alarm 60 min, N bez alarmu
    enable(logged_in)
    result = sync(logged_in)
    assert result == {"scheduled": 5, "updated": 0, "cancelled": 0, "sent": 0, "errors": []}
    titles = sorted(r["json"]["title"] for r in fake_ntfy.take())
    assert titles == [
        "Jutro: Dzień 06:00–18:00",
        "Jutro: Dzień 06:00–18:00",
        "Jutro: Noc 18:00–06:00",
        "Za 1 h: Dzień 06:00–18:00",
        "Za 1 h: Dzień 06:00–18:00",
    ]
    status = logged_in.get("/api/notify/status").json()
    upcoming = [(u["kind"], u["fire_at"]) for u in status["upcoming"]]
    assert upcoming == [
        ("tomorrow", "2026-10-13T19:00:00+00:00"),  # 20:00 BST dzień wcześniej
        ("alarm", "2026-10-14T04:00:00+00:00"),  # 05:00 BST = godzina przed 06:00
        ("tomorrow", "2026-10-14T19:00:00+00:00"),
        ("alarm", "2026-10-15T04:00:00+00:00"),
        ("tomorrow", "2026-10-15T19:00:00+00:00"),
    ]
    assert status["enabled"] and status["subscribe_url"] == "https://ntfy.sh/asystent-test"


def test_payload_uses_delay_and_stable_sequence_id(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    sync(logged_in)
    first = fake_ntfy.take()
    alarm = next(r for r in first if r["json"]["title"].startswith("Za 1 h"))
    assert alarm["method"] == "POST" and alarm["url"] == "https://ntfy.sh/"
    assert alarm["json"]["topic"] == "asystent-test"
    assert alarm["json"]["delay"] == str(int(at("2026-10-14T05:00:00+01:00").timestamp()))
    assert alarm["json"]["priority"] == 4
    assert alarm["json"]["sequence_id"] == sequence_id("alarm:1:D:20261014T0500Z")
    # Ponowna synchronizacja bez zmian niczego nie wysyła.
    assert sync(logged_in)["scheduled"] == 0
    assert fake_ntfy.take() == []


def test_changed_schedule_cancels_and_replaces(logged_in, fake_ntfy):
    cal = setup_calendar(logged_in)
    enable(logged_in)
    sync(logged_in)
    fake_ntfy.take()
    # Urlop 15.10: alarm na ten dzień znika, a „Jutro” zmienia treść (ten sam identyfikator w ntfy).
    logged_in.post(f"/api/shifts/calendars/{cal['id']}/overrides", json={"first": "2026-10-15", "code": "U"})
    result = sync(logged_in)
    assert result["cancelled"] == 1 and result["updated"] == 1
    calls = fake_ntfy.take()
    deleted = [c for c in calls if c["method"] == "DELETE"]
    assert [c["url"] for c in deleted] == [f"https://ntfy.sh/asystent-test/{sequence_id('alarm:1:D:20261015T0500Z')}"]
    replaced = [c["json"] for c in calls if c["method"] == "POST"]
    assert [(r["title"], r["sequence_id"]) for r in replaced] == [("Jutro: Urlop", sequence_id("tomorrow:2026-10-15"))]


def test_delivered_messages_are_not_resent(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    sync(logged_in)
    fake_ntfy.take()
    later = at("2026-10-14T07:00:00+01:00")
    sync(logged_in, now=later)
    titles = [c["json"]["title"] for c in fake_ntfy.take()]
    assert "Jutro: Noc 18:00–06:00" in titles  # 17.10 doszło do okna 3 dni
    status = logged_in.app.state.notifier
    with logged_in.app.state.db.session() as db:
        info = notify.status(db, status, now=later)
    assert [r["kind"] for r in info["recent"]] == ["alarm", "tomorrow"]


def test_catch_up_after_computer_was_off(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    # Pierwsza synchronizacja dopiero 14.10 o 05:30 BST: alarm (05:00) przepadł, ale zmiana jeszcze się nie zaczęła.
    result = sync(logged_in, now=at("2026-10-14T05:30:00+01:00"))
    calls = fake_ntfy.take()
    alarm = next(c["json"] for c in calls if c["json"]["sequence_id"] == sequence_id("alarm:1:D:20261014T0500Z"))
    assert "delay" not in alarm
    assert result["sent"] == 1
    # „Jutro” na 14.10 (wczoraj 20:00) już nie ma sensu: dzień się zaczął.
    assert sequence_id("tomorrow:2026-10-14") not in {c["json"]["sequence_id"] for c in calls}


def test_disabling_cancels_everything(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    sync(logged_in)
    fake_ntfy.take()
    enable(logged_in, topic="")
    assert sync(logged_in)["cancelled"] == 5
    assert {c["method"] for c in fake_ntfy.take()} == {"DELETE"}
    assert logged_in.get("/api/notify/status").json()["upcoming"] == []


def test_new_topic_moves_messages(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    sync(logged_in)
    fake_ntfy.take()
    topic = logged_in.post("/api/notify/topic").json()["topic"]
    assert topic.startswith("asystent-") and len(topic) == 33
    result = sync(logged_in)
    assert result["cancelled"] == 5 and result["updated"] == 5
    calls = fake_ntfy.take()
    assert all(c["url"].startswith("https://ntfy.sh/asystent-test/") for c in calls if c["method"] == "DELETE")
    assert {c["json"]["topic"] for c in calls if c["method"] == "POST"} == {topic}


def test_off_days_and_note_reminders(logged_in, fake_ntfy):
    setup_calendar(logged_in, pattern="4O 4D")  # 14–17.10 wolne
    logged_in.put("/api/shifts/notes/2026-10-14", json={"text": "Odebrać paczkę", "reminder_time": "09:00"})
    enable(logged_in)
    assert logged_in.put("/api/settings", json={"notify.tomorrow_off_days": True}).status_code == 200
    sync(logged_in)
    titles = sorted(c["json"]["title"] for c in fake_ntfy.take())
    assert titles == ["Jutro wolne", "Jutro wolne", "Jutro wolne", "Przypomnienie: 14.10"]


def test_errors_are_reported_and_retried(logged_in, fake_ntfy):
    setup_calendar(logged_in)
    enable(logged_in)
    fake_ntfy.status = 500
    result = sync(logged_in)
    assert result["scheduled"] == 0 and len(result["errors"]) == 5
    assert "500" in logged_in.get("/api/notify/status").json()["last_error"]
    fake_ntfy.status = 200
    fake_ntfy.take()
    assert sync(logged_in)["updated"] == 5  # ponowione
    fake_ntfy.offline = True
    offline = sync(logged_in, now=at("2026-10-15T12:00:00+01:00"))
    assert offline["errors"] and "brak sieci" in offline["errors"][0]


def test_token_is_secret_and_used(logged_in, fake_ntfy):
    enable(logged_in)
    assert logged_in.put("/api/settings", json={"notify.ntfy_token": "tk_sekret"}).status_code == 200
    assert logged_in.get("/api/settings").json()["notify.ntfy_token"] == SECRET_MASK
    history = logged_in.get("/api/settings/history").json()
    assert all("tk_sekret" not in str(h) for h in history)
    # Panel odsyła maskę: token zostaje.
    assert logged_in.put("/api/settings", json={"notify.ntfy_token": SECRET_MASK}).json()["changes"] == []
    assert logged_in.post("/api/notify/test").json() == {"ok": True}
    request = fake_ntfy.take()[0]
    assert request["auth"] == "Bearer tk_sekret" and "delay" not in request["json"]


def test_test_message_needs_topic_and_reports_failure(logged_in, fake_ntfy):
    assert logged_in.post("/api/notify/test").status_code == 409
    enable(logged_in)
    fake_ntfy.offline = True
    response = logged_in.post("/api/notify/test")
    assert response.status_code == 502 and "brak połączenia" in response.json()["detail"]


def test_settings_validation(logged_in):
    for key, value in [
        ("notify.ntfy_topic", "zły temat!"),
        ("notify.ntfy_server", "ftp://x"),
        ("notify.tomorrow_time", "25:00"),
        ("notify.shift_alarms", "tak"),
    ]:
        assert logged_in.put("/api/settings", json={key: value}).status_code == 422, key
    ok = logged_in.put("/api/settings", json={"notify.ntfy_server": "https://ntfy.example.com/"})
    assert ok.json()["settings"]["notify.ntfy_server"] == "https://ntfy.example.com"


def test_background_job_runs_and_stops(config, fake_ntfy):
    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("brak sieci", request=request)

    holidays = HolidayService(config.data_dir / "holidays-uk.json", transport=httpx.MockTransport(offline))
    notifier = Notifier(transport=httpx.MockTransport(fake_ntfy.handler))
    app = create_app(config.__class__(**{**config.__dict__, "background_jobs": True}), holidays=holidays, notifier=notifier)
    with TestClient(app):
        deadline = clock.monotonic() + 10
        while notifier.last_sync is None and clock.monotonic() < deadline:
            clock.sleep(0.05)
        assert notifier.last_sync is not None and notifier.last_error is None
