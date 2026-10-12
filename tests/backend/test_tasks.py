from datetime import datetime, timezone

import pytest

from asystent.services import tasks as T

from .test_notify import enable, sync
from .test_shifts_api import setup_calendar

NOW = datetime(2026, 10, 14, 8, 0)  # środa; grafik 2D 2N 4O od 14.10: 14–15 D, 16–17 N, 18–21 wolne


@pytest.fixture
def frozen(monkeypatch):
    clock = {"now": NOW}
    monkeypatch.setattr(T, "local_now", lambda db: clock["now"])
    return clock


def add(client, **data) -> dict:
    response = client.post("/api/tasks", json=data)
    assert response.status_code == 200, response.text
    return response.json()


def project(client, name, **data) -> dict:
    response = client.post("/api/tasks/projects", json={"name": name, **data})
    assert response.status_code == 200, response.text
    return response.json()


def titles(client, **params) -> list[str]:
    response = client.get("/api/tasks", params=params)
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()["tasks"]]


def test_task_crud_views_and_counts(logged_in, frozen):
    home = project(logged_in, "Dom", color="#22c55e")
    add(logged_in, title="Zadzwonić do hydraulika", project_id=home["id"], due="2026-10-14", priority=1, labels=["@telefon"])
    add(logged_in, title="Zaległy rachunek", due="2026-10-10")
    add(logged_in, title="Przegląd auta", due="2026-10-20T10:00")
    add(logged_in, title="Pomysł na wakacje", status="someday")
    add(logged_in, title="Odpowiedź od Tomka", status="waiting", waiting_for="Tomek")
    later = add(logged_in, title="Zacznij od listopada", start_date="2026-11-01")
    assert later["labels"] == [] and later["priority"] == 4

    assert titles(logged_in, view="today") == ["Zaległy rachunek", "Zadzwonić do hydraulika"]
    assert titles(logged_in, view="upcoming") == ["Zadzwonić do hydraulika", "Przegląd auta"]
    assert titles(logged_in, view="overdue") == ["Zaległy rachunek"]
    assert titles(logged_in, view="someday") == ["Pomysł na wakacje"]
    assert "Zacznij od listopada" not in titles(logged_in, view="next")
    overview = logged_in.get("/api/tasks/overview").json()
    assert overview["counts"]["today"] == 2 and overview["counts"]["overdue"] == 1 and overview["counts"]["waiting"] == 1
    assert overview["labels"] == [{"name": "telefon", "count": 1}]
    dom = next(p for p in overview["projects"] if p["name"] == "Dom")
    assert (dom["done"], dom["total"]) == (0, 1)

    bad = logged_in.post("/api/tasks", json={"title": "", "priority": 1})
    assert bad.status_code == 422
    assert logged_in.post("/api/tasks", json={"title": "x", "priority": 7}).status_code == 422
    assert logged_in.post("/api/tasks", json={"title": "x", "nieznane": 1}).status_code == 422


def test_quick_add(logged_in, frozen):
    home = project(logged_in, "Dom")
    preview = logged_in.post("/api/tasks/quick", json={"text": "jutro 9 zadzwoń do Tomka p1 #Dom @telefon 15min energia:niska"}).json()
    task = preview["task"]
    assert task == {
        "priority": 1,
        "project_id": home["id"],
        "labels": ["telefon"],
        "energy": "low",
        "estimate_minutes": 15,
        "due": "2026-10-15T09:00:00",
        "title": "zadzwoń do Tomka",
    }
    created = logged_in.post("/api/tasks/quick", json={"text": "co 3 dni po ukończeniu podlać kwiaty {20.10}", "create": True}).json()["created"]
    assert created["rrule"] == "FREQ=DAILY;INTERVAL=3" and created["repeat_from"] == "done"
    assert created["deadline"] == "2026-10-20" and created["due"] == "2026-10-14"
    new = logged_in.post("/api/tasks/quick", json={"text": "kupić farbę #Remont", "create": True}).json()
    assert any("Remont" in p for p in new["problems"])
    assert any(p["name"] == "Remont" for p in logged_in.get("/api/tasks/overview").json()["projects"])


