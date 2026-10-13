"""Widok kalendarza: wydarzenia + warstwy (grafik, święta, sen po nocce), kolizje, wyszukiwanie, statystyki,
odliczanie i subskrypcje .ics."""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Calendar, Event, EventCategory, utcnow
from . import events, ical, settings, shifts
from .changes import Changes
from .recurrence import aware

WORK_KINDS = {"work", "on_call", "training"}
MAX_FEED_BYTES = 10 * 1024 * 1024


def _day_bounds(day: date, zone: ZoneInfo) -> tuple[datetime, datetime]:
    return aware(datetime.combine(day, time()), zone), aware(datetime.combine(day + timedelta(days=1), time()), zone)


def _as_instant(value: str, zone: ZoneInfo) -> datetime:
    """ISO z API (data albo data z godziną) → chwila."""
    if len(value) == 10:
        return aware(datetime.combine(date.fromisoformat(value), time()), zone)
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else aware(moment, zone)


def shift_layer(db: Session, holidays, start: datetime, end: datetime, zone: ZoneInfo) -> list[dict]:
    """Zmiany z grafików jako zablokowane bloki (moje) albo podgląd (innych osób)."""
    first, last = start.astimezone(zone).date() - timedelta(days=1), end.astimezone(zone).date()
    data = shifts.schedule(db, holidays, first, last)
    owners = {c.id: c.owner for c in shifts.calendars(db)}
    out = []
    for day in data["days"]:
        for item in day["shifts"]:
            if item["kind"] == "off" and item["source"] != "override":
                continue
            if item["start"] and not (_as_instant(item["start"], zone) < end and _as_instant(item["end"], zone) > start):
                continue
            if not item["start"] and not (date.fromisoformat(day["date"]) >= first + timedelta(days=1)):
                continue
            out.append({**item, "date": day["date"], "mine": owners.get(item["calendar_id"]) == "me"})
    return out


def sleep_layer(window: str, shift_items: list[dict], zone: ZoneInfo) -> list[dict]:
    """Okno snu po nocce (np. 08:00–15:00 w dniu, w którym kończy się nocka)."""
    if not window:
        return []
    begin, finish = (time.fromisoformat(v) for v in window.split("-"))
    out = []
    for item in shift_items:
        if not item["mine"] or item["kind"] not in WORK_KINDS or not item["start"]:
            continue
        shift_start, shift_end = (datetime.fromisoformat(item[k]).astimezone(zone) for k in ("start", "end"))
        if shift_end.date() == shift_start.date() or shift_end.time() > time(12, 0):
            continue  # to nie nocka
        sleep_start = max(shift_end, aware(datetime.combine(shift_end.date(), begin), zone))
        sleep_end = aware(datetime.combine(shift_end.date(), finish), zone)
        if sleep_end > sleep_start:
            out.append({"start": sleep_start.isoformat(), "end": sleep_end.isoformat(), "after": item["code"], "calendar_id": item["calendar_id"]})
    return out


def holiday_layer(holidays, start: datetime, end: datetime, zone: ZoneInfo, regions: list[str]) -> list[dict]:
    if not regions:
        return []
    found = holidays.between(start.astimezone(zone).date(), (end - timedelta(seconds=1)).astimezone(zone).date(), regions)
    return [h.as_dict() for h in found]


def _leave_bounds(item: dict, zone: ZoneInfo) -> tuple[str, str] | None:
    """Urlop i chorobowe blokują cały dzień, także gdy grafik nie ma godzin."""
    if item.get("start") and item.get("end"):
        return item["start"], item["end"]
    if not item.get("date"):
        return None
    start, end = _day_bounds(date.fromisoformat(item["date"]), zone)
    return start.isoformat(), end.isoformat()


