"""Powiadomienia na telefon przez ntfy.

Alarmy przed zmianą, „Jutro: …” i przypomnienia z notatek dnia są wysyłane do ntfy z wyprzedzeniem
(opóźnione dostarczenie, do 3 dni), więc docierają także wtedy, gdy komputer w domu jest wyłączony.
Każde powiadomienie ma stały identyfikator (sequence ID w ntfy): zmiana grafiku podmienia zaplanowaną
wiadomość, a usunięta zmiana ją odwołuje.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
import string
import threading
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from shift_planner import Kind
from shift_planner.rotation import localize

from ..models import DayNote, ScheduledNotification, Task, utcnow
from . import events, settings, shifts

log = logging.getLogger(__name__)

# ntfy.sh przyjmuje opóźnienie od 10 s do 3 dni; zostawiamy zapas z obu stron.
HORIZON = timedelta(days=3) - timedelta(minutes=10)
MIN_DELAY = timedelta(seconds=30)
KEEP_HISTORY = timedelta(days=14)
TIMED_WORK = (Kind.WORK, Kind.TRAINING, Kind.ON_CALL)

TEXTS = {
    "pl": {
        "alarm": "{lead}: {name} {hours}",
        "lead_min": "Za {m} min",
        "lead_h": "Za {h} h",
        "lead_hm": "Za {h} h {m} min",
        "now": "Teraz",
        "tomorrow": "Jutro: {what}",
        "tomorrow_off": "Jutro wolne",
        "holiday": "Święto: {name}",
        "note": "Notatka: {text}",
        "note_title": "Przypomnienie: {day}",
        "test_title": "Osobisty asystent",
        "test_body": "Powiadomienia działają.",
        "event": "{lead}: {summary}",
        "event_all_day": "{lead}: {summary} (cały dzień)",
        "task": "{lead}: {title}",
        "task_now": "Zadanie: {title}",
    },
    "en": {
        "alarm": "{lead}: {name} {hours}",
        "lead_min": "In {m} min",
        "lead_h": "In {h} h",
        "lead_hm": "In {h} h {m} min",
        "now": "Now",
        "tomorrow": "Tomorrow: {what}",
        "tomorrow_off": "Tomorrow off",
        "holiday": "Holiday: {name}",
        "note": "Note: {text}",
        "note_title": "Reminder: {day}",
        "test_title": "Personal assistant",
        "test_body": "Notifications work.",
        "event": "{lead}: {summary}",
        "event_all_day": "{lead}: {summary} (all day)",
        "task": "{lead}: {title}",
        "task_now": "Task: {title}",
    },
}


class NotifyError(RuntimeError):
    pass


@dataclass(frozen=True)
class NotifyConfig:
    server: str
    topic: str
    token: str
    shift_alarms: bool
    tomorrow: bool
    tomorrow_time: time
    tomorrow_off_days: bool
    note_reminders: bool
    event_reminders: bool
    task_reminders: bool
    task_default_time: time
    quiet_on_shift: bool
    sleep_after_night: str
    timezone: str
    language: str

    @property
    def channel(self) -> str:
        return f"{self.server}|{self.topic}" if self.topic else ""

    @classmethod
    def load(cls, db: Session) -> NotifyConfig:
        get = lambda key: settings.get(db, key)  # noqa: E731
        hour, minute = (int(x) for x in str(get("notify.tomorrow_time")).split(":"))
        task_hour, task_minute = (int(x) for x in str(get("tasks.default_time")).split(":"))
        return cls(
            server=str(get("notify.ntfy_server")),
            topic=str(get("notify.ntfy_topic")),
            token=str(get("notify.ntfy_token")),
            shift_alarms=bool(get("notify.shift_alarms")),
            tomorrow=bool(get("notify.tomorrow")),
            tomorrow_time=time(hour, minute),
            tomorrow_off_days=bool(get("notify.tomorrow_off_days")),
            note_reminders=bool(get("notify.note_reminders")),
            event_reminders=bool(get("notify.event_reminders")),
            task_reminders=bool(get("notify.task_reminders")),
            task_default_time=time(task_hour, task_minute),
            quiet_on_shift=bool(get("tasks.quiet_on_shift")),
            sleep_after_night=str(get("calendar.sleep_after_night")),
            timezone=str(get("location.timezone")),
            language=str(get("ui.language")),
        )


@dataclass(frozen=True)
class Planned:
    key: str
    kind: str
    fire_at: datetime
    deadline: datetime
    title: str
    body: str
    tags: tuple[str, ...] = ()
    priority: int = 3


def sequence_id(key: str) -> str:
    """Identyfikator wiadomości w ntfy: [-_A-Za-z0-9]{1,64}, stały dla danego klucza."""
    return "oa-" + hashlib.sha256(key.encode()).hexdigest()[:40]


def new_topic() -> str:
    alphabet = string.ascii_letters + string.digits
    return "asystent-" + "".join(secrets.choice(alphabet) for _ in range(24))


def _lead(minutes: int, t: dict) -> str:
    if minutes <= 0:
        return t["now"]
    h, m = divmod(minutes, 60)
    if not h:
        return t["lead_min"].format(m=m)
    return t["lead_h"].format(h=h) if not m else t["lead_hm"].format(h=h, m=m)


def _hours(start: datetime, end: datetime, zone: ZoneInfo) -> str:
    return f"{start.astimezone(zone):%H:%M}–{end.astimezone(zone):%H:%M}"


def plan(db: Session, cfg: NotifyConfig, holidays, now: datetime) -> list[Planned]:
    """Powiadomienia, które powinny być zaplanowane w oknie [teraz, teraz + 3 dni]."""
    t = TEXTS.get(cfg.language, TEXTS["pl"])
    horizon = now + HORIZON
    home = ZoneInfo(cfg.timezone)
    result: list[Planned] = []
    mine = [c for c in shifts.calendars(db) if c.owner == "me"]
    first = (now - timedelta(days=2)).astimezone(home).date()
    last = (horizon + timedelta(days=2)).astimezone(home).date()

    by_day: dict[date, list[str]] = {}
    working_days: set[date] = set()
    quiet: list[tuple[datetime, datetime]] = []  # zmiany w pracy i sen po nocce: przypomnienia zadań czekają
    for calendar in mine:
        zone = ZoneInfo(calendar.timezone)
        loaded, items = shifts.instances(db, calendar, first, last)
        for item in items:
            if item.kind is Kind.OFF:
                continue
            label = f"{item.shift.name} {_hours(item.start, item.end, zone)}" if item.start else item.shift.name
            by_day.setdefault(item.day, []).append(label)
            if item.shift.is_work or item.kind is Kind.ON_CALL:
                working_days.add(item.day)
            if item.start and item.end and item.kind in TIMED_WORK:
                quiet.append((item.start, item.end))
                if item.end.astimezone(zone).date() > item.start.astimezone(zone).date() and "-" in cfg.sleep_after_night:
                    first_h, last_h = cfg.sleep_after_night.split("-")
                    wake_day = item.end.astimezone(zone).date()
                    sleep_from = localize(wake_day, time(*(int(x) for x in first_h.split(":"))), zone)
                    sleep_to = localize(wake_day, time(*(int(x) for x in last_h.split(":"))), zone)
                    if sleep_to > sleep_from:
                        quiet.append((max(sleep_from, item.end), sleep_to))
            row = loaded.types.get(item.shift.code)
            if not cfg.shift_alarms or not item.start or item.kind not in TIMED_WORK or row is None or row.alarm_minutes is None:
                continue
            fire = item.start - timedelta(minutes=row.alarm_minutes)
            if item.start <= now or fire > horizon:
                continue
            result.append(
                Planned(
                    key=f"alarm:{calendar.id}:{item.shift.code}:{item.start.astimezone(timezone.utc):%Y%m%dT%H%MZ}",
                    kind="alarm",
                    fire_at=fire,
                    deadline=item.start,
                    title=t["alarm"].format(lead=_lead(row.alarm_minutes, t), name=item.shift.name, hours=_hours(item.start, item.end, zone)),
                    body=" · ".join(x for x in (calendar.name, item.note) if x),
                    tags=("alarm_clock",),
                    priority=4,
                )
            )

    if cfg.tomorrow:
        regions = sorted({c.holiday_region for c in mine if c.holiday_region in ("england-and-wales", "poland")} or {"england-and-wales"})
        holiday_names: dict[date, list[str]] = {}
        for h in holidays.between(first, last, regions):
            holiday_names.setdefault(h.day, []).append(h.name_en if cfg.language == "en" else h.name_pl)
        day = first + timedelta(days=1)
        while day <= last:
            fire = localize(day - timedelta(days=1), cfg.tomorrow_time, home)
            deadline = localize(day, time(0, 0), home)
            if fire <= horizon and deadline > now:
                labels = by_day.get(day, [])
                if labels or cfg.tomorrow_off_days:
                    lines = [t["holiday"].format(name=n) for n in holiday_names.get(day, [])]
                    title = t["tomorrow"].format(what=", ".join(labels)) if labels else t["tomorrow_off"]
                    result.append(
                        Planned(
                            key=f"tomorrow:{day.isoformat()}",
                            kind="tomorrow",
                            fire_at=fire,
                            deadline=deadline,
                            title=title[:190],
                            body="\n".join(lines),
                            tags=("calendar",) if day in working_days else ("palm_tree",),
                        )
                    )
            day += timedelta(days=1)

    if cfg.event_reminders:
        # Przypomnienia z wydarzeń kalendarza (do 4 tygodni wcześniej), planowane tak samo jak alarmy zmian.
        for occ in events.occurrences(db, now, horizon + timedelta(days=28)):
            event = occ.event
            if not event.reminders or event.status == "cancelled":
                continue
            start = occ.start if isinstance(occ.start, datetime) else localize(occ.start, time(0, 0), home)
            if start <= now:
                continue
            snooze = (event.extra or {}).get("snooze") or {}
            snooze_until = None
            if snooze.get("until") and snooze.get("recurrence_id", "") == (occ.recurrence_id or ""):
                snooze_until = datetime.fromisoformat(snooze["until"])
                if snooze_until.tzinfo is None:
                    snooze_until = snooze_until.replace(tzinfo=timezone.utc)
            for minutes in sorted({r["minutes"] for r in event.reminders}):
                fire = start - timedelta(minutes=minutes)
                if snooze_until is not None and fire < snooze_until:
                    if snooze_until >= start:
                        continue
                    fire = snooze_until
                if fire > horizon:
                    continue
                lead = _lead(minutes, t)
                title = t["event_all_day" if event.all_day else "event"].format(lead=lead, summary=event.summary)
                when = start.astimezone(home).strftime("%d.%m %H:%M") if not event.all_day else start.astimezone(home).strftime("%d.%m")
                result.append(
                    Planned(
                        key=f"event:{event.id}:{occ.recurrence_id}:{minutes}",
                        kind="event",
                        fire_at=fire,
                        deadline=start,
                        title=title[:190],
                        body=" · ".join(x for x in (when, event.location) if x),
                        tags=("calendar",),
                        priority=4,
                    )
                )

    if cfg.task_reminders:
        result.extend(_task_reminders(db, cfg, t, now, horizon, home, quiet))

    if cfg.note_reminders:
        notes = db.scalars(select(DayNote).where(DayNote.day >= first, DayNote.day <= last, DayNote.reminder_time.is_not(None)))
        for note in notes:
            hour, minute = (int(x) for x in note.reminder_time.split(":"))
            fire = localize(note.day, time(hour, minute), home)
            deadline = localize(note.day + timedelta(days=1), time(0, 0), home)
            if fire <= horizon and deadline > now:
                result.append(
                    Planned(
                        key=f"note:{note.id}:{note.day.isoformat()}",
                        kind="note",
                        fire_at=fire,
                        deadline=deadline,
                        title=t["note_title"].format(day=note.day.strftime("%d.%m")),
                        body=t["note"].format(text=note.text)[:3000],
                        tags=("memo",),
                    )
                )
    return result


def _task_reminders(db: Session, cfg: NotifyConfig, t: dict, now: datetime, horizon: datetime, home: ZoneInfo, quiet: list) -> list[Planned]:
    """Przypomnienia z zadań: X minut przed terminem albo o wskazanej godzinie; w czasie zmiany i snu po nocce
    czekają do jej końca (gdy ta cisza jest włączona)."""
    out: list[Planned] = []
    rows = db.scalars(select(Task).where(Task.deleted_at.is_(None), Task.completed_at.is_(None)))
    for task in rows:
        if not task.reminders:
            continue
        if task.due:
            due_local = datetime.fromisoformat(task.due) if len(task.due) > 10 else datetime.combine(date.fromisoformat(task.due), cfg.task_default_time)
            due = localize(due_local.date(), due_local.time(), home)
        else:
            due = None
        for index, reminder in enumerate(task.reminders):
            if "at" in reminder:
                at = datetime.fromisoformat(reminder["at"])
                fire = localize(at.date(), at.time(), home)
                lead = None
            elif due is not None:
                fire = due - timedelta(minutes=int(reminder["minutes"]))
                lead = int(reminder["minutes"])
            else:
                continue
            if cfg.quiet_on_shift:
                for start, end in sorted(quiet):
                    if start <= fire < end:
                        fire = end
            if fire <= now or fire > horizon:
                continue
            title = t["task"].format(lead=_lead(lead, t), title=task.title) if lead else t["task_now"].format(title=task.title)
            body = " · ".join(x for x in ((due.astimezone(home).strftime("%d.%m %H:%M") if task.due and len(task.due) > 10 else task.due), task.location, ", ".join(task.labels)) if x)
            out.append(
                Planned(
                    key=f"task:{task.id}:{task.due}:{index}:{reminder.get('minutes', reminder.get('at'))}",
                    kind="task",
                    fire_at=fire,
                    deadline=max(due or fire, fire) + timedelta(hours=1),
                    title=title[:190],
                    body=body[:3000],
                    tags=("white_check_mark",),
                    priority=4 if task.priority <= 2 else 3,
                )
            )
    return out


class Notifier:
    """Planuje powiadomienia w ntfy i pilnuje, żeby zgadzały się z grafikiem."""

    def __init__(self, transport: httpx.BaseTransport | None = None, interval: float = 300):
        self.transport = transport
        self.interval = interval
        self.last_sync: datetime | None = None
        self.last_error: str | None = None
        self.last_result: dict | None = None
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._wake: asyncio.Event | None = None

    # --- ntfy ---

    def _client(self, cfg: NotifyConfig) -> httpx.Client:
        headers = {"Authorization": f"Bearer {cfg.token}"} if cfg.token else {}
        return httpx.Client(transport=self.transport, timeout=15, headers=headers)

    def _publish(self, client: httpx.Client, cfg: NotifyConfig, item: Planned, delay: datetime | None) -> str | None:
        payload: dict = {
            "topic": cfg.topic,
            "title": item.title,
            "message": item.body or item.title,
            "tags": list(item.tags),
            "priority": item.priority,
            "sequence_id": sequence_id(item.key),
        }
        if delay is not None:
            payload["delay"] = str(int(delay.timestamp()))
        response = client.post(cfg.server + "/", json=payload)
        if response.status_code >= 400:
            raise NotifyError(f"ntfy odrzucił wiadomość ({response.status_code}): {response.text[:200]}")
        try:
            return str(response.json().get("id") or "") or None
        except ValueError:
            return None

    def _cancel(self, client: httpx.Client, server: str, topic: str, key: str) -> None:
        response = client.delete(f"{server}/{topic}/{sequence_id(key)}")
        if response.status_code >= 400 and response.status_code != 404:
            raise NotifyError(f"ntfy nie odwołał wiadomości ({response.status_code}): {response.text[:200]}")

    def send_test(self, db: Session) -> None:
        cfg = NotifyConfig.load(db)
        if not cfg.topic:
            raise NotifyError("najpierw ustaw temat ntfy")
        t = TEXTS.get(cfg.language, TEXTS["pl"])
        item = Planned(key=f"test:{utcnow().isoformat()}", kind="test", fire_at=utcnow(), deadline=utcnow(), title=t["test_title"], body=t["test_body"], tags=("white_check_mark",))
        try:
            with self._client(cfg) as client:
                self._publish(client, cfg, item, None)
        except httpx.HTTPError as error:
            raise NotifyError(f"brak połączenia z {cfg.server}: {error}") from error

    # --- synchronizacja ---

    def sync(self, db: Session, holidays, now: datetime | None = None) -> dict:
        """Doprowadza zaplanowane w ntfy wiadomości do zgodności z grafikiem. Bezpieczne do wołania wielokrotnie."""
        with self._lock:
            now = now or utcnow()
            try:
                result = self._sync(db, holidays, now)
                self.last_error = result["errors"][0] if result["errors"] else None
            except (httpx.HTTPError, NotifyError, shifts.ShiftError) as error:
                db.rollback()
                self.last_error = str(error) or error.__class__.__name__
                result = {"scheduled": 0, "updated": 0, "cancelled": 0, "sent": 0, "errors": [self.last_error]}
            self.last_sync = now
            self.last_result = result
            return result

    def _sync(self, db: Session, holidays, now: datetime) -> dict:
        cfg = NotifyConfig.load(db)
        channel = cfg.channel
        desired = {p.key: p for p in plan(db, cfg, holidays, now)} if channel else {}
        rows = {r.key: r for r in db.scalars(select(ScheduledNotification))}
        counts = {"scheduled": 0, "updated": 0, "cancelled": 0, "sent": 0, "errors": []}

        with self._client(cfg) as client:
            for row in rows.values():
                if row.status not in ("scheduled", "failed"):
                    continue
                if row.fire_at <= now:
                    if row.status == "scheduled":
                        row.status, row.sent_at = "sent", row.fire_at  # ntfy już dostarczył
                    continue
                wanted = desired.get(row.key)
                if wanted is None or row.channel != channel:
                    server, _, topic = row.channel.partition("|")
                    if topic:
                        self._cancel(client, server, topic, row.key)
                    row.status, row.updated_at = "cancelled", now
                    counts["cancelled"] += 1
            db.commit()

            for item in sorted(desired.values(), key=lambda p: p.fire_at):
                row = rows.get(item.key)
                if row is not None and row.status == "sent":
                    continue
                same = row is not None and row.status == "scheduled" and row.fire_at == item.fire_at and row.title == item.title and row.body == item.body
                if same:
                    continue
                if item.fire_at <= now and item.deadline <= now:
                    continue
                delay = item.fire_at if item.fire_at - now >= MIN_DELAY else None
                try:
                    remote_id = self._publish(client, cfg, item, delay)
                    status, error = ("scheduled" if delay else "sent"), None
                except NotifyError as failure:
                    remote_id, status, error = None, "failed", str(failure)
                    counts["errors"].append(error)
                if row is None:
                    row = ScheduledNotification(key=item.key)
                    db.add(row)
                    counts["scheduled"] += status != "failed"
                elif status != "failed":
                    counts["updated"] += 1
                row.kind, row.fire_at, row.deadline = item.kind, item.fire_at, item.deadline
                row.title, row.body, row.channel = item.title, item.body, channel
                row.remote_id, row.status, row.error, row.updated_at = remote_id, status, error, now
                row.sent_at = now if status == "sent" else None
                counts["sent"] += status == "sent"
                db.commit()

        db.execute(delete(ScheduledNotification).where(ScheduledNotification.fire_at < now - KEEP_HISTORY))
        db.commit()
        return counts

    # --- praca w tle (pętla w services/jobs.py) ---

    def attach(self) -> None:
        """Wiąże budzenie z bieżącą pętlą asyncio (wołane przy starcie pracy w tle)."""
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()

    def poke(self) -> None:
        """Coś się zmieniło (grafik, ustawienia): zsynchronizuj wkrótce."""
        if self._loop is not None and self._wake is not None:
            self._loop.call_soon_threadsafe(self._wake.set)

    async def wait(self) -> None:
        """Czeka na zmianę albo upływ `interval`; kilka zmian pod rząd daje jedną synchronizację."""
        assert self._wake is not None, "najpierw attach()"
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=self.interval)
            await asyncio.sleep(2)
        except TimeoutError:
            pass
        self._wake.clear()

    def sync_with_session(self, database, holidays) -> None:
        with database.session() as db:
            result = self.sync(db, holidays)
        if result["errors"]:
            log.warning("Powiadomienia: %s", result["errors"][0])


def status(db: Session, notifier: Notifier, now: datetime | None = None) -> dict:
    cfg = NotifyConfig.load(db)
    now = now or utcnow()
    rows = db.scalars(select(ScheduledNotification).order_by(ScheduledNotification.fire_at)).all()
    as_dict = lambda r: {  # noqa: E731
        "key": r.key,
        "kind": r.kind,
        "fire_at": r.fire_at.isoformat(),
        "title": r.title,
        "body": r.body,
        "status": r.status,
        "error": r.error,
    }
    return {
        "enabled": bool(cfg.topic),
        "server": cfg.server,
        "topic": cfg.topic,
        "subscribe_url": f"{cfg.server}/{cfg.topic}" if cfg.topic else None,
        "last_sync": notifier.last_sync.isoformat() if notifier.last_sync else None,
        "last_error": notifier.last_error,
        "upcoming": [as_dict(r) for r in rows if r.fire_at > now and r.status in ("scheduled", "failed")],
        "recent": [as_dict(r) for r in reversed(rows) if r.fire_at <= now and r.status == "sent"][:20],
    }