def test_recurring_completion_moves_due_and_can_be_undone(logged_in, frozen):
    weekly = add(logged_in, title="Wynieść śmieci", due="2026-10-14T19:00", rrule="FREQ=WEEKLY", checklist=["worki", "segregacja"])
    done = logged_in.post(f"/api/tasks/{weekly['id']}/complete").json()
    assert done["next_due"] == "2026-10-21T19:00:00"
    assert done["task"]["due"] == "2026-10-21T19:00:00" and not done["task"]["completed"]
    # przesunięcie jednego wystąpienia nie zmienia dnia serii
    logged_in.patch(f"/api/tasks/{weekly['id']}", json={"due": "2026-10-22T19:00"})
    assert logged_in.post(f"/api/tasks/{weekly['id']}/complete").json()["next_due"] == "2026-10-28T19:00:00"
    history = logged_in.get("/api/tasks/history").json()
    assert history[0]["summary"] == "Zrobione: Wynieść śmieci"
    assert logged_in.post(f"/api/tasks/history/{history[0]['group_id']}/undo").status_code == 200
    assert logged_in.get(f"/api/tasks/{weekly['id']}").json()["due"] == "2026-10-22T19:00:00"

    every_other = add(logged_in, title="Basen", due="2026-10-13", rrule="FREQ=WEEKLY;INTERVAL=2;BYDAY=TU")
    # zaległe zadanie cykliczne: następny termin nie wypada w przeszłości
    assert logged_in.post(f"/api/tasks/{every_other['id']}/complete").json()["next_due"] == "2026-10-27"
    limited = add(logged_in, title="Seria 2 razy", due="2026-10-14", rrule="FREQ=DAILY;COUNT=2")
    assert logged_in.post(f"/api/tasks/{limited['id']}/complete").json()["next_due"] == "2026-10-15"
    last = logged_in.post(f"/api/tasks/{limited['id']}/complete").json()
    assert last["next_due"] is None and last["task"]["completed"]

    skip = add(logged_in, title="Pominąć", due="2026-10-14", rrule="FREQ=DAILY")
    assert logged_in.post(f"/api/tasks/{skip['id']}/skip").json()["due"] == "2026-10-15"


def test_repeat_after_completion_and_by_rota(logged_in, frozen):
    plants = add(logged_in, title="Podlać", due="2026-10-10", rrule="FREQ=DAILY;INTERVAL=3", repeat_from="done")
    assert logged_in.post(f"/api/tasks/{plants['id']}/complete").json()["next_due"] == "2026-10-17"

    rota = setup_calendar(logged_in)
    gym = add(logged_in, title="Siłownia", due="2026-10-14T10:00", shift_rule={"calendar_id": rota["id"], "on": "off"})
    assert logged_in.post(f"/api/tasks/{gym['id']}/complete").json()["next_due"] == "2026-10-18T10:00:00"
    nap = logged_in.post("/api/tasks/quick", json={"text": "po nockach drzemka i zakupy", "create": True}).json()["created"]
    assert nap["shift_rule"]["on"] == "after" and nap["shift_rule"]["codes"] == ["N"]
    assert nap["due"] == "2026-10-18"  # pierwszy dzień po nockach, nie „dziś”
    assert logged_in.post(f"/api/tasks/{nap['id']}/complete").json()["next_due"] == "2026-10-26"
    off = logged_in.post("/api/tasks/quick", json={"text": "w każdy wolny dzień 10:00 siłownia", "create": True}).json()["created"]
    assert off["due"] == "2026-10-18T10:00:00"
    bad = logged_in.post("/api/tasks", json={"title": "x", "shift_rule": {"calendar_id": 999, "on": "off"}})
    assert bad.status_code == 422


