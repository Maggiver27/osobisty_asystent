import base64
import socket
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime

import pytest
import uvicorn

from asystent.app import create_app
from asystent.api.caldav import forget_cache

from .conftest import PASSWORD

D = "{DAV:}"
C = "{urn:ietf:params:xml:ns:caldav}"

PHONE_EVENT = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Apple Inc.//iOS 26.0//EN
BEGIN:VEVENT
UID:telefon-1@example.com
DTSTAMP:20261012T100000Z
DTSTART;TZID=Europe/London:20261015T180000
DTEND;TZID=Europe/London:20261015T190000
RRULE:FREQ=WEEKLY;COUNT=4
SUMMARY:Basen z telefonu
LOCATION:Newark Leisure Centre
X-APPLE-TRAVEL-ADVISORY-BEHAVIOR:AUTOMATIC
BEGIN:VALARM
ACTION:DISPLAY
TRIGGER:-PT45M
DESCRIPTION:Basen
END:VALARM
END:VEVENT
BEGIN:VEVENT
UID:telefon-1@example.com
DTSTAMP:20261012T100000Z
RECURRENCE-ID;TZID=Europe/London:20261022T180000
DTSTART;TZID=Europe/London:20261022T190000
DTEND;TZID=Europe/London:20261022T200000
SUMMARY:Basen później
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture
def phone(logged_in):
    """Klient „telefonu”: hasło aplikacji z panelu, zapytania jak DAVx⁵/iOS."""
    forget_cache()
    created = logged_in.post("/api/caldav/passwords", json={"name": "Telefon"}).json()
    token = base64.b64encode(f"{created['username']}:{created['password']}".encode()).decode()

    def call(method: str, path: str, body: str = "", **headers) -> object:
        return logged_in.request(method, path, content=body.encode(), headers={"Authorization": f"Basic {token}", **headers})

    call.password = created  # type: ignore[attr-defined]
    return call


def multistatus(response) -> ET.Element:
    assert response.status_code == 207, response.text
    return ET.fromstring(response.content)


def propfind(phone, path: str, props: str, depth: str = "0") -> ET.Element:
    body = f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:cs="http://calendarserver.org/ns/" xmlns:ical="http://apple.com/ns/ical/"><d:prop>{props}</d:prop></d:propfind>'
    return multistatus(phone("PROPFIND", path, body, Depth=depth, **{"Content-Type": "application/xml"}))


def hrefs(root: ET.Element) -> list[str]:
    return [r.findtext(f"{D}href") for r in root.iter(f"{D}response")]


def calendar_path(logged_in) -> str:
    return f"/dav/calendars/{logged_in.get('/api/calendar/calendars').json()[0]['id']}/"


def test_discovery_and_auth(logged_in, phone, client):
    assert client.get("/.well-known/caldav", follow_redirects=False).headers["location"] == "/dav/"
    assert "calendar-access" in client.options("/dav/").headers["dav"]
    anonymous = client.request("PROPFIND", "/dav/", headers={"Depth": "0"})
    assert anonymous.status_code == 401 and "Basic" in anonymous.headers["www-authenticate"]
    wrong = client.request("PROPFIND", "/dav/", headers={"Depth": "0", "Authorization": "Basic " + base64.b64encode(b"asystent:" + PASSWORD.encode()).decode()})
    assert wrong.status_code == 401  # hasło do panelu nie jest hasłem aplikacji

    root = propfind(phone, "/dav/", "<d:current-user-principal/>")
    assert root.find(f".//{D}current-user-principal/{D}href").text == "/dav/principal/"
    root = propfind(phone, "/dav/principal/", "<c:calendar-home-set/><d:displayname/>")
    assert root.find(f".//{C}calendar-home-set/{D}href").text == "/dav/calendars/"
    cal = calendar_path(logged_in)
    root = propfind(phone, "/dav/calendars/", "<d:resourcetype/><d:displayname/><cs:getctag/><d:sync-token/><ical:calendar-color/>", depth="1")
    assert hrefs(root) == ["/dav/calendars/", cal, "/dav/calendars/zadania-inbox/"]  # kalendarz + lista zadań
    calendar = root.findall(f"{D}response")[1]
    assert calendar.find(f".//{D}resourcetype/{C}calendar") is not None
    assert calendar.findtext(f".//{D}displayname") == "Mój kalendarz"

    # Odwołanie hasła działa od razu (także przy zapamiętanym logowaniu).
    logged_in.delete(f"/api/caldav/passwords/{phone.password['id']}")
    assert phone("PROPFIND", "/dav/", "", Depth="0").status_code == 401