def conflicts(items: list[dict], shift_items: list[dict], sleep: list[dict], zone: ZoneInfo | None = None) -> dict[str, list[dict]]:
    """Kolizje zajętych wydarzeń: z innymi wydarzeniami, zmianą, urlopem i snem po nocce.

    Dojazd (travel_minutes) wydłuża wydarzenie do tyłu, więc spóźnienie na zmianę też jest kolizją.
    Klucz: id:recurrence_id.
    """
    zone = zone or ZoneInfo("UTC")
    timed = [i for i in items if not i["all_day"] and i["busy"] != "free" and i["status"] != "cancelled"]
    blocks = []
    for item in timed:
        start = datetime.fromisoformat(item["start"]) - timedelta(minutes=int(item.get("travel_minutes") or 0))
        blocks.append({"type": "event", "key": f"{item['id']}:{item['recurrence_id']}", "title": item["summary"], "start": start.isoformat(), "end": item["end"]})
    blocks += [{"type": "shift", "key": None, "title": f"{s['name']} ({s['code']})", "start": s["start"], "end": s["end"]} for s in shift_items if s["mine"] and s["kind"] in WORK_KINDS and s["start"]]
    for item in shift_items:
        if not item["mine"] or item["kind"] not in {"leave", "sick"}:
            continue
        bounds = _leave_bounds(item, zone)
        if bounds is None:
            continue
        blocks.append({"type": "leave", "key": None, "title": item["name"], "start": bounds[0], "end": bounds[1]})
    blocks += [{"type": "sleep", "key": None, "title": "sen po nocce", "start": s["start"], "end": s["end"]} for s in sleep]
    parsed = sorted(((datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"]), b) for b in blocks), key=lambda x: x[0])
    result: dict[str, list[dict]] = defaultdict(list)
    active: list[tuple[datetime, datetime, dict]] = []
    for start, end, block in parsed:
        active = [a for a in active if a[1] > start]
        for other_start, other_end, other in active:
            if block["type"] != "event" and other["type"] != "event":
                continue  # zmiana vs sen to nie kolizja wydarzenia
            for a, b in ((block, other), (other, block)):
                if a["type"] == "event":
                    result[a["key"]].append({"type": b["type"], "title": b["title"], "start": b["start"], "end": b["end"]})
        active.append((start, end, block))
    return dict(result)


def task_layer(db: Session, start: datetime, end: datetime, zone: ZoneInfo) -> list[dict]:
    """Zadania z terminem w zakresie — widoczne na siatce kalendarza (KAL-34)."""
    from . import tasks as T  # noqa: PLC0415

    first, last = start.astimezone(zone).date(), end.astimezone(zone).date()
    found = []
    for task in T.all_tasks(db):
        if not task.due or task.completed_at is not None or task.status in ("done", "cancelled"):
            continue
        day = T.due_day(task)
        if day is None or day < first or day >= last:
            continue
        found.append({
            "id": task.id,
            "title": task.title,
            "due": task.due,
            "priority": task.priority,
            "all_day": "T" not in task.due,
            "block_event_id": task.block_event_id,
            "project_id": task.project_id,
            "estimate_minutes": task.estimate_minutes,
        })
    found.sort(key=lambda t: (t["due"], t["priority"], t["id"]))
    return found


def view(db: Session, holidays, start: datetime, end: datetime, calendar_ids: list[int] | None = None, layers: bool = True) -> dict:
    """Wszystko, czego potrzebuje widok kalendarza w zakresie."""
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    cals = {c.id: c for c in events.calendars(db)}
    categories = {c.id: c for c in db.scalars(select(EventCategory))}
    occs = events.occurrences(db, start, end, calendar_ids)
    items = [events.occurrence_dict(o, cals, categories) for o in occs]
    shift_items = shift_layer(db, holidays, start, end, zone) if layers and settings.get(db, "calendar.show_shifts") else []
    sleep = sleep_layer(settings.get(db, "calendar.sleep_after_night"), shift_items, zone) if layers else []
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "events": items,
        "tasks": task_layer(db, start, end, zone),
        "shifts": shift_items,
        "sleep": sleep,
        "holidays": holiday_layer(holidays, start, end, zone, settings.get(db, "calendar.holidays")) if layers else [],
        "conflicts": conflicts(items, shift_items, sleep, zone),
    }


def search(db: Session, query: str, limit: int = 50) -> list[dict]:
    """Szukanie po tytule, opisie, miejscu i uczestnikach (bez rozróżniania wielkości liter, także polskich)."""
    needle = query.strip().casefold()
    if len(needle) < 2:
        return []
    now = utcnow()
    zones = {c.id: ZoneInfo(c.timezone) for c in events.calendars(db)}
    found = []
    for event in db.scalars(select(Event).where(Event.deleted_at.is_(None), Event.parent_id.is_(None))):
        haystack = " ".join([event.summary, event.description, event.location, *[a.get("name", "") + " " + a.get("email", "") for a in event.attendees or []]]).casefold()
        if needle not in haystack:
            continue
        upcoming = None
        if events.is_recurring(event):
            nxt = events.expand(event, now, now + timedelta(days=366), zones[event.calendar_id], set(), events._ShiftDays(db))
            upcoming = nxt[0].start.isoformat() if nxt else None
        found.append({"id": event.id, "calendar_id": event.calendar_id, "summary": event.summary, "location": event.location, "start": event.start_local, "end": event.end_local, "all_day": event.all_day, "recurring": events.is_recurring(event), "next": upcoming})
    found.sort(key=lambda e: e["next"] or e["start"], reverse=False)
    return found[:limit]


def stats(db: Session, start: datetime, end: datetime) -> dict:
    """Godziny wg kategorii, kalendarza i dnia tygodnia (tylko zajęte wydarzenia z godzinami)."""
    cals = {c.id: c for c in events.calendars(db)}
    categories = {c.id: c for c in db.scalars(select(EventCategory))}
    by_category: dict[int | None, int] = defaultdict(int)
    by_calendar: dict[int, int] = defaultdict(int)
    by_weekday = [0] * 7
    for occ in events.occurrences(db, start, end):
        if occ.event.all_day or occ.event.busy == "free":
            continue
        minutes = int((min(occ.end, end) - max(occ.start, start)).total_seconds() // 60)
        by_category[occ.event.category_id] += minutes
        by_calendar[occ.event.calendar_id] += minutes
        by_weekday[occ.start.weekday()] += minutes
    return {
        "total_minutes": sum(by_calendar.values()),
        "by_category": [
            {"id": cid, "name": categories[cid].name if cid in categories else None, "color": categories[cid].color if cid in categories else None, "minutes": m}
            for cid, m in sorted(by_category.items(), key=lambda x: -x[1])
        ],
        "by_calendar": [{"id": cid, "name": cals[cid].name, "color": cals[cid].color, "minutes": m} for cid, m in sorted(by_calendar.items(), key=lambda x: -x[1]) if cid in cals],
        "by_weekday": by_weekday,
    }


CSV_HEADER = ["Kalendarz", "Tytuł", "Początek", "Koniec", "Cały dzień", "Miejsce", "Kategoria", "Status", "Zajętość", "Opis", "Link"]


def _cell(value) -> str:
    """Excel nie wykona formuły z cudzego zaproszenia: komórki zaczynające się od =+-@ dostają apostrof."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def events_csv(db: Session, start: datetime, end: datetime, calendar_ids: list[int] | None = None) -> str:
    """Wystąpienia z zakresu jako CSV (UTF-8 z BOM, żeby Excel dobrze pokazał polskie litery)."""
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    cals = {c.id: c for c in events.calendars(db)}
    categories = {c.id: c for c in db.scalars(select(EventCategory))}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADER)
    for occ in events.occurrences(db, start, end, calendar_ids):
        event = occ.event
        if event.all_day:
            first, last = occ.start.isoformat(), (occ.end - timedelta(days=1)).isoformat()
        else:
            first, last = (moment.astimezone(zone).strftime("%Y-%m-%d %H:%M") for moment in (occ.start, occ.end))
        category = categories.get(event.category_id) if event.category_id else None
        writer.writerow([
            _cell(cals[event.calendar_id].name if event.calendar_id in cals else ""),
            _cell(event.summary),
            first,
            last,
            "tak" if event.all_day else "nie",
            _cell(event.location),
            _cell(category.name if category else ""),
            event.status,
            event.busy,
            _cell(event.description),
            _cell(event.url),
        ])
    return "\ufeff" + buffer.getvalue()


def import_events_csv(db: Session, text: str, calendar_id: int) -> dict:
    """Import wystąpień z CSV w tym samym układzie co eksport. Jeden wiersz = jedno wydarzenie."""
    calendar = events.get_calendar(db, calendar_id)
    if calendar.kind != "local":
        raise events.EventError("import CSV tylko do kalendarza lokalnego")
    sample = text.lstrip("\ufeff")
    if not sample.strip():
        return {"events": 0, "skipped": 0, "errors": []}
    reader = csv.DictReader(io.StringIO(sample))
    if reader.fieldnames is None:
        raise events.EventError("plik CSV nie ma nagłówka")
    names = {name.strip(): name for name in reader.fieldnames}
    required = "Tytuł" if "Tytuł" in names else "summary" if "summary" in names else None
    if required is None:
        raise events.EventError("CSV potrzebuje kolumny Tytuł")
    start_key = names.get("Początek") or names.get("start")
    end_key = names.get("Koniec") or names.get("end")
    if start_key is None:
        raise events.EventError("CSV potrzebuje kolumny Początek")
    categories = {c.name.casefold(): c.id for c in db.scalars(select(EventCategory))}
    created, skipped, errors = 0, 0, []
    for index, row in enumerate(reader, start=2):
        title = (row.get(names[required]) or "").strip().lstrip("'")
        if not title:
            skipped += 1
            continue
        raw_start = (row.get(start_key) or "").strip()
        raw_end = (row.get(end_key) or "").strip() if end_key else ""
        all_day = (row.get(names.get("Cały dzień", "")) or "").strip().casefold() in {"tak", "yes", "true", "1"}
        try:
            start = _csv_moment(raw_start, all_day)
            end = _csv_moment(raw_end, all_day) if raw_end else ""
            category_name = (row.get(names.get("Kategoria", "")) or "").strip().lstrip("'")
            data = {
                "calendar_id": calendar.id,
                "summary": title,
                "start": start,
                "end": end or None,
                "all_day": all_day,
                "location": (row.get(names.get("Miejsce", "")) or "").strip().lstrip("'"),
                "description": (row.get(names.get("Opis", "")) or "").strip().lstrip("'"),
                "url": (row.get(names.get("Link", "")) or "").strip().lstrip("'"),
                "tz": calendar.timezone,
            }
            status = (row.get(names.get("Status", "")) or "").strip()
            busy = (row.get(names.get("Zajętość", "")) or "").strip()
            if status in ("confirmed", "tentative", "cancelled"):
                data["status"] = status
            if busy in ("busy", "free", "oof"):
                data["busy"] = busy
            if category_name and category_name.casefold() in categories:
                data["category_id"] = categories[category_name.casefold()]
            events.create_event(db, {k: v for k, v in data.items() if v is not None})
            created += 1
        except (events.EventError, ValueError) as error:
            errors.append(f"wiersz {index}: {error}")
            if len(errors) >= 20:
                break
    return {"events": created, "skipped": skipped, "errors": errors}


def _csv_moment(value: str, all_day: bool) -> str:
    text = value.strip().lstrip("'")
    if not text:
        raise ValueError("brak daty")
    if all_day or len(text) == 10:
        return date.fromisoformat(text[:10]).isoformat()
    normalized = text.replace(" ", "T")
    parsed = datetime.fromisoformat(normalized)
    return parsed.strftime("%Y-%m-%dT%H:%M:%S")


MEETING_LINK = re.compile(r"https?://[^\s<>\"']*(meet\.google\.com|zoom\.us|teams\.microsoft\.com|teams\.live\.com)[^\s<>\"']*", re.IGNORECASE)
PLATFORMS = {"meet.google.com": "meet", "zoom.us": "zoom", "teams.microsoft.com": "teams", "teams.live.com": "teams"}
AGENDA_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+?)(?:\s*[(\[]?\s*(\d{1,3})\s*min\s*[)\]]?)?\s*$", re.IGNORECASE)


def _meeting_link(event: Event) -> tuple[str, str]:
    """Link do wideorozmowy z pola URL, miejsca, opisu albo linków wydarzenia → (adres, platforma)."""
    for text in (event.url, event.location, event.description, *[link.get("url", "") for link in event.links or []]):
        found = MEETING_LINK.search(text or "")
        if found:
            host = found.group(1).lower()
            return found.group(0).rstrip(".,;)"), PLATFORMS.get(host, "")
    return "", ""


def _agenda_points(description: str) -> tuple[list[dict], str]:
    """Punkty agendy z opisu („- Postępy (15 min)”, „1. Plan”) i reszta opisu."""
    points, rest = [], []
    for line in (description or "").splitlines():
        match = AGENDA_LINE.match(line)
        if match:
            points.append({"title": match.group(1).strip(), "minutes": int(match.group(2)) if match.group(2) else None})
        elif line.strip():
            rest.append(line.strip())
    return points[:20], " ".join(rest)[:500]


def next_meeting(db: Session, now: datetime | None = None, days: int = 7) -> dict | None:
    """Najbliższe (albo trwające) spotkanie: wydarzenie z uczestnikami albo linkiem Meet / Zoom / Teams."""
    now = now or utcnow()
    for occ in events.occurrences(db, now - timedelta(hours=12), now + timedelta(days=days)):
        event = occ.event
        if event.all_day or event.status == "cancelled" or occ.end <= now:
            continue
        url, platform = _meeting_link(event)
        people = [a.get("name") or a.get("email") or "" for a in event.attendees or [] if not a.get("organizer")]
        if not url and not people:
            continue
        points, description = _agenda_points(event.description)
        from . import meetings  # noqa: PLC0415

        note = meetings.for_event(db, event.id)
        if note is not None and note["agenda"]:
            points = note["agenda"]
        return {
            "id": event.id,
            "title": event.summary,
            "start": occ.start.isoformat(),
            "end": occ.end.isoformat(),
            "platform": platform,
            "join_url": url,
            "location": event.location,
            "participants": [p for p in people if p],
            "files": len(event.links or []),
            "description": description,
            "agenda": points,
            "notes": note["notes"] if note else "",
            "decisions": note["decisions"] if note else [],
        }
    return None


def countdowns(db: Session, now: datetime | None = None) -> list[dict]:
    """„Urlop za 12 dni”: najbliższe wystąpienia wydarzeń z włączonym odliczaniem."""
    now = now or utcnow()
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    out = []
    seen = set()
    for occ in events.occurrences(db, now, now + timedelta(days=366)):
        master_id = occ.event.parent_id or occ.event.id
        if not occ.event.countdown or master_id in seen:
            continue
        seen.add(master_id)
        start = occ.start if isinstance(occ.start, datetime) else aware(datetime.combine(occ.start, time()), zone)
        days = (start.astimezone(zone).date() - now.astimezone(zone).date()).days
        out.append({"id": occ.event.id, "summary": occ.event.summary, "start": start.isoformat(), "days": days, "all_day": occ.event.all_day})
    return out[:10]


# --- subskrypcje .ics ---------------------------------------------------------------------------------


class _Silent(Changes):
    """Odświeżanie subskrypcji nie zaśmieca historii (to dane z zewnątrz, nie Twoje zmiany)."""

    def _log(self, *args, **kwargs) -> None:
        return None


def subscription_url(url: str) -> str:
    url = url.strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[9:]
    if not url.lower().startswith(("http://", "https://")) or len(url) > 1000:
        raise events.EventError("adres subskrypcji: http(s):// albo webcal://")
    return url


def refresh_subscription(db: Session, calendar: Calendar, transport: httpx.BaseTransport | None = None) -> dict:
    """Pobiera kalendarz z adresu i zastępuje nim zawartość kalendarza-subskrypcji."""
    try:
        with httpx.Client(transport=transport, timeout=20, follow_redirects=True, headers={"User-Agent": "OsobistyAsystent/1.0"}) as client:
            response = client.get(calendar.source_url)
            response.raise_for_status()
            if len(response.content) > MAX_FEED_BYTES:
                raise ical.IcalError("plik subskrypcji jest za duży (> 10 MB)")
            groups = ical.parse(response.content, calendar.timezone)
    except (httpx.HTTPError, ical.IcalError) as error:
        calendar.last_error = str(error)[:500] or error.__class__.__name__
        calendar.last_refresh = utcnow()
        db.commit()
        return {"ok": False, "error": calendar.last_error}
    changes = _Silent(db, f"Subskrypcja {calendar.name}", "subscription")
    keep = set()
    errors = 0
    for group in groups:
        try:
            master = ical.upsert_group(db, calendar.id, group, changes)
            keep.add(master.id)
        except (events.EventError, ical.IcalError):
            errors += 1
    for event in db.scalars(select(Event).where(Event.calendar_id == calendar.id, Event.parent_id.is_(None), Event.id.not_in(keep or {0}))):
        events._tombstone(db, event)
        db.delete(event)
    calendar.last_refresh = utcnow()
    calendar.last_error = f"pominięto {errors} wydarzeń z błędami" if errors else None
    db.commit()
    return {"ok": True, "events": len(keep), "skipped": errors}


def create_subscription(db: Session, values: dict, transport: httpx.BaseTransport | None = None) -> Calendar:
    url = subscription_url(str(values.get("url") or ""))
    calendar = events.create_calendar(
        db,
        {
            "name": values.get("name") or url.rsplit("/", 1)[-1][:80] or "Subskrypcja",
            "color": values.get("color") or "#94a3b8",
            "timezone": values.get("timezone") or settings.get(db, "location.timezone"),
            "refresh_minutes": max(15, min(int(values.get("refresh_minutes") or 360), 7 * 24 * 60)),
        },
    )
    calendar.kind = "subscription"
    calendar.source_url = url
    calendar.caldav = False
    db.commit()
    refresh_subscription(db, calendar, transport)
    return calendar


def due_subscriptions(db: Session, now: datetime | None = None) -> list[Calendar]:
    now = now or utcnow()
    rows = db.scalars(select(Calendar).where(Calendar.kind == "subscription", Calendar.source_url.is_not(None)))
    return [c for c in rows if c.last_refresh is None or c.last_refresh + timedelta(minutes=c.refresh_minutes) <= now]

