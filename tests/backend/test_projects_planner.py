import json
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from asystent.services import planner

from .test_shifts_api import setup_calendar
from .test_tasks import add, frozen, project, titles  # noqa: F401 (fixture)

LONDON = ZoneInfo("Europe/London")


def test_gantt_critical_path_and_baseline(logged_in, frozen):
    p = project(logged_in, "Remont", start_date="2026-10-14", due_date="2026-10-17")
    a = add(logged_in, title="Kucie", project_id=p["id"], start_date="2026-10-14", due="2026-10-16")
    b = add(logged_in, title="Tynki", project_id=p["id"], estimate_minutes=720)
    c = add(logged_in, title="Zakupy", project_id=p["id"], start_date="2026-10-14", due="2026-10-15")
    d = add(logged_in, title="Odbiór", project_id=p["id"], milestone=True)
    logged_in.post(f"/api/tasks/{b['id']}/dependencies", json={"depends_on_id": a["id"]})
    logged_in.post(f"/api/tasks/{d['id']}/dependencies", json={"depends_on_id": c["id"], "lag_days": 1})
    plan = logged_in.get(f"/api/tasks/projects/{p['id']}/schedule").json()
    items = {x["title"]: x for x in plan["items"]}
    assert (items["Tynki"]["start"], items["Tynki"]["end"]) == ("2026-10-17", "2026-10-18")
    assert items["Odbiór"]["start"] == "2026-10-17" and items["Odbiór"]["milestone"]
    assert plan["forecast_end"] == "2026-10-18" and plan["delay_days"] == 1
    assert [items[t]["critical"] for t in ("Kucie", "Tynki", "Zakupy")] == [True, True, False]
    assert items["Zakupy"]["slack_days"] == 1  # może skończyć się dzień później i odbiór (1 dzień przerwy) nadal zdąży

    assert logged_in.post(f"/api/tasks/projects/{p['id']}/baseline").json() == {"tasks": 4}
    logged_in.patch(f"/api/tasks/{a['id']}", json={"due": "2026-10-18"})
    items = {x["title"]: x for x in logged_in.get(f"/api/tasks/projects/{p['id']}/schedule").json()["items"]}
    assert items["Tynki"]["baseline_due"] == "2026-10-18" and items["Tynki"]["baseline_delay_days"] == 2

    logged_in.post(f"/api/tasks/projects/{p['id']}/notes", json={"kind": "risk", "title": "Brak ekipy", "level": "high"})
    logged_in.post(f"/api/tasks/{c['id']}/complete")
    report = logged_in.get(f"/api/tasks/projects/{p['id']}/report").json()
    assert report["total"] == 4 and report["done"] == 1 and report["progress"] == 0.25
    assert report["risks"][0]["title"] == "Brak ekipy" and len(report["burndown"]) == 8
    assert report["critical_path"] == ["Kucie", "Tynki"]


def test_project_template_shifts_dates(logged_in, frozen):
    p = project(logged_in, "Przeprowadzka", start_date="2026-10-14")
    logged_in.post(f"/api/tasks/projects/{p['id']}/sections", json={"name": "Przed"})
    first = add(logged_in, title="Kartony", project_id=p["id"], due="2026-10-15T10:00")
    second = add(logged_in, title="Transport", project_id=p["id"], due="2026-10-20")
    logged_in.post(f"/api/tasks/{second['id']}/dependencies", json={"depends_on_id": first["id"]})
    template = logged_in.post(f"/api/tasks/projects/{p['id']}/template", json={"name": "Przeprowadzka"}).json()
    created = logged_in.post(f"/api/tasks/templates/{template['id']}/use", json={"start": "2026-12-01", "name": "Przeprowadzka 2"}).json()
    assert created["tasks"] == 2
    tasks = logged_in.get("/api/tasks", params={"project": created["project_id"]}).json()["tasks"]
    assert sorted((t["title"], t["due"]) for t in tasks) == [("Kartony", "2026-12-02T10:00:00"), ("Transport", "2026-12-07")]
    assert any(t["blocked"] for t in tasks)
    single = logged_in.post("/api/tasks/templates", json={"name": "Siłownia", "data": {"title": "Siłownia", "estimate_minutes": 90, "labels": ["zdrowie"], "due_offset": 1}}).json()
    made = logged_in.post(f"/api/tasks/templates/{single['id']}/use", json={}).json()
    task = logged_in.get(f"/api/tasks/{made['task_id']}").json()
    assert task["due"] == "2026-10-15" and task["estimate_minutes"] == 90