def test_filter_language(logged_in, frozen):
    work = project(logged_in, "Praca")
    sub = project(logged_in, "Klient X", parent_id=work["id"])
    add(logged_in, title="Raport", project_id=sub["id"], due="2026-10-16", priority=1)
    add(logged_in, title="Telefon do banku", labels=["telefon"], due="2026-10-14", priority=1, energy="low")
    blocker = add(logged_in, title="Najpierw to", labels=["telefon"])
    after = add(logged_in, title="Potem to", labels=["telefon"])
    assert logged_in.post(f"/api/tasks/{after['id']}/dependencies", json={"depends_on_id": blocker["id"]}).status_code == 200

    assert titles(logged_in, query="dziś & p1") == ["Telefon do banku"]
    assert titles(logged_in, query="#Praca & 7 dni") == ["Raport"]
    assert titles(logged_in, query="@telefon & !zablokowane") == ["Telefon do banku", "Najpierw to"]
    assert titles(logged_in, query="(p1 | p2) & energia:niska") == ["Telefon do banku"]
    assert titles(logged_in, query='"banku"') == ["Telefon do banku"]
    assert titles(logged_in, query="zablokowane") == ["Potem to"]
    logged_in.post(f"/api/tasks/{blocker['id']}/complete")
    assert titles(logged_in, query="zablokowane") == []
    assert "Najpierw to" in titles(logged_in, query="zrobione")
    assert logged_in.get("/api/tasks", params={"query": "p1 & (dziś"}).status_code == 422
    saved = logged_in.post("/api/tasks/filters", json={"name": "Telefon", "query": "@telefon"}).json()
    assert saved["query"] == "@telefon"
    assert logged_in.post("/api/tasks/filters", json={"name": "Zły", "query": "p1 &"}).status_code == 422


def test_dependencies_subtasks_and_moving(logged_in, frozen):
    a = add(logged_in, title="A")
    b = add(logged_in, title="B")
    assert logged_in.post(f"/api/tasks/{b['id']}/dependencies", json={"depends_on_id": a["id"]}).status_code == 200
    cycle = logged_in.post(f"/api/tasks/{a['id']}/dependencies", json={"depends_on_id": b["id"]})
    assert cycle.status_code == 422 and "pętlę" in cycle.json()["detail"]
    detail = logged_in.get(f"/api/tasks/{b['id']}").json()
    assert detail["blocked"] and detail["dependencies"][0]["title"] == "A"

    parent = add(logged_in, title="Przeprowadzka")
    child = add(logged_in, title="Kartony", parent_id=parent["id"])
    add(logged_in, title="Wnuk", parent_id=child["id"])
    assert logged_in.patch(f"/api/tasks/{parent['id']}", json={"parent_id": child["id"]}).status_code == 422
    target = project(logged_in, "Dom")
    logged_in.patch(f"/api/tasks/{parent['id']}", json={"project_id": target["id"]})
    detail = logged_in.get(f"/api/tasks/{parent['id']}").json()
    assert detail["subtasks"][0]["project_id"] == target["id"] and detail["subtasks_total"] == 1
    logged_in.post(f"/api/tasks/{parent['id']}/complete")
    assert all(t["completed"] for t in logged_in.get(f"/api/tasks/{child['id']}").json()["subtasks"])


def test_trash_projects_and_restore(logged_in, frozen):
    p = project(logged_in, "Remont")
    task = add(logged_in, title="Kupić farbę", project_id=p["id"])
    assert logged_in.delete(f"/api/tasks/projects/{p['id']}").status_code == 200
    assert not any(x["id"] == p["id"] for x in logged_in.get("/api/tasks/overview").json()["projects"])
    trash = logged_in.get("/api/tasks/trash").json()
    assert {x["kind"] for x in trash} == {"project"}  # zadania projektu wracają razem z nim
    logged_in.post(f"/api/tasks/projects/{p['id']}/restore")
    assert titles(logged_in, project=p["id"]) == ["Kupić farbę"]
    logged_in.delete(f"/api/tasks/{task['id']}")
    assert [x["title"] for x in logged_in.get("/api/tasks/trash").json()] == ["Kupić farbę"]
    restored = logged_in.post(f"/api/tasks/trash/{task['id']}/restore").json()
    assert restored["deleted_at"] is None and restored["project_id"] == p["id"]


