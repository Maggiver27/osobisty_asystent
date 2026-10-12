"""Serie wydarzeń (RFC 5545) rozwijane w czasie lokalnym.

Seria „w każdy wtorek o 9:00” ma 9:00 także po zmianie czasu, dlatego daty liczymy na „zegarze ściennym”
strefy wydarzenia, a dopiero potem zamieniamy na konkretne chwile. RRULE przechowujemy jako tekst iCalendar
(np. FREQ=WEEKLY;INTERVAL=2;BYDAY=TU), więc import, eksport i CalDAV działają bez strat.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from itertools import islice
from zoneinfo import ZoneInfo

from dateutil.rrule import rruleset, rrulestr

ALLOWED_FREQ = {"DAILY", "WEEKLY", "MONTHLY", "YEARLY"}
MAX_FINITE = 5000  # seria dłuższa niż tyle wystąpień jest traktowana jak „bez końca”


class RecurrenceError(ValueError):
    pass


def parse_local(value: str) -> datetime | date:
    """„2026-10-14T09:00:00” → datetime bez strefy; „2026-10-14” → date."""
    try:
        return date.fromisoformat(value) if len(value) == 10 else datetime.fromisoformat(value).replace(tzinfo=None)
    except (TypeError, ValueError) as error:
        raise RecurrenceError(f"nieprawidłowa data: {value!r}") from error


def format_local(value: datetime | date) -> str:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None, microsecond=0).isoformat()
    return value.isoformat()


def naive(value: datetime | date) -> datetime:
    return value if isinstance(value, datetime) else datetime.combine(value, time())


def aware(local: datetime, zone: ZoneInfo) -> datetime:
    """Czas lokalny → chwila. Godzina niejednoznaczna (cofnięcie zegara): pierwsza. Nieistniejąca: przesunięta o lukę."""
    return local.replace(tzinfo=zone).astimezone(timezone.utc).astimezone(zone)


def to_local(moment: datetime, zone: ZoneInfo) -> datetime:
    return moment.astimezone(zone).replace(tzinfo=None)


def normalize_rrule(rule: str, zone: ZoneInfo | None, all_day: bool) -> str:
    """Sprawdza RRULE i zamienia UNTIL na czas lokalny bez strefy (tak liczy cała seria)."""
    text = rule.strip()
    if text.upper().startswith("RRULE:"):
        text = text[6:]
    parts: dict[str, str] = {}
    for chunk in filter(None, text.split(";")):
        key, sep, value = chunk.partition("=")
        if not sep:
            raise RecurrenceError(f"nieprawidłowa reguła powtarzania: {rule!r}")
        parts[key.strip().upper()] = value.strip()
    freq = parts.get("FREQ", "").upper()
    if freq not in ALLOWED_FREQ:
        raise RecurrenceError("powtarzanie: dozwolone co dzień, tydzień, miesiąc albo rok")
    parts["FREQ"] = freq
    if "COUNT" in parts and "UNTIL" in parts:
        raise RecurrenceError("powtarzanie: albo liczba wystąpień, albo data końca")
    if "UNTIL" in parts:
        until = parts["UNTIL"].upper()
        try:
            if until.endswith("Z"):
                moment = datetime.strptime(until, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                local = to_local(moment, zone) if zone else moment.replace(tzinfo=None)
            elif "T" in until:
                local = datetime.strptime(until, "%Y%m%dT%H%M%S")
            else:
                local = datetime.combine(datetime.strptime(until, "%Y%m%d").date(), time(23, 59, 59))
        except ValueError as error:
            raise RecurrenceError(f"nieprawidłowa data końca serii: {parts['UNTIL']!r}") from error
        parts["UNTIL"] = local.strftime("%Y%m%d") if all_day else local.strftime("%Y%m%dT%H%M%S")
    normalized = ";".join(f"{k}={v}" for k, v in parts.items())
    try:
        rrulestr(normalized, dtstart=datetime(2026, 1, 1))
    except (ValueError, TypeError) as error:
        raise RecurrenceError(f"nieprawidłowa reguła powtarzania: {error}") from error
    return normalized


def rrule_parts(rule: str) -> dict[str, str]:
    return {k: v for k, _, v in (chunk.partition("=") for chunk in rule.split(";") if chunk)}


def join_rrule(parts: dict[str, str]) -> str:
    return ";".join(f"{k}={v}" for k, v in parts.items())


@dataclass(frozen=True)
class Series:
    start: datetime  # lokalnie, bez strefy (całodniowe: północ)
    rrule: str | None = None
    rdates: tuple[str, ...] = field(default_factory=tuple)
    exdates: tuple[str, ...] = field(default_factory=tuple)

    def _set(self) -> rruleset:
        rset = rruleset()
        if self.rrule:
            rset.rrule(rrulestr(self.rrule, dtstart=self.start))
        rset.rdate(self.start)  # DTSTART zawsze jest pierwszym wystąpieniem (jak w Google i iCloud)
        for value in self.rdates:
            rset.rdate(naive(parse_local(value)))
        for value in self.exdates:
            rset.exdate(naive(parse_local(value)))
        return rset

    def starts_between(self, lower: datetime, upper: datetime) -> list[datetime]:
        """Początki wystąpień (lokalnie) w [lower, upper]."""
        return list(self._set().between(lower, upper, inc=True))

    def last_start(self) -> datetime | None:
        """Ostatnie wystąpienie albo None, gdy seria nie ma końca."""
        if self.rrule:
            parts = rrule_parts(self.rrule)
            if "COUNT" not in parts and "UNTIL" not in parts:
                return None
        starts = list(islice(iter(self._set()), MAX_FINITE + 1))
        if len(starts) > MAX_FINITE:
            return None
        return max(starts) if starts else None

    def count_before(self, moment: datetime) -> int:
        """Ile wystąpień RRULE jest przed `moment` (do podziału serii z COUNT).

        Jak w RFC 5545 liczymy także dni wykluczone (EXDATE): COUNT dotyczy reguły, nie wyniku po wykluczeniach.
        """
        if not self.rrule:
            return 0
        return len(rrulestr(self.rrule, dtstart=self.start).between(self.start - timedelta(seconds=1), moment, inc=False))