def test_goals_habits_review_and_stats(logged_in, frozen):
    goal = logged_in.post("/api/tasks/goals", json={"name": "Zdrowie Q4", "period": "2026-Q4", "key_results": [{"name": "Siłownia", "target": 24, "current": 6}]}).json()
    p = project(logged_in, "Bieganie", goal_id=goal["id"])
    t1 = add(logged_in, title="Kupić buty", project_id=p["id"])
    add(logged_in, title="Plan treningów", project_id=p["id"])
    logged_in.post(f"/api/tasks/{t1['id']}/complete")
    goals = logged_in.get("/api/tasks/goals").json()
    assert goals[0]["progress"] == 0.375 and goals[0]["projects"] == [{"id": p["id"], "name": "Bieganie"}]

    habit = logged_in.post("/api/tasks/habits", json={"name": "Siłownia", "target": 2, "period": "week", "minutes": 90, "when": "off_days"}).json()
    logged_in.post(f"/api/tasks/habits/{habit['id']}/log", json={"day": "2026-10-12"})
    stats = logged_in.post(f"/api/tasks/habits/{habit['id']}/log", json={"day": "2026-10-14"}).json()
    assert stats["done"] == 2 and stats["streak"] == 1 and stats["days"][-1] == {"day": "2026-10-14", "count": 1}
    assert logged_in.post("/api/tasks/habits", json={"name": "x", "target": 0}).status_code == 422

    stalled = project(logged_in, "Zapomniany")
    add(logged_in, title="Czeka na odpowiedź", project_id=stalled["id"], status="waiting")
    add(logged_in, title="Do skrzynki")
    review = {s["id"]: s for s in logged_in.get("/api/tasks/review").json()["steps"]}
    assert [i["title"] for i in review["stalled_projects"]["items"]] == ["Zapomniany"]
    assert [i["title"] for i in review["inbox"]["items"]] == ["Do skrzynki"]
    assert [i["title"] for i in review["waiting"]["items"]] == ["Czeka na odpowiedź"]
    summary = logged_in.get("/api/tasks/stats", params={"days": 7}).json()
    assert summary["completed"] == 1 and summary["open"] == 3


def test_planner_respects_rota_sleep_and_energy(logged_in, frozen):
    setup_calendar(logged_in)  # 14–15 D 06–18, 16–17 N 18–06, 18–21 wolne
    report = add(logged_in, title="Raport", estimate_minutes=120, due="2026-10-18", energy="high", priority=1)
    mail = add(logged_in, title="Mail do szkoły", estimate_minutes=30, due="2026-10-14")
    logged_in.post("/api/tasks/habits", json={"name": "Siłownia", "target": 2, "period": "week", "minutes": 90, "when": "off_days", "preferred_time": "10:00"})
    app = logged_in.app
    with app.state.db.session() as db:
        result = planner.plan(db, datetime(2026, 10, 14).date(), 7, now=datetime(2026, 10, 14, 8, 0, tzinfo=LONDON))
    by_title = {p["title"]: p for p in result["proposals"] if p["kind"] == "task"}
    assert by_title["Mail do szkoły"]["start"].startswith("2026-10-14T18:00")
    # Raport (wymaga pełnej energii, 2 h) nie trafia na zmianę, sen po nocce ani dzień po nockach
    assert by_title["Raport"]["start"].startswith("2026-10-19T08:00")
    assert any(w["type"] == "deadline_risk" and w["task_id"] == report["id"] for w in result["warnings"])
    gym = [p for p in result["proposals"] if p["kind"] == "habit"]
    assert len(gym) == 2 and all(p["start"][:10] in ("2026-10-18", "2026-10-19", "2026-10-20") for p in gym)
    assert any(p["start"].startswith("2026-10-19T10:00") for p in gym)
    for p in result["proposals"]:
        start = datetime.fromisoformat(p["start"])
        assert not (start.date().isoformat() in ("2026-10-14", "2026-10-15") and 6 <= start.hour < 18)  # nigdy na dniówce

    applied = logged_in.post("/api/planner/apply", json={"proposals": [by_title["Mail do szkoły"]]}).json()
    assert len(applied["events"]) == 1
    assert logged_in.get(f"/api/tasks/{mail['id']}").json()["block_event_id"] == applied["events"][0]
    event = logged_in.get(f"/api/calendar/events/{applied['events'][0]}").json()
    assert event["summary"] == "Mail do szkoły" and event["extra"]["X-ASYSTENT-TASK"] == str(mail["id"])
    with app.state.db.session() as db:
        again = planner.plan(db, datetime(2026, 10, 14).date(), 7, include_habits=False, now=datetime(2026, 10, 14, 8, 0, tzinfo=LONDON))
    assert "Mail do szkoły" not in {p["title"] for p in again["proposals"]}
    day = logged_in.get("/api/planner/day", params={"day": "2026-10-17"}).json()
    assert day["working"] and day["after_night"]