def test_timer_my_day_top3_bulk_and_postpone(logged_in, frozen):
    a = add(logged_in, title="A", due="2026-10-12")
    b = add(logged_in, title="B", due="2026-10-13T15:30")
    c = add(logged_in, title="C")
    d = add(logged_in, title="D")
    started = logged_in.post(f"/api/tasks/{a['id']}/timer/start", json={}).json()
    assert started["task_id"] == a["id"] and logged_in.get("/api/tasks/timer").json()["task_id"] == a["id"]
    logged_in.post(f"/api/tasks/{b['id']}/timer/start", json={"kind": "pomodoro"})  # zatrzymuje poprzedni
    assert logged_in.get("/api/tasks/timer").json()["task_id"] == b["id"]
    logged_in.post("/api/tasks/timer/stop")
    assert logged_in.get("/api/tasks/timer").json() is None
    logged_in.post(f"/api/tasks/{c['id']}/time", json={"minutes": 45})
    assert logged_in.get(f"/api/tasks/{c['id']}").json()["spent_minutes"] == 45

    for task in (a, b, c):
        assert logged_in.post(f"/api/tasks/{task['id']}/top3", json={"on": True}).status_code == 200
    assert logged_in.post(f"/api/tasks/{d['id']}/top3", json={"on": True}).status_code == 422
    assert sorted(titles(logged_in, view="my_day")) == ["A", "B", "C"]

    assert logged_in.post("/api/tasks/bulk", json={"ids": [c["id"], d["id"]], "data": {"priority": 2, "add_labels": ["szybkie"]}}).json() == {"updated": 2}
    assert titles(logged_in, query="@szybkie & p2") == ["C", "D"]
    assert logged_in.post("/api/tasks/postpone-overdue", json={}).json() == {"moved": 2}
    moved = logged_in.get(f"/api/tasks/{b['id']}").json()
    assert moved["due"] == "2026-10-14T15:30:00"


def test_automation_rules(logged_in, frozen):
    work = project(logged_in, "Praca")
    rule = logged_in.post(
        "/api/tasks/rules",
        json={"name": "Praca z deadline jest pilna", "trigger": "created", "query": "#Praca & deadline", "actions": [{"type": "set_priority", "value": 1}, {"type": "add_label", "value": "pilne"}]},
    )
    assert rule.status_code == 200, rule.text
    task = add(logged_in, title="Oferta", project_id=work["id"], deadline="2026-10-15")
    updated = logged_in.get(f"/api/tasks/{task['id']}").json()
    assert updated["priority"] == 1 and updated["labels"] == ["pilne"]
    logged_in.post(
        "/api/tasks/rules",
        json={"name": "Po ofercie follow-up", "trigger": "completed", "query": '"oferta"', "actions": [{"type": "create_task", "title": "Zadzwonić po ofercie", "days": 2}]},
    )
    logged_in.post(f"/api/tasks/{task['id']}/complete")
    follow = [t for t in logged_in.get("/api/tasks", params={"view": "all"}).json()["tasks"] if t["title"] == "Zadzwonić po ofercie"]
    assert follow and follow[0]["due"] == "2026-10-16" and follow[0]["project_id"] == work["id"]
    assert logged_in.post("/api/tasks/rules", json={"name": "zła", "trigger": "daily", "query": "p1 &", "actions": [{"type": "my_day"}]}).status_code == 422


def test_task_reminders_wait_until_shift_ends(logged_in, fake_ntfy, frozen):
    setup_calendar(logged_in)  # 14.10 dniówka 06:00–18:00
    enable(logged_in)
    add(logged_in, title="Zadzwonić do dentysty", due="2026-10-14T12:00", reminders=[{"minutes": 30}])
    add(logged_in, title="Zapłacić rachunek", due="2026-10-15", reminders=[{"minutes": 0}], priority=1)
    sync(logged_in, now=datetime(2026, 10, 14, 7, 0, tzinfo=timezone.utc))
    tasks = {r["json"]["title"]: r["json"] for r in fake_ntfy.take() if r["json"] and "dentysty" in r["json"]["title"] or r["json"] and "rachunek" in r["json"]["title"]}
    assert set(tasks) == {"Za 30 min: Zadzwonić do dentysty", "Zadanie: Zapłacić rachunek"}
    # 11:30 wypada w czasie dniówki (06:00–18:00 czasu londyńskiego) – wiadomość czeka do 18:00 BST = 17:00 UTC
    assert tasks["Za 30 min: Zadzwonić do dentysty"]["delay"] == str(int(datetime(2026, 10, 14, 17, 0, tzinfo=timezone.utc).timestamp()))
