"""Rozwijanie grafiku na konkretne dni oraz analiza wyniku."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .models import Kind, Override, OverrideMode, Roster, ShiftInstance, ShiftType, Source


def localize(day: date, wall: time, zone: ZoneInfo) -> datetime:
    """Zamienia lokalną godzinę na datetime ze strefą.

    Godzina niejednoznaczna (cofnięcie zegara) -> pierwsze wystąpienie (fold=0).
    Godzina nieistniejąca (przestawienie do przodu) -> przesunięta o lukę,
    np. 01:30 w dniu przejścia na czas letni w Londynie staje się 02:30 BST.
    """
    aware = datetime.combine(day, wall).replace(tzinfo=zone)
    return aware.astimezone(timezone.utc).astimezone(zone)


def shift_window(
    day: date, shift: ShiftType, zone: ZoneInfo, times: tuple[time, time] | None = None
) -> tuple[datetime, datetime] | tuple[None, None]:
    """Początek i koniec zmiany; `times` nadpisuje godziny (wyjątek na jeden dzień)."""
    times = times or shift.times_on(day)
    if times is None:
        return None, None
    start, end = times
    end_day = day + timedelta(days=1) if end <= start else day
    return localize(day, start, zone), localize(end_day, end, zone)


def _days(start: date, end: date) -> Iterator[date]:
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def _check_rosters(rosters: list[Roster]) -> None:
    for prev, nxt in zip(rosters, rosters[1:]):
        if prev.valid_to is None or prev.valid_to >= nxt.valid_from:
            raise ValueError(f"Grafiki {prev.roster_id} i {nxt.roster_id} nakładają się")


def expand(
    rosters: Iterable[Roster],
    start: date,
    end: date,
    overrides: Iterable[Override] = (),
) -> list[ShiftInstance]:
    """Zwraca zmiany (także dni wolne) dla dni od start do end włącznie."""
    if end < start:
        raise ValueError("Data końcowa jest przed początkową")
    ordered = sorted(rosters, key=lambda r: r.valid_from)
    _check_rosters(ordered)

    by_day: dict[date, list[Override]] = defaultdict(list)
    for override in overrides:
        by_day[override.day].append(override)

    result: list[ShiftInstance] = []
    for day in _days(start, end):
        roster = next((r for r in ordered if r.covers(day)), None)
        day_overrides = by_day.get(day, [])
        if roster is None:
            if day_overrides:
                raise ValueError(f"Wyjątek na {day} poza okresem ważności grafiku")
            continue

        replaces = [o for o in day_overrides if o.mode is OverrideMode.REPLACE]
        if len(replaces) > 1:
            raise ValueError(f"Więcej niż jedna zamiana na {day}")
        if replaces:
            planned = [(replaces[0], Source.OVERRIDE)]
        else:
            planned = [(Override(day, roster.code_on(day)), Source.PATTERN)]
        planned += [(o, Source.OVERRIDE) for o in day_overrides if o.mode is OverrideMode.ADD]

        for index, (item, source) in enumerate(planned):
            shift = roster.shift_type(item.code)
            custom = (item.start, item.end) if item.start is not None else None
            if index > 0 and not (shift.has_times or custom):
                raise ValueError(f"Dodatkowa zmiana na {day} musi mieć godziny, a {item.code!r} ich nie ma")
            begin, finish = shift_window(day, shift, roster.zone, custom)
            result.append(ShiftInstance(roster.roster_id, day, shift, begin, finish, source, item.note, item.ref))

    return sorted(result, key=lambda s: (s.day, s.start or datetime.min.replace(tzinfo=timezone.utc)))


@dataclass(frozen=True)
class RestViolation:
    before: ShiftInstance
    after: ShiftInstance
    rest: timedelta


def rest_violations(instances: Iterable[ShiftInstance], min_rest: timedelta = timedelta(hours=11)) -> list[RestViolation]:
    """Pary kolejnych zmian z odpoczynkiem krótszym niż min_rest (11 h w UK i PL)."""
    work = sorted((s for s in instances if s.shift.is_work), key=lambda s: s.start.astimezone(timezone.utc))
    found = []
    for before, after in zip(work, work[1:]):
        rest = after.start.astimezone(timezone.utc) - before.end.astimezone(timezone.utc)
        if rest < min_rest:
            found.append(RestViolation(before, after, rest))
    return found


@dataclass(frozen=True)
class Summary:
    shifts: int
    worked: timedelta
    days_by_code: dict[str, int]
    on_call: timedelta = timedelta(0)
    days_by_kind: dict[str, int] | None = None


def summarize(instances: Iterable[ShiftInstance]) -> Summary:
    items = list(instances)
    work = [s for s in items if s.shift.is_work]
    on_call = [s for s in items if s.kind is Kind.ON_CALL and s.start is not None]
    return Summary(
        shifts=len(work),
        worked=sum((s.worked for s in work), timedelta(0)),
        days_by_code=dict(Counter(s.shift.code for s in items)),
        on_call=sum((s.duration for s in on_call), timedelta(0)),
        days_by_kind=dict(Counter(str(s.kind) for s in items)),
    )
