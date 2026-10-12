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


@dataclass(frozen=True)
class ShiftType:
    code: str
    name: str
    start: time | None = None
    end: time | None = None
    break_minutes: int = 0

    def __post_init__(self) -> None:
        if not _CODE_RE.fullmatch(self.code):
            raise ValueError(f"Kod zmiany musi być jedną wielką literą: {self.code!r}")
        if (self.start is None) != (self.end is None):
            raise ValueError(f"Zmiana {self.code}: podaj obie godziny albo żadnej")
        if self.start is not None and self.start == self.end:
            raise ValueError(f"Zmiana {self.code}: początek i koniec są równe")
        if self.break_minutes < 0:
            raise ValueError(f"Zmiana {self.code}: przerwa nie może być ujemna")

    @property
    def is_work(self) -> bool:
        return self.start is not None

    @property
    def crosses_midnight(self) -> bool:
        return self.is_work and self.end <= self.start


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


@dataclass(frozen=True)
class ShiftInstance:
    roster_id: str
    day: date  # dzień grafiku = dzień rozpoczęcia zmiany (nocka należy do dnia startu)
    shift: ShiftType
    start: datetime | None
    end: datetime | None
    source: Source
    note: str = ""

    @property
    def duration(self) -> timedelta:
        if self.start is None:
            return timedelta(0)
        # Odejmowanie dwóch datetime z tym samym tzinfo liczy czas "ścienny" i
        # ignoruje zmianę czasu, dlatego liczymy w UTC (nocka 25.10.2026 trwa 13 h).
        return self.end.astimezone(timezone.utc) - self.start.astimezone(timezone.utc)

    @property
    def worked(self) -> timedelta:
        return max(self.duration - timedelta(minutes=self.shift.break_minutes), timedelta(0))
