"""Eksport zmian do pliku iCalendar (RFC 5545) do importu w Google/Apple/Outlook.

Czasy zapisujemy w UTC (sufiks Z), więc plik nie potrzebuje bloku VTIMEZONE,
a kalendarz docelowy sam pokaże je w lokalnej strefie.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone

from .models import ShiftInstance

PRODID = "-//osobisty_asystent//shift_planner//PL"


def _utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """Łamie linie dłuższe niż 75 bajtów, nie rozcinając znaków UTF-8."""
    parts, current, size = [], "", 0
    for char in line:
        width = len(char.encode("utf-8"))
        limit = 75 if not parts else 74  # linia kontynuacji zaczyna się spacją
        if size + width > limit:
            parts.append(current)
            current, size = "", 0
        current += char
        size += width
    parts.append(current)
    return [parts[0]] + [" " + p for p in parts[1:]]


def to_ics(instances: Iterable[ShiftInstance], calendar_name: str = "Grafik", now: datetime | None = None) -> str:
    stamp = _utc(now or datetime.now(timezone.utc))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_escape(calendar_name)}",
    ]
    seen: Counter[str] = Counter()
    for shift in instances:
        if not shift.shift.is_work:
            continue
        # Stały UID: ponowny eksport tego samego dnia daje to samo zdarzenie.
        base = f"{shift.roster_id}-{shift.day:%Y%m%d}-{shift.source}-{shift.shift.code}"
        seen[base] += 1
        uid = base if seen[base] == 1 else f"{base}-{seen[base]}"
        summary = shift.shift.name if not shift.note else f"{shift.shift.name} ({shift.note})"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}@osobisty-asystent",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_utc(shift.start)}",
            f"DTEND:{_utc(shift.end)}",
            f"SUMMARY:{_escape(summary)}",
            "TRANSP:OPAQUE",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(folded + "\r\n" for line in lines for folded in _fold(line))
