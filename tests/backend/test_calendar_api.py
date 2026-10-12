import csv
import io
from datetime import datetime, timedelta, timezone

import httpx

from .test_notify import enable, sync
from .test_shifts_api import setup_calendar

OUTLOOK = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:Microsoft Exchange Server 2010
BEGIN:VTIMEZONE
TZID:GMT Standard Time
BEGIN:STANDARD
DTSTART:16010101T020000
TZOFFSETFROM:+0100
TZOFFSETTO:+0000
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=-1SU;BYMONTH=10
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:16010101T010000
TZOFFSETFROM:+0000
TZOFFSETTO:+0100
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=-1SU;BYMONTH=3
END:DAYLIGHT
END:VTIMEZONE
BEGIN:VEVENT
UID:outlook-1
SUMMARY:Szkolenie BHP
DTSTART;TZID=GMT Standard Time:20261020T150000
DTEND;TZID=GMT Standard Time:20261020T160000
BEGIN:VALARM
ACTION:DISPLAY
TRIGGER:-PT15M
END:VALARM
ATTENDEE;CN=Mark;PARTSTAT=ACCEPTED;ROLE=OPT-PARTICIPANT:mailto:mark@example.com
X-MICROSOFT-CDO-BUSYSTATUS:OOF
X-MOZ-GENERATION:3
END:VEVENT
BEGIN:VEVENT
UID:utc-1
SUMMARY:Webinar
DTSTART:20261021T170000Z
DTEND:20261021T180000Z
END:VEVENT
END:VCALENDAR
"""


def default_calendar(client) -> int:
    return client.get("/api/calendar/calendars").json()[0]["id"]


def add(client, **data) -> dict:
    response = client.post("/api/calendar/events", json=data)
    assert response.status_code == 200, response.text
    return response.json()


def view(client, start: str, end: str, **params) -> dict:
    response = client.get("/api/calendar/view", params={"start": start, "end": end, **params})
    assert response.status_code == 200, response.text
    return response.json()


def summaries(client, start, end, **params) -> list[str]:
    return [e["summary"] for e in view(client, start, end, **params)["events"]]


def test_default_calendar_crud_scopes_trash_and_undo(logged_in):
    calendars = logged_in.get("/api/calendar/calendars").json()
    assert [c["name"] for c in calendars] == ["Mój kalendarz"] and calendars[0]["timezone"] == "Europe/London"
    series = add(logged_in, summary="Siłownia", start="2026-10-13T18:00:00", end="2026-10-13T19:30:00", rrule="FREQ=WEEKLY;BYDAY=TU")
    assert series["recurring"] and series["calendar_id"] == calendars[0]["id"]
    occ = view(logged_in, "2026-10-19", "2026-10-26")["events"][0]
    assert occ["recurrence_id"] == "2026-10-20T18:00:00" and occ["start"] == "2026-10-20T18:00:00+01:00"

    moved = logged_in.patch(f"/api/calendar/events/{series['id']}", params={"scope": "this", "occurrence": occ["recurrence_id"]}, json={"start": "2026-10-20T19:00:00", "end": "2026-10-20T20:00:00"})
    assert moved.status_code == 200 and moved.json()["recurrence_id"] == "2026-10-20T18:00:00"
    assert view(logged_in, "2026-10-19", "2026-10-26")["events"][0]["start"].startswith("2026-10-20T19:00")

    logged_in.delete(f"/api/calendar/events/{series['id']}", params={"scope": "following", "occurrence": "2026-11-03T18:00:00"})
    assert summaries(logged_in, "2026-11-01", "2026-11-30") == []
    logged_in.delete(f"/api/calendar/events/{series['id']}")
    assert summaries(logged_in, "2026-10-01", "2026-10-31") == []
    assert [t["summary"] for t in logged_in.get("/api/calendar/trash").json()] == ["Siłownia"]
    logged_in.post(f"/api/calendar/trash/{series['id']}/restore")
    assert summaries(logged_in, "2026-10-19", "2026-10-26") == ["Siłownia"]

    history = logged_in.get("/api/calendar/history").json()
    assert history[0]["summary"].startswith("Przywrócono z kosza")
    logged_in.post(f"/api/calendar/history/{history[0]['group_id']}/undo")
    assert summaries(logged_in, "2026-10-19", "2026-10-26") == []
    # Historia grafiku nie miesza się z historią kalendarza.
    assert all(not h["summary"].startswith(("Do kosza", "Nowe wydarzenie")) for h in logged_in.get("/api/shifts/history").json())


def test_validation_errors(logged_in):
    assert logged_in.post("/api/calendar/events", json={"summary": "X", "start": "2026-10-20T15:00:00", "end": "2026-10-20T14:00:00"}).status_code == 422
    assert logged_in.post("/api/calendar/events", json={"summary": "X", "start": "nie-data"}).status_code == 422
    assert logged_in.get("/api/calendar/events/999").status_code == 404
    assert logged_in.get("/api/calendar/view", params={"start": "2026-01-01", "end": "2030-01-01"}).status_code == 422


def test_layers_shifts_sleep_holidays_and_conflicts(logged_in):
    setup_calendar(logged_in)  # 2D 2N 4O od 14.10: noce 16 i 17.10
    work = add(logged_in, summary="Dentysta", start="2026-10-14T10:00:00", end="2026-10-14T10:30:00")
    nap = add(logged_in, summary="Kurier", start="2026-10-18T11:00:00", end="2026-10-18T11:15:00")
    free = add(logged_in, summary="Kawa", start="2026-10-18T16:00:00", end="2026-10-18T17:00:00")
    data = view(logged_in, "2026-10-14", "2026-10-20")
    assert [s["code"] for s in data["shifts"]] == ["D", "D", "N", "N"]
    assert [(s["start"][:16], s["end"][:16]) for s in data["sleep"]] == [("2026-10-17T08:00", "2026-10-17T15:00"), ("2026-10-18T08:00", "2026-10-18T15:00")]
    assert data["conflicts"][f"{work['id']}:"][0]["type"] == "shift"
    assert data["conflicts"][f"{nap['id']}:"][0]["type"] == "sleep"
    assert f"{free['id']}:" not in data["conflicts"]
    christmas = view(logged_in, "2026-12-24", "2026-12-29")["holidays"]
    assert [h["date"] for h in christmas] == ["2026-12-25", "2026-12-28"]  # 26.12 to sobota: Boxing Day w poniedziałek
    logged_in.put("/api/settings", json={"calendar.show_shifts": False, "calendar.holidays": []})
    hidden = view(logged_in, "2026-12-20", "2026-12-27")
    assert hidden["shifts"] == [] and hidden["holidays"] == []


def test_quick_add_categories_search_stats_and_countdown(logged_in):
    health = logged_in.post("/api/calendar/categories", json={"name": "Zdrowie", "color": "#22c55e"}).json()
    preview = logged_in.post("/api/calendar/quick", json={"text": "jutro 15 dentysta 30 min #zdrowie"}).json()
    assert preview["event"]["summary"] == "dentysta" and preview["event"]["category_id"] == health["id"]
    created = add(logged_in, **preview["event"])
    assert created["category_id"] == health["id"]
    add(logged_in, summary="Urlop w Polsce", all_day=True, start="2027-07-01", end="2027-07-15", countdown=True)
    add(logged_in, summary="Spotkanie z Łukaszem", start="2026-11-02T10:00:00", end="2026-11-02T11:00:00", location="Biuro", category_id=health["id"])

    found = logged_in.get("/api/calendar/search", params={"q": "ŁUKASZ"}).json()
    assert [f["summary"] for f in found] == ["Spotkanie z Łukaszem"]
    stats = logged_in.get("/api/calendar/stats", params={"start": "2026-11-01", "end": "2026-11-08"}).json()
    assert stats["total_minutes"] == 60 and stats["by_category"][0]["name"] == "Zdrowie"
    countdown = logged_in.get("/api/calendar/countdowns").json()
    assert countdown[0]["summary"] == "Urlop w Polsce" and countdown[0]["days"] > 200
    logged_in.delete(f"/api/calendar/categories/{health['id']}")
    assert logged_in.get(f"/api/calendar/events/{created['id']}").json()["category_id"] is None


def test_ics_round_trip_keeps_series_exceptions_reminders_and_people(logged_in):
    cal = default_calendar(logged_in)
    series = add(
        logged_in,
        summary="Kurs angielskiego",
        start="2026-10-13T18:00:00",
        end="2026-10-13T19:30:00",
        rrule="FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;COUNT=6",
        reminders=[{"minutes": 30}, {"minutes": 1440}],
        attendees=[{"name": "Anna", "email": "anna@example.com", "status": "accepted"}],
        location="Newark",
        privacy="private",
    )
    logged_in.patch(f"/api/calendar/events/{series['id']}", params={"scope": "this", "occurrence": "2026-10-27T18:00:00"}, json={"start": "2026-10-28T18:00:00", "end": "2026-10-28T19:30:00"})
    logged_in.delete(f"/api/calendar/events/{series['id']}", params={"scope": "this", "occurrence": "2026-11-10T18:00:00"})
    exported = logged_in.get(f"/api/calendar/calendars/{cal}/export.ics")
    assert exported.status_code == 200 and b"BEGIN:VTIMEZONE" in exported.content and b"UNTIL" not in exported.content
    text = exported.content.decode()
    assert "RECURRENCE-ID;TZID=Europe/London:20261027T180000" in text and "TRIGGER:-PT30M" in text

    other = logged_in.post("/api/calendar/calendars", json={"name": "Kopia"}).json()
    result = logged_in.post(f"/api/calendar/calendars/{other['id']}/import", json={"ics": text}).json()
    assert result == {"events": 1, "skipped": 0, "errors": []}
    original = [e["start"] for e in view(logged_in, "2026-10-01", "2027-01-31", calendars=str(cal))["events"]]
    copied = view(logged_in, "2026-10-01", "2027-01-31", calendars=str(other["id"]))["events"]
    assert [e["start"] for e in copied] == original and len(original) == 5
    imported = logged_in.get(f"/api/calendar/events/{copied[0]['id']}").json()
    assert imported["reminders"] == [{"minutes": 30}, {"minutes": 1440}] and imported["attendees"][0]["email"] == "anna@example.com"
    assert imported["privacy"] == "private" and imported["overrides"] == ["2026-10-27T18:00:00"]
    # Ponowny import tego samego pliku aktualizuje, a nie dubluje.
    logged_in.post(f"/api/calendar/calendars/{other['id']}/import", json={"ics": text})
    assert len(view(logged_in, "2026-10-01", "2027-01-31", calendars=str(other["id"]))["events"]) == 5


def test_outlook_and_utc_import(logged_in):
    cal = default_calendar(logged_in)
    assert logged_in.post(f"/api/calendar/calendars/{cal}/import", json={"ics": OUTLOOK}).json()["events"] == 2
    events = view(logged_in, "2026-10-20", "2026-10-22")["events"]
    training, webinar = events
    assert training["start"] == "2026-10-20T15:00:00+01:00" and training["busy"] == "oof" and training["reminders"] == [{"minutes": 15}]
    assert webinar["start"] == "2026-10-21T18:00:00+01:00"  # 17:00 UTC pokazane w czasie Londynu
    detail = logged_in.get(f"/api/calendar/events/{training['id']}").json()
    assert detail["attendees"][0]["optional"] is True and detail["extra"] == {"X-MOZ-GENERATION": "3"}
    assert "X-MOZ-GENERATION:3" in logged_in.get(f"/api/calendar/calendars/{cal}/export.ics").text
    bad = logged_in.post(f"/api/calendar/calendars/{cal}/import", json={"ics": "to nie jest kalendarz"})
    assert bad.status_code == 422


def test_share_link_hides_private_details(logged_in, client):
    cal = default_calendar(logged_in)
    add(logged_in, summary="Wizyta u lekarza", start="2026-10-20T15:00:00", privacy="private", location="Szpital")
    add(logged_in, summary="Kino", start="2026-10-21T19:00:00")
    path = logged_in.post(f"/api/calendar/calendars/{cal}/share").json()["path"]
    feed = client.get(path)
    assert feed.status_code == 200 and "SUMMARY:Kino" in feed.text and "SUMMARY:Zajęty" in feed.text
    assert "Szpital" not in feed.text and "lekarza" not in feed.text
    logged_in.post(f"/api/calendar/calendars/{cal}/share", params={"enable": False})
    assert client.get(path).status_code == 404


def test_share_link_busy_only_mode(logged_in, client):
    cal = default_calendar(logged_in)
    add(logged_in, summary="Kino", start="2026-10-21T19:00:00", location="Odeon")
    path = logged_in.post(f"/api/calendar/calendars/{cal}/share").json()["path"]
    assert logged_in.patch(f"/api/calendar/calendars/{cal}", json={"share_mode": "busy"}).json()["share_mode"] == "busy"
    feed = client.get(path).text
    assert "SUMMARY:Zajęty" in feed and "Kino" not in feed and "Odeon" not in feed
    assert logged_in.patch(f"/api/calendar/calendars/{cal}", json={"share_mode": "wszystko"}).status_code == 422


def test_csv_export(logged_in):
    add(logged_in, summary="=HYPERLINK(\"x\")", start="2026-10-20T15:00:00", end="2026-10-20T16:30:00", location="Biuro, pokój 2")
    add(logged_in, summary="Urlop", start="2026-10-22", end="2026-10-24", all_day=True)
    response = logged_in.get("/api/calendar/export.csv", params={"start": "2026-10-19", "end": "2026-10-26"})
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/csv")
    assert response.text.startswith("\ufeffKalendarz,Tytuł,Początek,Koniec")
    rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))[1:]
    assert [r[1:5] for r in rows] == [
        ["'=HYPERLINK(\"x\")", "2026-10-20 15:00", "2026-10-20 16:30", "nie"],
        ["Urlop", "2026-10-22", "2026-10-23", "tak"],
    ]
    assert rows[0][5] == "Biuro, pokój 2"


def test_subscription_refresh_replaces_content(logged_in):
    feed = {"body": OUTLOOK}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "example.com" and request.url.scheme == "https"
        return httpx.Response(200, text=feed["body"])

    logged_in.app.state.http_transport = httpx.MockTransport(handler)
    sub = logged_in.post("/api/calendar/subscriptions", json={"url": "webcal://example.com/szkola.ics", "name": "Szkoła"}).json()
    assert sub["kind"] == "subscription" and sub["last_error"] is None
    assert sorted(summaries(logged_in, "2026-10-20", "2026-10-22")) == ["Szkolenie BHP", "Webinar"]
    feed["body"] = OUTLOOK.split("BEGIN:VEVENT\nUID:utc-1")[0] + "END:VCALENDAR\n"
    assert logged_in.post(f"/api/calendar/calendars/{sub['id']}/refresh").json() == {"ok": True, "events": 1, "skipped": 0}
    assert summaries(logged_in, "2026-10-20", "2026-10-22") == ["Szkolenie BHP"]
    assert not any("Subskrypcja" in h["summary"] for h in logged_in.get("/api/calendar/history").json())
    feed["body"] = "zepsute"
    assert logged_in.post(f"/api/calendar/calendars/{sub['id']}/refresh").json()["ok"] is False
    assert summaries(logged_in, "2026-10-20", "2026-10-22") == ["Szkolenie BHP"]  # błąd nie kasuje danych
    assert logged_in.post("/api/calendar/subscriptions", json={"url": "ftp://example.com/x.ics"}).status_code == 422


def test_event_reminders_go_to_ntfy(logged_in, fake_ntfy):
    now = datetime(2026, 10, 13, 12, 0, tzinfo=timezone.utc)
    add(logged_in, summary="Dentysta", start="2026-10-14T10:00:00", end="2026-10-14T10:30:00", reminders=[{"minutes": 30}, {"minutes": 1440}], location="Newark")
    enable(logged_in)
    sync(logged_in, now=now)
    sent = sorted((r["json"]["title"], r["json"].get("delay")) for r in fake_ntfy.take())
    at = lambda text: str(int(datetime.fromisoformat(text).timestamp()))  # noqa: E731
    # „24 h przed” wypadało 13.10 o 10:00, czyli już minęło, ale wizyta jest przed nami: idzie od razu (bez opóźnienia).
    assert sent == [("Za 24 h: Dentysta", None), ("Za 30 min: Dentysta", at("2026-10-14T09:30:00+01:00"))]
    assert logged_in.put("/api/settings", json={"notify.event_reminders": False}).status_code == 200
    result = sync(logged_in, now=now + timedelta(minutes=1))
    assert result["cancelled"] == 1