def test_import_export_and_todoist(logged_in, frozen):
    p = project(logged_in, "Dom")
    add(logged_in, title="Odkurzyć", project_id=p["id"], due="2026-10-15", labels=["sprzątanie"], priority=2)
    exported = logged_in.get("/api/tasks/export.json").json()
    assert exported["format"] == "osobisty-asystent/zadania" and exported["tasks"][0]["title"] == "Odkurzyć"
    assert logged_in.post("/api/tasks/import.json", json=exported).json()["skipped"] == 1

    csv_text = logged_in.get("/api/tasks/export.csv").text
    assert csv_text.startswith("﻿title,project")
    imported = logged_in.post("/api/tasks/import.csv", json={"text": "tytuł,projekt,termin,priorytet,etykiety\nKupić żarówki,Zakupy,2026-10-16,1,sklep;szybkie\nZ datą słowną,,jutro,,\n"}).json()
    assert imported == {"tasks": 2}
    bulbs = next(t for t in logged_in.get("/api/tasks", params={"view": "all"}).json()["tasks"] if t["title"] == "Kupić żarówki")
    assert bulbs["priority"] == 1 and bulbs["labels"] == ["sklep", "szybkie"]
    assert "Z datą słowną" in titles(logged_in, view="upcoming")
    assert "- [ ] Odkurzyć (📅 2026-10-15, P2, #sprzątanie)" in logged_in.get("/api/tasks/export.md", params={"project": p["id"]}).text
    ics = logged_in.get("/api/tasks/export.ics", params={"project": p["id"]}).text
    assert "BEGIN:VTODO" in ics and "SUMMARY:Odkurzyć" in ics
    assert logged_in.post("/api/tasks/import.ics", json={"text": ics}).json() == {"tasks": 0, "skipped": 1}

    def todoist(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer tok"
        path = request.url.path.rsplit("/", 1)[-1]
        data = {
            "projects": {"results": [{"id": "p0", "name": "Inbox", "inbox_project": True}, {"id": "p1", "name": "Praca"}], "next_cursor": None},
            "sections": {"results": [{"id": "s1", "project_id": "p1", "name": "Pilne"}], "next_cursor": None},
            "tasks": {
                "results": [
                    {"id": "t2", "content": "Podzadanie", "project_id": "p1", "parent_id": "t1", "priority": 1, "labels": []},
                    {"id": "t1", "content": "Raport", "description": "Q4", "project_id": "p1", "section_id": "s1", "priority": 4, "labels": ["biuro"], "due": {"date": "2026-10-20", "is_recurring": False}, "duration": {"amount": 45, "unit": "minute"}},
                    {"id": "t3", "content": "Codziennie", "project_id": "p0", "priority": 2, "labels": [], "due": {"date": "2026-10-14", "is_recurring": True, "string": "every day"}},
                ],
                "next_cursor": None,
            },
        }
        return httpx.Response(200, text=json.dumps(data[path]))

    logged_in.app.state.http_transport = httpx.MockTransport(todoist)
    result = logged_in.post("/api/tasks/import/todoist", json={"token": "tok"}).json()
    assert result == {"projects": 1, "sections": 1, "tasks": 3, "skipped": 0}
    all_tasks = {t["title"]: t for t in logged_in.get("/api/tasks", params={"view": "all"}).json()["tasks"]}
    assert all_tasks["Raport"]["priority"] == 1 and all_tasks["Raport"]["estimate_minutes"] == 45 and all_tasks["Raport"]["labels"] == ["biuro"]
    assert all_tasks["Codziennie"]["rrule"] == "FREQ=DAILY" and all_tasks["Codziennie"]["project_id"] is None
    detail = logged_in.get(f"/api/tasks/{all_tasks['Raport']['id']}").json()
    assert [s["title"] for s in detail["subtasks"]] == ["Podzadanie"]
    assert logged_in.post("/api/tasks/import/todoist", json={"token": "tok"}).json()["skipped"] == 3

    todoist_csv = "TYPE,CONTENT,DESCRIPTION,PRIORITY,INDENT,AUTHOR,RESPONSIBLE,DATE,DATE_LANG,TIMEZONE\nsection,Sklep,,,,,,,,\ntask,Mleko @szybkie,,4,1,,,jutro,pl,\ntask,Chude,,1,2,,,,,\n"
    assert logged_in.post("/api/tasks/import/todoist", json={"csv": todoist_csv, "project": "Zakupy CSV"}).json()["tasks"] == 2
