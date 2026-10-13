"""Tydzień i miesiąc, luki kalendarza bez kont zewnętrznych, notatki spotkań i priorytety."""

from datetime import datetime, timedelta, timezone

from asystent.services.agenda import conflicts

from .test_shifts_api import setup_calendar
from .test_tasks import add, frozen  # noqa: F401


def test_conflicts_count_travel_and_leave():
    items = [{
        "id": 1,
        "recurrence_id": "",
        "all_day": False,
        "busy": "busy",
        "status": "confirmed",
        "summary": "Dentysta",
        "start": "2026-10-14T10:00:00+00:00",
        "end": "2026-10-14T11:00:00+00:00",
        "travel_minutes": 60,
    }]
    shift = [{"mine": True, "kind": "work", "name": "Dzień", "code": "D", "start": "2026-10-14T06:00:00+00:00", "end": "2026-10-14T09:30:00+00:00"}]
    found = conflicts(items, shift, [])
    assert found["1:"][0]["type"] == "shift"
    leave = [{"mine": True, "kind": "leave", "name": "Urlop", "code": "U", "date": "2026-10-15", "start": None, "end": None}]
    away = [{**items[0], "start": "2026-10-15T10:00:00+00:00", "end": "2026-10-15T11:00:00+00:00", "travel_minutes": 0}]
    assert conflicts(away, leave, [])["1:"][0]["type"] == "leave"


def test_period_report_week_month_and_pdf(logged_in, frozen):
    setup_calendar(logged_in)
    logged_in.post("/api/tasks/goals", json={"name": "Zdrowie", "key_results": [{"name": "Bieganie", "target": 10, "current": 1}]})
    done = add(logged_in, title="Kupić mleko", priority=2, due="2026-10-14")
    logged_in.post(f"/api/tasks/{done['id']}/complete")
    add(logged_in, title="Raport", priority=1, due="2026-10-16", urgent=True, important=True)
    logged_in.post("/api/calendar/events", json={
        "summary": "Przegląd",
        "start": "2026-10-14T18:00:00",
        "end": "2026-10-14T19:00:00",
        "attendees": [{"name": "Anna", "email": "anna@example.com"}],
    })
    week = logged_in.get("/api/tasks/period", params={"span": "week", "anchor": "2026-10-14"})
    assert week.status_code == 200, week.text
    body = week.json()
    assert (body["start"], body["end"], body["span"]) == ("2026-10-12", "2026-10-18", "week")
    assert body["tasks"]["completed"] >= 1
    assert body["shifts"]["worked_minutes"] > 0
    assert body["calendar"]["meetings"] == 1
    assert body["focus"][0]["title"] == "Raport"
    assert "overdue" not in body["suggestions"] or body["tasks"]["overdue"] >= 0
    month = logged_in.get("/api/tasks/period", params={"span": "month", "anchor": "2026-10-14"}).json()
    assert month["start"] == "2026-10-01" and month["end"] == "2026-10-31"
    assert month["goals"][0]["name"] == "Zdrowie"
    pdf = logged_in.get("/api/tasks/period.pdf", params={"span": "week", "anchor": "2026-10-14"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert b"2026-10-12" in pdf.content
    assert logged_in.get("/api/tasks/period", params={"span": "rok"}).status_code == 422


def test_priorities_suggestion_and_pin(logged_in, frozen):
    first = add(logged_in, title="Najważniejsze", priority=1, due="2026-10-14", urgent=True, important=True)
    later = add(logged_in, title="Kiedyś", priority=4, due="2026-11-01")
    suggestion = logged_in.get("/api/tasks/priorities", params={"day": "2026-10-14"}).json()
    assert suggestion["suggested"][0]["id"] == first["id"]
    pinned = logged_in.post("/api/tasks/priorities/pin", json={"day": "2026-10-14", "task_ids": [first["id"]]})
    assert pinned.status_code == 200, pinned.text
    assert logged_in.get(f"/api/tasks/{first['id']}").json()["top3"] == "2026-10-14"
    replaced = logged_in.post("/api/tasks/priorities/pin", json={"day": "2026-10-14", "task_ids": [later["id"]]})
    assert replaced.status_code == 200, replaced.text
    assert logged_in.get(f"/api/tasks/{first['id']}").json()["top3"] is None
    again = logged_in.get("/api/tasks/priorities", params={"day": "2026-10-14"}).json()
    assert [item["title"] for item in again["chosen"]] == ["Kiedyś"]


def test_calendar_tasks_travel_csv_and_meeting_notes(logged_in, frozen):
    calendar = logged_in.post("/api/calendar/calendars", json={"name": "Praca", "group_name": "Praca"}).json()
    assert calendar["group_name"] == "Praca"
    category = logged_in.post("/api/calendar/categories", json={"name": "Poza domem", "default_reminders": [15]}).json()
    assert category["default_reminders"] == [15]
    add(logged_in, title="Kupić mleko", due="2026-10-14T11:00:00")
    view = logged_in.get("/api/calendar/view", params={"start": "2026-10-14", "end": "2026-10-15"}).json()
    assert [task["title"] for task in view["tasks"]] == ["Kupić mleko"]
    start = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0, tzinfo=None)
    event = logged_in.post("/api/calendar/events", json={
        "calendar_id": calendar["id"],
        "category_id": category["id"],
        "summary": "Dentysta",
        "start": start.isoformat(),
        "end": (start + timedelta(hours=1)).isoformat(),
        "tz": "UTC",
        "travel_minutes": 40,
        "outdoor": True,
        "attendees": [{"name": "Anna", "email": "anna@example.com"}],
    })
    assert event.status_code == 200, event.text
    saved = event.json()
    assert saved["travel_minutes"] == 40 and saved["outdoor"] is True
    assert saved["reminders"] == [{"minutes": 15}]
    snoozed = logged_in.post(f"/api/calendar/events/{saved['id']}/snooze", json={"minutes": 10}).json()
    assert snoozed["extra"]["snooze"]["minutes"] == 10
    imported = logged_in.post(
        f"/api/calendar/calendars/{calendar['id']}/import.csv",
        json={"text": "Tytuł,Początek,Koniec,Cały dzień\nZebranie,2026-10-20 09:00,2026-10-20 10:00,nie\n"},
    ).json()
    assert imported["events"] == 1 and imported["errors"] == []
    logged_in.put(f"/api/calendar/events/{saved['id']}/meeting", json={
        "agenda": [{"title": "Plan", "minutes": 10}],
        "notes": "decyzja: zostajemy przy planie",
        "transcript": "zadanie: wysłać notatkę",
    })
    extracted = logged_in.post(f"/api/calendar/events/{saved['id']}/meeting/extract").json()
    assert {item["kind"] for item in extracted["decisions"]} == {"decision", "task"}
    for item in extracted["decisions"]:
        if item["kind"] == "task":
            item["accepted"] = True
    logged_in.put(f"/api/calendar/events/{saved['id']}/meeting", json={"decisions": extracted["decisions"]})
    accepted = logged_in.post(f"/api/calendar/events/{saved['id']}/meeting/accept").json()
    assert accepted["created_tasks"] == 1
    meeting = logged_in.get("/api/dashboard").json()["next_meeting"]
    assert meeting["title"] == "Dentysta"
    assert meeting["agenda"] == [{"title": "Plan", "minutes": 10}]
    assert meeting["notes"].startswith("decyzja")
    assert any(item["kind"] == "task" and item["task_id"] for item in meeting["decisions"])
