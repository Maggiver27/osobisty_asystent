"""Szybkie dodawanie zadań tekstem (ZAD-60), PL i EN, bez AI.

„jutro 9 zadzwoń do Tomka p1 #Dom @telefon 15min energia:niska” → termin jutro 9:00, P1, projekt Dom,
etykieta telefon, szacunek 15 min, niska energia. Dodatkowo: „{20.10}” albo „deadline 20.10” (ostateczny
termin), „co 3 dni po ukończeniu”, „w każdy wolny dzień”, „po nockach”, „przed nockami”.
Daty, godziny i zwykłe powtarzanie rozpoznaje ten sam parser co kalendarz.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from . import quickadd, shifts
from . import tasks as T

ENERGY = {"niska": "low", "low": "low", "wysoka": "high", "high": "high"}
NIGHT = re.compile(r"^(n|noc\w*|night\w*)$", re.IGNORECASE)
DAY = re.compile(r"^(d|dzie[nń]\w*|day\w*)$", re.IGNORECASE)


def _is_night(row) -> bool:
    crosses = bool(row.start and row.end and row.end <= row.start)
    return row.kind == "work" and (crosses or bool(NIGHT.match(row.code) or NIGHT.match(row.name)))


def _is_day(row) -> bool:
    return row.kind == "work" and not _is_night(row) and (bool(row.start and row.start < "12:00") or bool(DAY.match(row.code) or DAY.match(row.name)))


def _shift_codes(db: Session, pattern: re.Pattern) -> tuple[int, list[str]] | None:
    """Kody nocek albo dniówek w moim grafiku (po godzinach zmiany, a gdy ich brak – po nazwie)."""
    test = _is_night if pattern is NIGHT else _is_day
    mine = [c for c in shifts.calendars(db) if c.owner == "me"]
    for calendar in mine:
        codes = [row.code for row in shifts.types_of(db, calendar.id) if test(row)]
        if codes:
            return calendar.id, codes
    return None


def parse(db: Session, text: str, now: datetime) -> dict:
    """Podgląd zadania: nic nie zapisuje."""
    recognized: list[dict] = []
    rest = " " + text.strip() + " "
    data: dict = {}
    problems: list[str] = []

    def cut(pattern: str, handler, flags=re.IGNORECASE):
        nonlocal rest
        while True:
            match = re.search(pattern, rest, flags)
            if not match or handler(match) is False:
                return
            rest = rest[: match.start()] + " " + rest[match.end() :]

    def priority(m):
        data["priority"] = int(m.group(1))
        recognized.append({"type": "priority", "text": m.group(0).strip()})

    cut(r"(?<!\S)(?:p|!!?)([1-4])(?!\S)", priority)

    projects = T.projects(db, include_archived=False)

    def project(m):
        name = (m.group(1) or m.group(2)).replace("_", " ").strip()
        match = next((p for p in projects if p.name.casefold() == name.casefold()), None)
        match = match or next((p for p in projects if p.name.casefold().startswith(name.casefold())), None)
        if match:
            data["project_id"] = match.id
        else:
            data["new_project"] = name
            problems.append(f"projekt „{name}” nie istnieje – zostanie utworzony")
        recognized.append({"type": "project", "text": m.group(0).strip()})

    cut(r'#(?:"([^"]+)"|([\w][\w-]*))', project)

    def label(m):
        data.setdefault("labels", []).append(m.group(1) or m.group(2))
        recognized.append({"type": "label", "text": m.group(0).strip()})

    cut(r'(?<!\S)@(?:"([^"]+)"|([\w][\w-]*))', label)

    def energy(m):
        data["energy"] = ENERGY[m.group(1).lower()]
        recognized.append({"type": "energy", "text": m.group(0).strip()})

    cut(r"\b(?:energia|energy):\s*(niska|wysoka|low|high)\b", energy)

    def deadline(m):
        inner = quickadd.parse(m.group(1) or m.group(2), now)
        if inner.day is None:
            return False
        data["deadline"] = inner.day.isoformat()
        recognized.append({"type": "deadline", "text": m.group(0).strip()})

    cut(r"\{([^}]+)\}|\bdeadline:?\s+(\S+(?:\s+(?:sty\w*|lut\w*|mar\w*|kwi\w*|maj\w*|cze\w*|lip\w*|sie\w*|wrz\w*|pa[zź]\w*|lis\w*|gru\w*))?)", deadline)

    def estimate(m):
        value = float(m.group(1).replace(",", "."))
        data["estimate_minutes"] = int(value * 60) if m.group(2).lower().startswith(("h", "g")) else int(value)
        recognized.append({"type": "estimate", "text": m.group(0).strip()})

    cut(r"(?<!\S)(\d+(?:[.,]\d+)?)\s*(h|godz\w*|min|m)(?!\S)", estimate)

    def from_done(m):
        data["repeat_from"] = "done"
        recognized.append({"type": "repeat", "text": m.group(0).strip()})

    cut(r"\b(?:po\s+ukończeniu|po\s+ukonczeniu|after\s+(?:completion|done))\b", from_done)

    def every_n(m):
        n, unit = int(m.group(1)), m.group(2).lower()
        freq = "DAILY" if unit.startswith(("d", "dn")) else "WEEKLY" if unit.startswith(("t", "w")) else "MONTHLY" if unit.startswith("m") else "YEARLY"
        data["rrule"] = f"FREQ={freq}" + (f";INTERVAL={n}" if n > 1 else "")
        recognized.append({"type": "repeat", "text": m.group(0).strip()})

    cut(r"\b(?:co|every)\s+(\d+)\s+(dni|dzień|dzien|days?|tygodnie|tygodni|tydzień|weeks?|miesiące|miesięcy|miesiecy|months?|lata|lat|years?)\b", every_n)

    def shift_rule(kind: str, pattern: re.Pattern | None):
        def handler(m):
            if pattern is None:
                mine = [c for c in shifts.calendars(db) if c.owner == "me"]
                if not mine:
                    problems.append("brak grafiku: powtarzanie wg grafiku pominięte")
                    return None
                data["shift_rule"] = {"calendar_id": mine[0].id, "on": "off", "codes": []}
            else:
                found = _shift_codes(db, pattern)
                if not found:
                    problems.append("nie znalazłem w grafiku takich zmian")
                    return None
                data["shift_rule"] = {"calendar_id": found[0], "on": kind, "codes": found[1]}
            recognized.append({"type": "repeat", "text": m.group(0).strip()})

        return handler

    cut(r"\b(?:w\s+każdy\s+wolny\s+dzień|w\s+kazdy\s+wolny\s+dzien|w\s+wolne\s+dni|on\s+(?:my\s+)?days\s+off|every\s+day\s+off)\b", shift_rule("off", None))
    cut(r"\b(?:po\s+nockach|po\s+nocce|after\s+nights?)\b", shift_rule("after", NIGHT))
    cut(r"\b(?:przed\s+nockami|przed\s+nocką|przed\s+nocka|before\s+nights?)\b", shift_rule("before", NIGHT))
    cut(r"\b(?:w\s+dni\s+nocek|na\s+nockach|on\s+nights)\b", shift_rule("codes", NIGHT))
    cut(r"\b(?:w\s+dniówki|w\s+dniowki|on\s+day\s+shifts)\b", shift_rule("codes", DAY))
    cut(r"\b(?:pierwszego\s+dnia\s+dniówek|first\s+day\s+shift)\b", shift_rule("first", DAY))

    parsed = quickadd.parse(rest, now)
    recognized.extend(r for r in parsed.recognized if r["type"] in ("date", "time", "repeat"))
    if parsed.rrule and "rrule" not in data and "shift_rule" not in data:
        data["rrule"] = parsed.rrule
    day = parsed.day
    if day is None and data.get("shift_rule"):
        day = T.first_shift_day(db, data["shift_rule"], now.date())  # np. najbliższy wolny dzień
    if day is None and data.get("rrule"):
        day = now.date()  # (cykl wg grafiku dostaje pierwszy pasujący dzień przy zapisie)
    if day is None and parsed.start is not None:
        day = now.date() if parsed.start > now.time() else now.date() + timedelta(days=1)
    if day is not None:
        data["due"] = day.isoformat() + (f"T{parsed.start.strftime('%H:%M')}:00" if parsed.start else "")
    if parsed.minutes and "estimate_minutes" not in data:
        data["estimate_minutes"] = parsed.minutes
    if parsed.location:
        data.setdefault("labels", []).append(parsed.location)
    data["title"] = parsed.summary
    if not data["title"]:
        problems.append("brak tytułu")
    return {"task": data, "recognized": recognized, "problems": problems}


def create_from_text(db: Session, text: str, now: datetime, defaults: dict | None = None, source: str = "user"):
    preview = parse(db, text, now)
    data = {**(defaults or {}), **preview["task"]}
    new_project = data.pop("new_project", None)
    if new_project and not data.get("project_id"):
        data["project_id"] = T.create_project(db, {"name": new_project}, source).id
    return T.create_task(db, data, source), preview
