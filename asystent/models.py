"""Tabele bazy danych. Zmiany schematu wymagają migracji w asystent/migrations/versions."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """SQLite gubi strefę czasową; zapisujemy UTC i oddajemy datetime ze strefą UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Wymagany datetime ze strefą czasową")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return None if value is None else value.replace(tzinfo=timezone.utc)


class Base(DeclarativeBase):
    pass


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[object] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class SettingChange(Base):
    """Historia zmian ustawień; pozwala cofnąć każdą zmianę."""

    __tablename__ = "setting_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(100), index=True)
    old_value: Mapped[object | None] = mapped_column(JSON, nullable=True)
    new_value: Mapped[object] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(20))  # user | assistant | system | undo
    reverts_id: Mapped[int | None] = mapped_column(ForeignKey("setting_changes.id"), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class Credential(Base):
    """Hasło do panelu. Jeden użytkownik, więc najwyżej jeden wiersz."""

    __tablename__ = "credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ip: Mapped[str] = mapped_column(String(64), index=True)
    success: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


# --- Grafik zmian (etap 1) -------------------------------------------------------------------------


class ShiftCalendar(Base):
    """Osobny grafik: praca główna, druga praca, grafik partnera."""

    __tablename__ = "shift_calendars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    owner: Mapped[str] = mapped_column(String(20), default="me")  # me | other (np. partner)
    color: Mapped[str] = mapped_column(String(20), default="#38bdf8")
    timezone: Mapped[str] = mapped_column(String(60), default="Europe/London")
    holiday_region: Mapped[str] = mapped_column(String(40), default="england-and-wales")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class ShiftTypeRow(Base):
    __tablename__ = "shift_types"
    __table_args__ = (UniqueConstraint("calendar_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("shift_calendars.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(1))
    name: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(20))  # work | on_call | training | leave | sick | off
    start: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM"
    end: Mapped[str | None] = mapped_column(String(5), nullable=True)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0)
    break_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    color: Mapped[str] = mapped_column(String(20), default="#2f80ed")
    icon: Mapped[str] = mapped_column(String(30), default="")
    alarm_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weekday_times: Mapped[list] = mapped_column(JSON, default=list)  # [{"weekday": 6, "start": "08:00", "end": "16:00"}]
    rate: Mapped[float | None] = mapped_column(Float, nullable=True)  # własna stawka godzinowa tej zmiany
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class RosterRow(Base):
    """Wersja grafiku: wzorzec obowiązujący od valid_from do valid_to."""

    __tablename__ = "rosters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("shift_calendars.id", ondelete="CASCADE"), index=True)
    pattern: Mapped[str] = mapped_column(String(200))  # np. "2D 2N 4O"
    anchor: Mapped[date] = mapped_column(Date)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class ShiftOverrideRow(Base):
    """Wyjątek na dzień: zamiana, urlop, L4, nadgodziny, inne godziny."""

    __tablename__ = "shift_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("shift_calendars.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    code: Mapped[str] = mapped_column(String(1))
    mode: Mapped[str] = mapped_column(String(10), default="replace")  # replace | add
    start: Mapped[str | None] = mapped_column(String(5), nullable=True)
    end: Mapped[str | None] = mapped_column(String(5), nullable=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    swap: Mapped[str | None] = mapped_column(String(10), nullable=True)  # took (wziąłem za kogoś) | gave (ktoś wziął za mnie)
    counterpart: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class DayNote(Base):
    __tablename__ = "day_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day: Mapped[date] = mapped_column(Date, unique=True)
    text: Mapped[str] = mapped_column(Text, default="")
    reminder_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class PayRule(Base):
    """Stawki obowiązujące od valid_from (podwyżka nie zmienia wcześniejszych wyliczeń)."""

    __tablename__ = "pay_rules"
    __table_args__ = (UniqueConstraint("calendar_id", "valid_from"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("shift_calendars.id", ondelete="CASCADE"), index=True)
    valid_from: Mapped[date] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    base_rate: Mapped[float] = mapped_column(Float)
    night_start: Mapped[str] = mapped_column(String(5), default="22:00")
    night_end: Mapped[str] = mapped_column(String(5), default="06:00")
    night_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    weekend_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    holiday_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    overtime_multiplier: Mapped[float] = mapped_column(Float, default=1.0)


class LeaveAllowance(Base):
    __tablename__ = "leave_allowances"
    __table_args__ = (UniqueConstraint("calendar_id", "year_start"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("shift_calendars.id", ondelete="CASCADE"), index=True)
    year_start: Mapped[date] = mapped_column(Date)
    unit: Mapped[str] = mapped_column(String(10), default="days")  # days | hours
    amount: Mapped[float] = mapped_column(Float)
    carried_over: Mapped[float] = mapped_column(Float, default=0)
    hours_per_day: Mapped[float] = mapped_column(Float, default=12)


class ChangeLog(Base):
    """Historia zmian grafiku z możliwością cofnięcia (grupa = jedna operacja użytkownika)."""

    __tablename__ = "change_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[str] = mapped_column(String(36), index=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(10))  # create | update | delete
    before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    summary: Mapped[str] = mapped_column(String(200), default="")
    source: Mapped[str] = mapped_column(String(20), default="user")
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    undone: Mapped[bool] = mapped_column(Boolean, default=False)


class ScheduledNotification(Base):
    """Powiadomienia zaplanowane w ntfy (alarmy przed zmianą, „Jutro: …”, przypomnienia z notatek dnia)."""

    __tablename__ = "scheduled_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(200), unique=True)
    kind: Mapped[str] = mapped_column(String(20), default="")  # alarm | tomorrow | note | test
    fire_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    deadline: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)  # po tej chwili nie ma sensu wysyłać
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(300), default="")  # serwer|temat, na który poszło
    remote_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled | sent | cancelled | failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


# --- Kalendarz (etap 2) -------------------------------------------------------------------------


class Calendar(Base):
    """Kalendarz wydarzeń: własny albo subskrypcja .ics. Grafik zmian ma osobne tabele (shift_*)."""

    __tablename__ = "calendars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    color: Mapped[str] = mapped_column(String(20), default="#2f80ed")
    kind: Mapped[str] = mapped_column(String(20), default="local")  # local | subscription
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    timezone: Mapped[str] = mapped_column(String(60), default="Europe/London")  # strefa nowych wydarzeń
    default_reminders: Mapped[list] = mapped_column(JSON, default=list)  # minuty przed początkiem
    description: Mapped[str] = mapped_column(Text, default="")
    group_name: Mapped[str] = mapped_column(String(40), default="")  # grupa warstw: Praca, Prywatne, Rodzina…
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    share_mode: Mapped[str] = mapped_column(String(10), default="details")  # details | busy (link pokazuje tylko „zajęty”)
    caldav: Mapped[bool] = mapped_column(Boolean, default=True)  # widoczny w kalendarzu telefonu
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # subskrypcja
    refresh_minutes: Mapped[int] = mapped_column(Integer, default=360)
    last_refresh: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sync_token: Mapped[int] = mapped_column(Integer, default=1)  # rośnie przy każdej zmianie (CalDAV)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class EventCategory(Base):
    __tablename__ = "event_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    color: Mapped[str] = mapped_column(String(20), default="#38bdf8")
    icon: Mapped[str] = mapped_column(String(30), default="")
    default_reminders: Mapped[list] = mapped_column(JSON, default=list)  # minuty przed, gdy wydarzenie nie ma własnych


class EventTemplate(Base):
    """Szablon wydarzenia, np. „Siłownia 1,5 h, kategoria Zdrowie, przypomnienie 30 min”."""

    __tablename__ = "event_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class Event(Base):
    """Wydarzenie zgodne z iCalendar. Wyjątek w serii to osobny wiersz z parent_id i recurrence_id.

    Czasy są zapisane lokalnie (jak w DTSTART;TZID=...), a first_utc/last_utc służą tylko do szybkiego
    wyszukiwania zakresu (last_utc = NULL oznacza serię bez końca).
    """

    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("calendar_id", "uid", "recurrence_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("calendars.id", ondelete="CASCADE"), index=True)
    uid: Mapped[str] = mapped_column(String(255), index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True)
    recurrence_id: Mapped[str] = mapped_column(String(19), default="")  # pierwotny początek wystąpienia (lokalnie)
    dav_name: Mapped[str | None] = mapped_column(String(255), nullable=True)  # nazwa zasobu w CalDAV
    summary: Mapped[str] = mapped_column(String(500), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(500), default="")
    url: Mapped[str] = mapped_column(String(1000), default="")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("event_categories.id", ondelete="SET NULL"), nullable=True)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="confirmed")  # confirmed | tentative | cancelled
    busy: Mapped[str] = mapped_column(String(20), default="busy")  # busy | free | oof
    privacy: Mapped[str] = mapped_column(String(20), default="default")  # default | public | private
    all_day: Mapped[bool] = mapped_column(Boolean, default=False)
    start_local: Mapped[str] = mapped_column(String(19))  # 2026-10-14T09:00:00 albo 2026-10-14
    end_local: Mapped[str] = mapped_column(String(19))
    tz: Mapped[str] = mapped_column(String(60), default="")
    end_tz: Mapped[str] = mapped_column(String(60), default="")  # pusta = jak tz
    rrule: Mapped[str | None] = mapped_column(Text, nullable=True)
    rdates: Mapped[list] = mapped_column(JSON, default=list)
    exdates: Mapped[list] = mapped_column(JSON, default=list)
    shift_rule: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # cykl zależny od grafiku
    reminders: Mapped[list] = mapped_column(JSON, default=list)  # [{"minutes": 30}]
    attendees: Mapped[list] = mapped_column(JSON, default=list)
    links: Mapped[list] = mapped_column(JSON, default=list)
    countdown: Mapped[bool] = mapped_column(Boolean, default=False)
    buffer_before: Mapped[int] = mapped_column(Integer, default=0)
    buffer_after: Mapped[int] = mapped_column(Integer, default=0)
    travel_minutes: Mapped[int] = mapped_column(Integer, default=0)  # dojazd przed początkiem
    outdoor: Mapped[bool] = mapped_column(Boolean, default=False)  # wydarzenie na zewnątrz (ostrzeżenie o deszczu)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)  # nieznane właściwości iCalendar (X-...)
    first_utc: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    last_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True, index=True)
    sequence: Mapped[int] = mapped_column(Integer, default=0)
    changed_token: Mapped[int] = mapped_column(Integer, default=0, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True, index=True)