def test_panel_event_is_visible_on_phone(logged_in, phone):
    cal = calendar_path(logged_in)
    event = logged_in.post("/api/calendar/events", json={"summary": "Dentysta", "start": "2026-10-20T15:00:00", "end": "2026-10-20T15:30:00", "reminders": [{"minutes": 30}]}).json()
    root = propfind(phone, cal, "<d:getetag/><d:getcontenttype/>", depth="1")
    href = hrefs(root)[1]
    assert href.startswith(cal) and href.endswith(".ics")
    item = phone("GET", href)
    assert item.status_code == 200 and "SUMMARY:Dentysta" in item.text and "TRIGGER:-PT30M" in item.text
    etag = item.headers["etag"]
    multiget = f'<c:calendar-multiget xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:getetag/><c:calendar-data/></d:prop><d:href>{href}</d:href><d:href>{cal}nie-ma.ics</d:href></c:calendar-multiget>'
    root = multistatus(phone("REPORT", cal, multiget, Depth="1"))
    responses = root.findall(f"{D}response")
    assert responses[0].findtext(f".//{D}getetag") == etag and "Dentysta" in responses[0].findtext(f".//{C}calendar-data")
    assert responses[1].findtext(f"{D}status") == "HTTP/1.1 404 Not Found"
    logged_in.patch(f"/api/calendar/events/{event['id']}", json={"summary": "Dentysta – kontrola"})
    assert phone("GET", href).headers["etag"] != etag


def test_phone_creates_updates_and_deletes(logged_in, phone):
    cal = calendar_path(logged_in)
    href = cal + "ABC-123.ics"
    created = phone("PUT", href, PHONE_EVENT, **{"If-None-Match": "*", "Content-Type": "text/calendar"})
    assert created.status_code == 201 and created.headers["etag"]
    occurrences = logged_in.get("/api/calendar/view", params={"start": "2026-10-14", "end": "2026-11-15"}).json()["events"]
    assert [(o["summary"], o["start"][:16]) for o in occurrences] == [
        ("Basen z telefonu", "2026-10-15T18:00"),
        ("Basen później", "2026-10-22T19:00"),
        ("Basen z telefonu", "2026-10-29T18:00"),
        ("Basen z telefonu", "2026-11-05T18:00"),
    ]
    detail = logged_in.get(f"/api/calendar/events/{occurrences[0]['id']}").json()
    assert detail["reminders"] == [{"minutes": 45}] and detail["extra"]["X-APPLE-TRAVEL-ADVISORY-BEHAVIOR"] == "AUTOMATIC"
    assert logged_in.get("/api/calendar/history").json()[0]["source"] == "telefon"
    # Ten sam zasób jeszcze raz z „If-None-Match: *” = konflikt; nieaktualny ETag = konflikt.
    assert phone("PUT", href, PHONE_EVENT, **{"If-None-Match": "*"}).status_code == 412
    assert phone("PUT", href, PHONE_EVENT, **{"If-Match": '"stary"'}).status_code == 412
    updated = phone("PUT", href, PHONE_EVENT.replace("SUMMARY:Basen z telefonu", "SUMMARY:Basen (zmienione)"), **{"If-Match": created.headers["etag"]})
    assert updated.status_code == 204 and updated.headers["etag"] != created.headers["etag"]
    assert phone("GET", href).text.count("BEGIN:VEVENT") == 2
    # Bez wyjątku w pliku = wyjątek usunięty (PUT zastępuje cały zasób).
    single = PHONE_EVENT.split("BEGIN:VEVENT\nUID:telefon-1@example.com\nDTSTAMP:20261012T100000Z\nRECURRENCE-ID")[0] + "END:VCALENDAR\n"
    phone("PUT", href, single)
    assert phone("GET", href).text.count("BEGIN:VEVENT") == 1
    assert phone("PUT", cal + "inne.ics", PHONE_EVENT).status_code == 409  # ten sam UID pod inną nazwą
    assert phone("PUT", cal + "zly.ics", "nie kalendarz").status_code == 400
    deleted = phone("DELETE", href)
    assert deleted.status_code == 204 and phone("GET", href).status_code == 404
    assert [t["summary"] for t in logged_in.get("/api/calendar/trash").json()] == ["Basen z telefonu"]  # ostatni PUT miał pierwotny tytuł


