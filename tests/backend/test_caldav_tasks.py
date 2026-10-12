import threading
import time
from datetime import datetime

import pytest
import uvicorn

from asystent.app import create_app
from asystent.services import tasks as T

from .test_caldav import D, _free_port, multistatus, phone, propfind  # noqa: F401 (fixture)
from .test_tasks import NOW

TASKS_ORG_TODO = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:+//IDN tasks.org//android-130500//EN
BEGIN:VTODO
UID:tasksorg-1
DTSTAMP:20261014T080000Z
SUMMARY:Kupić mleko
DESCRIPTION:2 litry
DUE;VALUE=DATE:20261015
PRIORITY:1
CATEGORIES:sklep,szybkie
STATUS:NEEDS-ACTION
X-APPLE-SORT-ORDER:12345
BEGIN:VALARM
ACTION:DISPLAY
TRIGGER;RELATED=END:-PT30M
DESCRIPTION:Kupić mleko
END:VALARM
END:VTODO
END:VCALENDAR
"""


@pytest.fixture
def frozen(monkeypatch):
    monkeypatch.setattr(T, "local_now", lambda db: NOW)


def sync(phone, path, token=""):
    body = f'<d:sync-collection xmlns:d="DAV:"><d:sync-token>{token}</d:sync-token><d:sync-level>1</d:sync-level><d:prop><d:getetag/></d:prop></d:sync-collection>'
    root = multistatus(phone("REPORT", path, body))
    return [(r.findtext(f"{D}href"), r.findtext(f"{D}status")) for r in root.findall(f"{D}response")], root.findtext(f"{D}sync-token")


def test_task_lists_on_phone(logged_in, phone, frozen):
    home = logged_in.post("/api/tasks/projects", json={"name": "Dom", "color": "#22c55e"}).json()
    root = propfind(phone, "/dav/calendars/", "<d:displayname/><c:supported-calendar-component-set/>", depth="1")
    names = {r.findtext(f"{D}href"): r.findtext(f".//{D}displayname") for r in root.iter(f"{D}response")}
    assert names["/dav/calendars/zadania-inbox/"] == "Skrzynka zadań"
    assert names[f"/dav/calendars/zadania-{home['id']}/"] == "Dom"
    comps = [c.get("name") for r in root.iter(f"{D}response") if r.findtext(f"{D}href") == "/dav/calendars/zadania-inbox/" for c in r.iter("{urn:ietf:params:xml:ns:caldav}comp")]
    assert comps == ["VTODO"]

    # zadanie z panelu jest w telefonie
    task = logged_in.post("/api/tasks", json={"title": "Naprawić kran", "project_id": home["id"], "due": "2026-10-16T18:00", "priority": 1, "labels": ["dom"], "energy": "low", "reminders": [{"minutes": 60}]}).json()
    path = f"/dav/calendars/zadania-{home['id']}/"
    items, token = sync(phone, path)
    assert len(items) == 1
    body = phone("GET", items[0][0]).text
    assert "SUMMARY:Naprawić kran" in body and "PRIORITY:1" in body and "CATEGORIES:dom" in body
    assert "DUE;TZID=Europe/London:20261016T180000" in body and "X-ASYSTENT-ENERGY:low" in body and "TRIGGER;RELATED=END:-PT1H" in body

    # zadanie z Tasks.org trafia do skrzynki, z nieznanym polem X-
    created = phone("PUT", "/dav/calendars/zadania-inbox/tasksorg-1.ics", TASKS_ORG_TODO, **{"If-None-Match": "*", "Content-Type": "text/calendar"})
    assert created.status_code == 201, created.text
    inbox = logged_in.get("/api/tasks", params={"view": "inbox"}).json()["tasks"]
    milk = next(t for t in inbox if t["title"] == "Kupić mleko")
    assert milk["due"] == "2026-10-15" and milk["priority"] == 1 and milk["labels"] == ["sklep", "szybkie"] and milk["reminders"] == [{"minutes": 30}]
    assert milk["notes"] == "2 litry"
    back = phone("GET", "/dav/calendars/zadania-inbox/tasksorg-1.ics").text
    assert "X-APPLE-SORT-ORDER:12345" in back

    # odhaczenie w telefonie
    etag = created.headers["etag"]
    done = phone("PUT", "/dav/calendars/zadania-inbox/tasksorg-1.ics", TASKS_ORG_TODO.replace("STATUS:NEEDS-ACTION", "STATUS:COMPLETED\nCOMPLETED:20261014T090000Z"), **{"If-Match": etag})
    assert done.status_code == 204, done.text
    assert logged_in.get(f"/api/tasks/{milk['id']}").json()["completed"]
    stale = phone("PUT", "/dav/calendars/zadania-inbox/tasksorg-1.ics", TASKS_ORG_TODO, **{"If-Match": etag})
    assert stale.status_code == 412

    # przeniesienie w panelu do innej listy: stara lista dostaje „usunięte”
    _, inbox_token = sync(phone, "/dav/calendars/zadania-inbox/")
    logged_in.patch(f"/api/tasks/{milk['id']}", json={"project_id": home["id"], "completed": False})
    items, _ = sync(phone, "/dav/calendars/zadania-inbox/", inbox_token)
    assert items == [("/dav/calendars/zadania-inbox/tasksorg-1.ics", "HTTP/1.1 404 Not Found")]
    assert [href for href, status in sync(phone, path, token)[0] if status is None] == [f"{path}tasksorg-1.ics"]

    # usunięcie w telefonie = kosz w panelu
    assert phone("DELETE", f"{path}tasksorg-1.ics").status_code == 204
    assert [t["title"] for t in logged_in.get("/api/tasks/trash").json()] == ["Kupić mleko"]


def test_recurring_task_completed_on_phone_moves_due(logged_in, phone, frozen):
    task = logged_in.post("/api/tasks", json={"title": "Śmieci", "due": "2026-10-14T19:00", "rrule": "FREQ=WEEKLY"}).json()
    path = "/dav/calendars/zadania-inbox/"
    href = sync(phone, path)[0][0][0]
    ics = phone("GET", href).text
    assert "RRULE:FREQ=WEEKLY" in ics and "DTSTART;TZID=Europe/London:20261014T190000" in ics
    completed = ics.replace("STATUS:NEEDS-ACTION", "STATUS:COMPLETED\r\nCOMPLETED:20261014T190500Z")
    assert phone("PUT", href, completed).status_code == 204
    after = logged_in.get(f"/api/tasks/{task['id']}").json()
    assert after["due"] == "2026-10-21T19:00:00" and not after["completed"]


def test_real_caldav_client_with_todos(config, fake_ntfy, logged_in, frozen):
    caldav = pytest.importorskip("caldav")
    password = logged_in.post("/api/caldav/passwords", json={"name": "Test"}).json()["password"]
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(config), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        with caldav.DAVClient(url=f"http://127.0.0.1:{port}/", username="asystent", password=password) as client:
            lists = [c for c in client.principal().calendars() if c.get_display_name() == "Skrzynka zadań"]
            assert len(lists) == 1
            inbox = lists[0]
            inbox.save_todo(summary="Z klienta", due=datetime(2026, 10, 20, 9, 0), priority=5)
            # sync-collection zamiast todos(): wyszukiwanie w bibliotece filtruje po stronie klienta od 1970-01-01,
            # co na Windows kończy się OSError (błąd biblioteki, nie serwera)
            objects = list(inbox.objects_by_sync_token(load_objects=True))
            assert len(objects) == 1 and "Z klienta" in objects[0].data
            todo = caldav.Todo(client=client, url=objects[0].url, data=objects[0].data, parent=inbox)
            todo.complete()
            again = list(inbox.objects_by_sync_token(load_objects=True))
            assert "STATUS:COMPLETED" in again[0].data
    finally:
        server.should_exit = True
        thread.join(timeout=10)
    done = logged_in.get("/api/tasks", params={"view": "done"}).json()["tasks"]
    assert [(t["title"], t["priority"]) for t in done] == [("Z klienta", 2)]