class EventTombstone(Base):
    """Ślad po trwale usuniętym wydarzeniu: telefon (CalDAV sync) musi się dowiedzieć, że ma je skasować."""

    __tablename__ = "event_tombstones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey("calendars.id", ondelete="CASCADE"), index=True)
    dav_name: Mapped[str] = mapped_column(String(255))
    token: Mapped[int] = mapped_column(Integer, index=True)
    deleted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class AppPassword(Base):
    """Hasło aplikacji (np. dla kalendarza w telefonie przez CalDAV). Osobne od hasła do panelu, do odwołania."""

    __tablename__ = "app_passwords"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_ip: Mapped[str] = mapped_column(String(64), default="")


# --- zadania i projekty (etap 4) -------------------------------------------------------------------------


class TaskProject(Base):
    """Obszar (Praca, Dom…), projekt albo lista (zakupy, pakowanie). Obszary i projekty mogą się zagnieżdżać."""

    __tablename__ = "task_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("task_projects.id", ondelete="CASCADE"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(10), default="project")  # area | project | list
    name: Mapped[str] = mapped_column(String(120))
    color: Mapped[str] = mapped_column(String(20), default="#38bdf8")
    icon: Mapped[str] = mapped_column(String(30), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | done | archived
    start_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goals.id", ondelete="SET NULL"), nullable=True)
    statuses: Mapped[list | None] = mapped_column(JSON, nullable=True)  # własne kolumny tablicy; None = domyślne
    fields: Mapped[list] = mapped_column(JSON, default=list)  # pola własne [{id, name, type, options}]
    wip: Mapped[dict] = mapped_column(JSON, default=dict)  # limity WIP na status
    view: Mapped[str] = mapped_column(String(20), default="list")
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)  # lista do wspólnej edycji
    caldav: Mapped[bool] = mapped_column(Boolean, default=True)  # lista zadań w telefonie
    sync_token: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class TaskSection(Base):
    __tablename__ = "task_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("task_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Task(Base):
    """Zadanie. Termin (due) to „kiedy planuję”, deadline to ostateczny termin, start_date „nie wcześniej niż”.

    Daty są lokalne (strefa z ustawień), jak w Todoist: „2026-10-14” albo „2026-10-14T09:00:00”.
    Zadanie cykliczne to jeden wiersz: po odhaczeniu termin przesuwa się na następne wystąpienie.
    """

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(255), unique=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("task_projects.id", ondelete="CASCADE"), nullable=True, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("task_sections.id", ondelete="SET NULL"), nullable=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    notes: Mapped[str] = mapped_column(Text, default="")
    checklist: Mapped[list] = mapped_column(JSON, default=list)  # [{"text": "...", "done": false}]
    labels: Mapped[list] = mapped_column(JSON, default=list)  # etykiety i konteksty („telefon”, „dom”)
    priority: Mapped[int] = mapped_column(Integer, default=4)  # 1 = najwyższy
    status: Mapped[str] = mapped_column(String(30), default="todo")  # todo | doing | waiting | blocked | someday | done | cancelled | własne
    due: Mapped[str | None] = mapped_column(String(19), nullable=True, index=True)
    deadline: Mapped[str | None] = mapped_column(String(10), nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    estimate_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spent_minutes: Mapped[int] = mapped_column(Integer, default=0)
    energy: Mapped[str | None] = mapped_column(String(10), nullable=True)  # high | low
    location: Mapped[str] = mapped_column(String(300), default="")
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    links: Mapped[list] = mapped_column(JSON, default=list)
    urgent: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # None = liczone z terminów
    important: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # None = liczone z priorytetu
    waiting_for: Mapped[str] = mapped_column(String(200), default="")
    rrule: Mapped[str | None] = mapped_column(Text, nullable=True)
    repeat_from: Mapped[str] = mapped_column(String(10), default="due")  # due | done (np. 3 dni po ukończeniu)
    repeat_anchor: Mapped[str | None] = mapped_column(String(19), nullable=True)  # pierwszy termin serii
    shift_rule: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reminders: Mapped[list] = mapped_column(JSON, default=list)  # [{"minutes": 30}] albo [{"at": "2026-10-14T08:00:00"}]
    custom: Mapped[dict] = mapped_column(JSON, default=dict)  # wartości pól własnych projektu
    my_day: Mapped[str | None] = mapped_column(String(10), nullable=True)  # dzień, na który wybrano zadanie
    top3: Mapped[str | None] = mapped_column(String(10), nullable=True)  # „3 najważniejsze” na ten dzień
    milestone: Mapped[bool] = mapped_column(Boolean, default=False)
    baseline_start: Mapped[str | None] = mapped_column(String(10), nullable=True)
    baseline_due: Mapped[str | None] = mapped_column(String(10), nullable=True)
    block_event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id", ondelete="SET NULL"), nullable=True)
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    dav_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)  # nieznane pola VTODO z telefonu
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    changed_token: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True, index=True)