def test_sync_collection_reports_changes_and_removals(logged_in, phone):
    cal = calendar_path(logged_in)
    first = logged_in.post("/api/calendar/events", json={"summary": "Pierwsze", "start": "2026-10-20T15:00:00"}).json()

    def sync(token: str = "") -> tuple[list[tuple[str, str | None]], str]:
        body = f'<d:sync-collection xmlns:d="DAV:"><d:sync-token>{token}</d:sync-token><d:sync-level>1</d:sync-level><d:prop><d:getetag/></d:prop></d:sync-collection>'
        root = multistatus(phone("REPORT", cal, body))
        items = [(r.findtext(f"{D}href"), r.findtext(f"{D}status")) for r in root.findall(f"{D}response")]
        return items, root.findtext(f"{D}sync-token")

    items, token = sync()
    assert len(items) == 1 and items[0][1] is None
    assert sync(token)[0] == []
    second = logged_in.post("/api/calendar/events", json={"summary": "Drugie", "start": "2026-10-21T15:00:00"}).json()
    logged_in.delete(f"/api/calendar/events/{first['id']}")
    items, token2 = sync(token)
    assert sorted(status or "200" for _, status in items) == ["200", "HTTP/1.1 404 Not Found"]
    # Cofnięcie utworzenia kasuje wydarzenie na stałe: telefon dostaje informację z „nagrobka”.
    group = next(h for h in logged_in.get("/api/calendar/history").json() if h["summary"] == "Nowe wydarzenie: Drugie")
    logged_in.post(f"/api/calendar/history/{group['group_id']}/undo")
    items, _ = sync(token2)
    assert items == [(f"{cal}{second['uid'].replace('@', '_')}.ics", "HTTP/1.1 404 Not Found")]
    bad = phone("REPORT", cal, '<d:sync-collection xmlns:d="DAV:"><d:sync-token>http://osobisty-asystent/sync/999-0</d:sync-token><d:prop><d:getetag/></d:prop></d:sync-collection>')
    assert bad.status_code == 403 and b"valid-sync-token" in bad.content


def test_calendar_query_time_range_and_read_only_subscriptions(logged_in, phone):
    cal = calendar_path(logged_in)
    logged_in.post("/api/calendar/events", json={"summary": "Październik", "start": "2026-10-20T15:00:00"})
    logged_in.post("/api/calendar/events", json={"summary": "Co tydzień", "start": "2026-01-05T09:00:00", "rrule": "FREQ=WEEKLY"})
    logged_in.post("/api/calendar/events", json={"summary": "Grudzień", "start": "2026-12-20T15:00:00"})
    query = '<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:getetag/><c:calendar-data/></d:prop><c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="20261101T000000Z" end="20261231T000000Z"/></c:comp-filter></c:comp-filter></c:filter></c:calendar-query>'
    root = multistatus(phone("REPORT", cal, query, Depth="1"))
    found = sorted(r.findtext(f".//{C}calendar-data").split("SUMMARY:")[1].splitlines()[0] for r in root.findall(f"{D}response"))
    assert found == ["Co tydzień", "Grudzień"]
    sub = logged_in.post("/api/calendar/calendars", json={"name": "Tylko podgląd", "caldav": False}).json()
    assert phone("PROPFIND", f"/dav/calendars/{sub['id']}/", "", Depth="0").status_code == 404


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_real_caldav_client(config, fake_ntfy, logged_in):
    """Prawdziwy klient CalDAV (biblioteka caldav, jak aplikacje kalendarza) przeciwko działającemu serwerowi."""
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
            principal = client.principal()
            calendars = principal.calendars()
            assert [c.get_display_name() for c in calendars] == ["Mój kalendarz", "Skrzynka zadań"]
            calendar = calendars[0]
            calendar.save_event(PHONE_EVENT)
            events = calendar.search(start=datetime(2026, 10, 1), end=datetime(2026, 12, 1), event=True, expand=False)
            assert len(events) == 1 and "Basen z telefonu" in events[0].data
            # Pobranie po adresie (GET), nie po UID: wyszukiwanie po UID w bibliotece caldav filtruje po stronie
            # klienta od 1970-01-01 i na Windows kończy się OSError w datetime.astimezone() (błąd biblioteki).
            event = calendar.event_by_url(events[0].url)
            event.load()
            event.icalendar_component["summary"] = "Basen (z klienta)"
            event.save()
            fresh = calendar.event_by_url(events[0].url)
            fresh.load()
            assert "Basen (z klienta)" in fresh.data and "telefon-1@example.com" in fresh.data
            event.delete()
            assert calendar.search(start=datetime(2026, 10, 1), end=datetime(2026, 12, 1), event=True) == []
    finally:
        server.should_exit = True
        thread.join(timeout=10)
