"""Wiersz poleceń: wygeneruj grafik, pokaż go i opcjonalnie zapisz do .ics.

Przykład (4 na 4: 2 dni, 2 noce, 4 wolne):
    python -m shift_planner --pattern 4na4-dn --anchor 2026-10-14 \\
        --shift D=06:00-18:00/30 --shift N=18:00-06:00/30 \\
        --to 2027-01-31 --ics grafik.ics
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

from .ics import to_ics
from .models import Kind, Override, OverrideMode, Roster, ShiftType
from .rotation import expand, rest_violations, summarize
from .templates import TEMPLATES, resolve

WEEKDAYS = ["pon", "wt", "śr", "czw", "pt", "sob", "nd"]
DEFAULT_NAMES = {"D": "Zmiana dzienna", "N": "Zmiana nocna"}
# Rodzaje dni bez pracy dostępne zawsze, np. do --swap 2026-12-24=U.
LEAVE_TYPES = (ShiftType("U", "Urlop", kind=Kind.LEAVE), ShiftType("C", "L4 / chorobowe", kind=Kind.SICK))
_SHIFT_RE = re.compile(r"([A-Z])=(\d{1,2}:\d{2})-(\d{1,2}:\d{2})(?:/(\d+))?")


def _shift(value: str) -> ShiftType:
    match = _SHIFT_RE.fullmatch(value.strip().upper())
    if not match:
        raise argparse.ArgumentTypeError(f"oczekiwano KOD=GG:MM-GG:MM[/przerwa_min], np. D=06:00-18:00/30, a jest {value!r}")
    code, start, end, brk = match.groups()
    return ShiftType(
        code,
        DEFAULT_NAMES.get(code, f"Zmiana {code}"),
        time.fromisoformat(start.zfill(5)),
        time.fromisoformat(end.zfill(5)),
        int(brk or 0),
    )


def _override(mode: OverrideMode):
    def parse(value: str) -> Override:
        day, sep, code = value.partition("=")
        if not sep:
            raise argparse.ArgumentTypeError(f"oczekiwano RRRR-MM-DD=KOD, a jest {value!r}")
        return Override(date.fromisoformat(day), code.strip().upper(), mode)

    return parse


def _hours(delta: timedelta) -> str:
    minutes = int(delta.total_seconds()) // 60
    return f"{minutes // 60}:{minutes % 60:02d} h"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m shift_planner", description="Grafik zmianowy (np. 4 na 4).")
    parser.add_argument("--pattern", help="klucz gotowego wzorca (--list-templates) albo własny cykl, np. '2D 2N 4O'")
    parser.add_argument("--anchor", type=date.fromisoformat, help="dzień, w którym zaczyna się cykl (RRRR-MM-DD)")
    parser.add_argument("--shift", type=_shift, action="append", default=[], help="definicja zmiany, np. D=06:00-18:00/30")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, help="początek zakresu (domyślnie --anchor)")
    parser.add_argument("--to", dest="end", type=date.fromisoformat, help="koniec zakresu (domyślnie 4 tygodnie)")
    parser.add_argument("--tz", default="Europe/London", help="strefa IANA (domyślnie Europe/London)")
    parser.add_argument("--swap", type=_override(OverrideMode.REPLACE), action="append", default=[], help="zamiana dnia, np. 2026-10-20=O albo =U (urlop)")
    parser.add_argument("--extra", type=_override(OverrideMode.ADD), action="append", default=[], help="dodatkowa zmiana (nadgodziny), np. 2026-10-22=D")
    parser.add_argument("--ics", type=Path, help="zapisz zmiany do pliku .ics (import do Google Calendar)")
    parser.add_argument("--list-templates", action="store_true", help="pokaż gotowe wzorce")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_templates:
        for key, (name, cycle) in TEMPLATES.items():
            print(f"{key:10} {cycle:28} {name}")
        return 0
    if not args.pattern or not args.anchor:
        parser.error("podaj --pattern i --anchor (albo --list-templates)")

    start = args.start or args.anchor
    end = args.end or start + timedelta(days=27)
    try:
        pattern = resolve(args.pattern)
        roster = Roster("grafik", pattern, tuple(args.shift) + LEAVE_TYPES, args.anchor, args.tz, valid_from=min(start, args.anchor))
        shifts = expand([roster], start, end, args.swap + args.extra)
    except ZoneInfoNotFoundError:
        print(f"Błąd: nieznana strefa czasowa {args.tz!r}. Na Windows zainstaluj bazę stref: py -m pip install tzdata", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 2

    print(f"Grafik {start:%d.%m.%Y} – {end:%d.%m.%Y} ({args.tz}), wzorzec: {pattern.name}")
    for item in shifts:
        line = f"{WEEKDAYS[item.day.weekday()]:>3} {item.day:%d.%m}  {item.shift.code}  {item.shift.name:16}"
        if item.start is not None:
            line += f" {item.start:%H:%M}–{item.end:%H:%M}  {_hours(item.worked)}"
        if item.source == "override":
            line += "  [wyjątek]"
        print(line)

    summary = summarize(shifts)
    counts = ", ".join(f"{code}: {n}" for code, n in sorted(summary.days_by_code.items()))
    print(f"\nRazem: {summary.shifts} zmian, {_hours(summary.worked)} pracy ({counts})")
    for violation in rest_violations(shifts):
        print(f"Uwaga: tylko {_hours(violation.rest)} odpoczynku między {violation.before.day:%d.%m} a {violation.after.day:%d.%m}")

    if args.ics:
        args.ics.write_text(to_ics(shifts), encoding="utf-8", newline="")
        print(f"Zapisano {args.ics}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
