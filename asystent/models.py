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
