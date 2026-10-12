"""Model danych grafiku zmianowego.

Pojęcia (szczegóły w docs/spec-shift-planner.md):
- ShiftType       – rodzaj zmiany (D = dzień, N = noc, O = wolne, U = urlop...).
- RotationPattern – cykl kodów zmian powtarzany w nieskończoność ("4D 4O").
- Roster          – wzorzec przypięty do daty kotwicy, strefy czasowej i okresu ważności.
- Override        – wyjątek na konkretny dzień (zamiana, urlop, nadgodziny).
- ShiftInstance   – wyliczona zmiana na konkretny dzień, z czasem ze strefą.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import StrEnum
from zoneinfo import ZoneInfo

OFF = "O"

_CODE_RE = re.compile(r"[A-Z]")
_SPEC_RE = re.compile(r"(?:[1-9]\d*)?[A-Z]")


class OverrideMode(StrEnum):
    REPLACE = "replace"  # zamiana, urlop, L4, odwołanie zmiany
    ADD = "add"  # nadgodziny: dodatkowa zmiana obok tej ze wzorca


class Source(StrEnum):
    PATTERN = "pattern"
    OVERRIDE = "override"


class Kind(StrEnum):
    """Rodzaj dnia: decyduje o godzinach pracy, urlopie, statystykach i stawkach."""

    WORK = "work"  # praca
    ON_CALL = "on_call"  # dyżur / gotowość: liczony osobno
    TRAINING = "training"  # szkolenie: liczy się do czasu pracy
    LEAVE = "leave"  # urlop: zużywa pulę urlopu
    SICK = "sick"  # L4 / chorobowe
    OFF = "off"  # wolne


WORKING_KINDS = frozenset({Kind.WORK, Kind.TRAINING})
TIMED_KINDS = frozenset({Kind.WORK, Kind.TRAINING, Kind.ON_CALL})


@dataclass(frozen=True)
class ShiftType:
    code: str
    name: str
    start: time | None = None
    end: time | None = None
    break_minutes: int = 0
    kind: Kind | None = None  # domyślnie: praca, gdy są godziny; wolne, gdy ich nie ma
    break_paid: bool = False
    # Inne godziny w wybrane dni tygodnia: ((1=pon … 7=nd, start, koniec), …), np. sobota 08–16.
    weekday_times: tuple[tuple[int, time, time], ...] = ()

    def __post_init__(self) -> None:
        if not _CODE_RE.fullmatch(self.code):
            raise ValueError(f"Kod zmiany musi być jedną wielką literą: {self.code!r}")
        if (self.start is None) != (self.end is None):
            raise ValueError(f"Zmiana {self.code}: podaj obie godziny albo żadnej")
        if self.start is not None and self.start == self.end:
            raise ValueError(f"Zmiana {self.code}: początek i koniec są równe")
        if self.break_minutes < 0:
            raise ValueError(f"Zmiana {self.code}: przerwa nie może być ujemna")
        if self.kind is None:
            object.__setattr__(self, "kind", Kind.WORK if self.start is not None else Kind.OFF)
        else:
            object.__setattr__(self, "kind", Kind(self.kind))
        if self.kind in TIMED_KINDS and self.start is None:
            raise ValueError(f"Zmiana {self.code}: ten rodzaj dnia wymaga godzin")
        seen = set()
        for weekday, start, end in self.weekday_times:
            if not 1 <= weekday <= 7 or weekday in seen:
                raise ValueError(f"Zmiana {self.code}: nieprawidłowy dzień tygodnia {weekday}")
            if start == end:
                raise ValueError(f"Zmiana {self.code}: początek i koniec są równe")
            seen.add(weekday)

    @property
    def has_times(self) -> bool:
        return self.start is not None

    @property
    def is_work(self) -> bool:
        """Czy liczy się do czasu pracy (praca, szkolenie)."""
        return self.has_times and self.kind in WORKING_KINDS

    @property
    def crosses_midnight(self) -> bool:
        return self.has_times and self.end <= self.start

    def times_on(self, day: date) -> tuple[time, time] | None:
        """Godziny tej zmiany w danym dniu (z uwzględnieniem dnia tygodnia)."""
        for weekday, start, end in self.weekday_times:
            if weekday == day.isoweekday():
                return start, end
        return (self.start, self.end) if self.has_times else None


OFF_SHIFT = ShiftType(OFF, "Wolne")


@dataclass(frozen=True)
class RotationPattern:
    name: str
    cycle: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.cycle:
            raise ValueError("Cykl rotacji nie może być pusty")
        for code in self.cycle:
            if not _CODE_RE.fullmatch(code):
                raise ValueError(f"Nieprawidłowy kod w cyklu: {code!r}")

    @classmethod
    def parse(cls, name: str, spec: str) -> RotationPattern:
        """Czyta zapis cyklu: "2D 2N 4O", "DDNNOOOO" albo "D D N N O O O O"."""
        compact = re.sub(r"\s+", "", spec.upper())
        if not compact or not re.fullmatch(f"(?:{_SPEC_RE.pattern})+", compact):
            raise ValueError(f"Nieprawidłowy zapis cyklu: {spec!r}")
        cycle: list[str] = []
        for token in _SPEC_RE.findall(compact):
            count = int(token[:-1]) if len(token) > 1 else 1
            cycle.extend(token[-1] * count)
        return cls(name, tuple(cycle))

    def __len__(self) -> int:
        return len(self.cycle)


@dataclass(frozen=True)
class Roster:
    """Wersja grafiku. Zmiana grafiku od dnia X = nowy Roster z valid_from=X,
    a poprzedni dostaje valid_to=X-1, więc historia nie jest przepisywana."""

    roster_id: str
    pattern: RotationPattern
    shift_types: tuple[ShiftType, ...]
    anchor: date  # dzień, w którym przypada pierwszy element cyklu
    tz: str  # strefa IANA, np. "Europe/London"
    valid_from: date
    valid_to: date | None = None

    def __post_init__(self) -> None:
        ZoneInfo(self.tz)  # rzuca wyjątek dla nieznanej strefy
        codes = [s.code for s in self.shift_types]
        if len(codes) != len(set(codes)):
            raise ValueError(f"Grafik {self.roster_id}: powtórzony kod zmiany")
        for code in set(self.pattern.cycle):
            self.shift_type(code)
        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError(f"Grafik {self.roster_id}: valid_to przed valid_from")

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.tz)

    def shift_type(self, code: str) -> ShiftType:
        for shift in self.shift_types:
            if shift.code == code:
                return shift
        if code == OFF:
            return OFF_SHIFT
        raise ValueError(f"Grafik {self.roster_id}: nieznany kod zmiany {code!r}")

    def covers(self, day: date) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day <= self.valid_to)

    def code_on(self, day: date) -> str:
        # Operator % w Pythonie daje wynik nieujemny, więc działa też dla dni przed kotwicą.
        return self.pattern.cycle[(day - self.anchor).days % len(self.pattern)]


@dataclass(frozen=True)
class Override:
    day: date
    code: str
    mode: OverrideMode = OverrideMode.REPLACE
    note: str = ""
    start: time | None = None  # własne godziny tylko na ten dzień (np. „zostaję do 20:00”, pół dnia urlopu)
    end: time | None = None
    ref: object = None  # identyfikator po stronie aplikacji (np. id w bazie), przekazywany do ShiftInstance

    def __post_init__(self) -> None:
        if (self.start is None) != (self.end is None):
            raise ValueError(f"Wyjątek {self.day}: podaj obie godziny albo żadnej")
        if self.start is not None and self.start == self.end:
            raise ValueError(f"Wyjątek {self.day}: początek i koniec są równe")


@dataclass(frozen=True)
class ShiftInstance:
    roster_id: str
    day: date  # dzień grafiku = dzień rozpoczęcia zmiany (nocka należy do dnia startu)
    shift: ShiftType
    start: datetime | None
    end: datetime | None
    source: Source
    note: str = ""
    ref: object = None

    @property
    def kind(self) -> Kind:
        return self.shift.kind

    @property
    def duration(self) -> timedelta:
        if self.start is None:
            return timedelta(0)
        # Odejmowanie dwóch datetime z tym samym tzinfo liczy czas "ścienny" i
        # ignoruje zmianę czasu, dlatego liczymy w UTC (nocka 25.10.2026 trwa 13 h).
        return self.end.astimezone(timezone.utc) - self.start.astimezone(timezone.utc)

    @property
    def worked(self) -> timedelta:
        """Czas pracy: długość minus przerwa niepłatna; dla urlopu, L4 i dyżuru zero."""
        if not self.shift.is_work:
            return timedelta(0)
        unpaid = timedelta(0) if self.shift.break_paid else timedelta(minutes=self.shift.break_minutes)
        return max(self.duration - unpaid, timedelta(0))