class TaskDependency(Base):
    """task_id zależy od depends_on_id. Typy: FS (koniec→start), SS, FF; lag w dniach."""

    __tablename__ = "task_dependencies"
    __table_args__ = (UniqueConstraint("task_id", "depends_on_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    depends_on_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(2), default="FS")
    lag_days: Mapped[int] = mapped_column(Integer, default=0)


class TaskComment(Base):
    __tablename__ = "task_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class TimeEntry(Base):
    """Odcinek pracy nad zadaniem (timer, Pomodoro albo wpis ręczny). Trwający ma ended_at = NULL."""

    __tablename__ = "task_time_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    minutes: Mapped[int] = mapped_column(Integer, default=0)
    kind: Mapped[str] = mapped_column(String(10), default="timer")  # timer | pomodoro | manual


class TaskCompletion(Base):
    """Każde odhaczenie (także kolejne wystąpienia zadań cyklicznych): statystyki i passa."""

    __tablename__ = "task_completions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(500))
    due: Mapped[str | None] = mapped_column(String(19), nullable=True)
    estimate_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spent_minutes: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class TaskFilter(Base):
    """Zapisany filtr jako widok, np. „@telefon & p1”."""

    __tablename__ = "task_filters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    query: Mapped[str] = mapped_column(Text)
    view: Mapped[str] = mapped_column(String(20), default="list")
    group_by: Mapped[str] = mapped_column(String(20), default="")
    sort_by: Mapped[str] = mapped_column(String(20), default="")
    color: Mapped[str] = mapped_column(String(20), default="#a78bfa")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class TaskTemplate(Base):
    """Szablon zadania albo całego projektu; terminy jako przesunięcia od dnia startu."""

    __tablename__ = "task_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10), default="task")  # task | project
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class TaskRule(Base):
    """Automatyzacja „jeśli… to…” na zadaniach."""

    __tablename__ = "task_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    trigger: Mapped[str] = mapped_column(String(20))  # created | completed | daily
    query: Mapped[str] = mapped_column(Text, default="")
    actions: Mapped[list] = mapped_column(JSON, default=list)
    last_run: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    runs: Mapped[int] = mapped_column(Integer, default=0)


class Goal(Base):
    """Cel (np. kwartalny) z kluczowymi rezultatami i powiązanymi projektami."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    period: Mapped[str] = mapped_column(String(20), default="")  # np. 2026-Q4, 2026
    description: Mapped[str] = mapped_column(Text, default="")
    key_results: Mapped[list] = mapped_column(JSON, default=list)  # [{"name", "target", "current", "unit"}]
    color: Mapped[str] = mapped_column(String(20), default="#f59e0b")
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | done | dropped
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class Habit(Base):
    """Nawyk, np. „siłownia 3× w tygodniu, 90 min, w dni wolne”."""

    __tablename__ = "habits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    icon: Mapped[str] = mapped_column(String(30), default="")
    color: Mapped[str] = mapped_column(String(20), default="#22c55e")
    period: Mapped[str] = mapped_column(String(10), default="week")  # day | week | month
    target: Mapped[int] = mapped_column(Integer, default=1)  # ile razy w okresie
    minutes: Mapped[int] = mapped_column(Integer, default=0)  # długość (dla planera)
    when: Mapped[str] = mapped_column(String(20), default="any")  # any | off_days | before_day_shift
    preferred_time: Mapped[str] = mapped_column(String(5), default="")  # np. 18:00
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class HabitLog(Base):
    __tablename__ = "habit_logs"
    __table_args__ = (UniqueConstraint("habit_id", "day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"), index=True)
    day: Mapped[str] = mapped_column(String(10))
    count: Mapped[int] = mapped_column(Integer, default=1)
    note: Mapped[str] = mapped_column(String(300), default="")


class ProjectNote(Base):
    """Ryzyko albo decyzja w projekcie."""

    __tablename__ = "project_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("task_projects.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="risk")  # risk | decision
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | closed
    level: Mapped[str] = mapped_column(String(10), default="")  # ryzyko: low | medium | high
    day: Mapped[str] = mapped_column(String(10), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class TaskTombstone(Base):
    """Ślad po zadaniu, które zniknęło z listy w telefonie (przeniesione do innej listy albo usunięte na stałe)."""

    __tablename__ = "task_tombstones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    list_key: Mapped[str] = mapped_column(String(20), index=True)  # „inbox” albo id projektu
    dav_name: Mapped[str] = mapped_column(String(255))
    token: Mapped[int] = mapped_column(Integer, index=True)
    deleted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


# --- asystent AI (etap 5) --------------------------------------------------------------------------------


class AiConversation(Base):
    __tablename__ = "ai_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    channel: Mapped[str] = mapped_column(String(20), default="panel")  # panel | telefon | telegram | głos
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class AiMessage(Base):
    """Wiadomość w rozmowie. role: user | assistant | tool (wynik narzędzia, do kontekstu kolejnych pytań)."""

    __tablename__ = "ai_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)  # narzędzia, źródła, propozycje, model
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class AiAction(Base):
    """Działanie zaproponowane przez asystenta. Zatwierdzenie dotyczy dokładnie tej treści (content_hash)."""

    __tablename__ = "ai_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    tool: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(30))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    preview: Mapped[str] = mapped_column(Text, default="")
    content_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending | executed | rejected | failed | expired
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(Text, default="")  # dlaczego (z rozmowy)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class AiLog(Base):
    """Dziennik działań asystenta: tylko dopisywanie, każdy wpis zawiera skrót poprzedniego (wykrywa zmiany)."""

    __tablename__ = "ai_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    kind: Mapped[str] = mapped_column(String(20))  # chat | tool | proposal | executed | rejected | failed | briefing | error
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64))


class AiUsage(Base):
    """Zużycie AI w chmurze (tokeny i koszt) – limit miesięczny i licznik na panelu."""

    __tablename__ = "ai_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(60))
    purpose: Mapped[str] = mapped_column(String(30), default="chat")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)


class LibraryItem(Base):
    """Lokalny wpis bez kont zewnętrznych: notatka, kontakt, pamięć, zakupy, podróż i reszta biblioteki."""

    __tablename__ = "library_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class MailMessage(Base):
    """List w skrzynce asystenta. Zostaje na tym komputerze; wysłanie przenosi go do „wysłane”, bez serwera poczty."""

    __tablename__ = "mail_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    folder: Mapped[str] = mapped_column(String(20), default="drafts", index=True)  # inbox | drafts | sent
    sender: Mapped[str] = mapped_column(String(200), default="")
    recipient: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    unread: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class StoredFile(Base):
    """Plik utworzony albo wgrany lokalnie (PDF, DOC, JPG i inne). Bajty leżą w katalogu danych."""

    __tablename__ = "stored_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    media: Mapped[str] = mapped_column(String(80))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class MeetingNote(Base):
    """Agenda, notatki i ustalenia przypięte do wydarzenia (lokalnie, bez konta Zoom / Meet / Teams)."""

    __tablename__ = "meeting_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), unique=True, index=True)
    agenda: Mapped[list] = mapped_column(JSON, default=list)  # [{title, minutes}]
    notes: Mapped[str] = mapped_column(Text, default="")
    transcript: Mapped[str] = mapped_column(Text, default="")
    decisions: Mapped[list] = mapped_column(JSON, default=list)  # [{text, quote, kind, accepted, task_id}]
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
