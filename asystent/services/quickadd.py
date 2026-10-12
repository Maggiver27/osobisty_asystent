"""Szybkie dodawanie wydarzeń tekstem, po polsku i angielsku, bez AI.

Przykłady: „jutro 15 dentysta 30 min”, „co drugi wtorek 18 siłownia”, „pt 9:30 call z Markiem #praca”,
„24.12 cały dzień Wigilia”, „od 24 do 31 grudnia urlop”, „tomorrow 3pm dentist”, „every other tue 6pm gym”.
Wynik to podgląd: nic nie jest zapisywane, dopóki go nie zatwierdzisz.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

WEEKDAYS = {
    # polski (z odmianą „w środę”, „w sobotę”, „w niedzielę”) i angielski
    "pon": 0, "poniedziałek": 0, "poniedzialek": 0, "pn": 0, "mon": 0, "monday": 0,
    "wt": 1, "wto": 1, "wtorek": 1, "tue": 1, "tues": 1, "tuesday": 1,
    "śr": 2, "sr": 2, "śro": 2, "środa": 2, "środę": 2, "sroda": 2, "srode": 2, "wed": 2, "wednesday": 2,
    "czw": 3, "czwartek": 3, "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "pt": 4, "pią": 4, "piątek": 4, "piatek": 4, "fri": 4, "friday": 4,
    "sob": 5, "sobota": 5, "sobotę": 5, "sobote": 5, "sat": 5, "saturday": 5,
    "nd": 6, "ndz": 6, "niedz": 6, "niedziela": 6, "niedzielę": 6, "niedziele": 6, "sun": 6, "sunday": 6,
}  # fmt: skip
BYDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
MONTHS = {
    "sty": 1, "stycznia": 1, "styczeń": 1, "jan": 1, "january": 1,
    "lut": 2, "lutego": 2, "luty": 2, "feb": 2, "february": 2,
    "mar": 3, "marca": 3, "marzec": 3, "march": 3,
    "kwi": 4, "kwietnia": 4, "kwiecień": 4, "apr": 4, "april": 4,
    "maj": 5, "maja": 5, "may": 5,
    "cze": 6, "czerwca": 6, "czerwiec": 6, "jun": 6, "june": 6,
    "lip": 7, "lipca": 7, "lipiec": 7, "jul": 7, "july": 7,
    "sie": 8, "sierpnia": 8, "sierpień": 8, "aug": 8, "august": 8,
    "wrz": 9, "września": 9, "wrzesień": 9, "sep": 9, "sept": 9, "september": 9,
    "paź": 10, "paz": 10, "października": 10, "październik": 10, "oct": 10, "october": 10,
    "lis": 11, "listopada": 11, "listopad": 11, "nov": 11, "november": 11,
    "gru": 12, "grudnia": 12, "grudzień": 12, "dec": 12, "december": 12,
}  # fmt: skip
WD = "|".join(sorted(map(re.escape, WEEKDAYS), key=len, reverse=True))
MON = "|".join(sorted(map(re.escape, MONTHS), key=len, reverse=True))
NUM_WORDS = {"drugi": 2, "drugą": 2, "drugie": 2, "trzeci": 3, "trzecią": 3, "other": 2, "second": 2, "third": 3}
FILLERS = {"o", "w", "we", "at", "on", "the", "przez", "for", "na", "godz", "godz.", "dnia", "-", "–"}


@dataclass
class Parsed:
    summary: str = ""
    day: date | None = None
    last_day: date | None = None  # zakres całodniowy „od … do …”
    start: time | None = None
    end: time | None = None
    minutes: int | None = None
    all_day: bool = False
    rrule: str | None = None
    tags: list[str] = field(default_factory=list)
    location: str = ""
    from_weekday: bool = False  # „pon 10”: jeśli dziś poniedziałek i 10:00 minęła, chodzi o następny tydzień
    recognized: list[dict] = field(default_factory=list)

    def note(self, kind: str, text: str) -> None:
        self.recognized.append({"type": kind, "text": text.strip()})


def _cut(text: str, pattern: str, handler, flags=re.IGNORECASE) -> str:
    """Znajduje wzorzec, przekazuje dopasowanie i wycina je z tekstu."""
    match = re.search(pattern, text, flags)
    if not match:
        return text
    if handler(match) is False:
        return text
    # spacje z obu stron zostają: wzorce kończą się na (?=\s), więc słowo na końcu też musi być „przed spacją”
    return " " + (text[: match.start()] + " " + text[match.end() :]).strip() + " "


def _hour(h: str, m: str | None, ampm: str | None) -> time | None:
    hour, minute = int(h), int(m or 0)
    if ampm:
        ampm = ampm.lower()
        if hour == 12:
            hour = 0 if ampm == "am" else 12
        elif ampm == "pm":
            hour += 12
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return time(hour, minute)


def _next_weekday(today: date, weekday: int, include_today: bool = True) -> date:
    days = (weekday - today.weekday()) % 7
    if days == 0 and not include_today:
        days = 7
    return today + timedelta(days=days)


def _year_for(today: date, month: int, day: int, year: str | None) -> date:
    if year:
        y = int(year)
        return date(y + 2000 if y < 100 else y, month, day)
    candidate = date(today.year, month, day)
    return candidate if candidate >= today - timedelta(days=1) else date(today.year + 1, month, day)


def parse(text: str, now: datetime) -> Parsed:
    """`now` – teraz w strefie użytkownika (bez znaczenia, czy ze strefą)."""
    today = now.date()
    p = Parsed()
    rest = " " + text.strip() + " "

    # #tagi (kategoria) i @miejsce
    def tag(m):
        p.tags.append(m.group(1))
        p.note("category", m.group(0))

    while re.search(r"#(\w[\w-]*)", rest):
        rest = _cut(rest, r"#(\w[\w-]*)", tag)

    def place(m):
        p.location = (m.group(1) or m.group(2)).strip()
        p.note("location", m.group(0))

    rest = _cut(rest, r'@(?:"([^"]+)"|(\S+))', place)

    # powtarzanie
    def every_nth(m):
        token = m.group(1).lower()
        n = int(token) if token.isdigit() else NUM_WORDS.get(token, 2)
        p.rrule = f"FREQ=WEEKLY;INTERVAL={n};BYDAY={BYDAY[WEEKDAYS[m.group(2).lower()]]}"
        p.day = p.day or _next_weekday(today, WEEKDAYS[m.group(2).lower()])
        p.note("repeat", m.group(0))

    rest = _cut(rest, rf"\b(?:co|every)\s+(drug[iąe]|trzeci[ą]?|other|second|third|\d+)\s+({WD})\b", every_nth)

    def every_weekday(m):
        names = re.findall(WD, m.group(1), re.IGNORECASE)
        days = sorted({WEEKDAYS[n.lower()] for n in names})
        p.rrule = "FREQ=WEEKLY;BYDAY=" + ",".join(BYDAY[d] for d in days)
        p.day = p.day or min(_next_weekday(today, d) for d in days)
        p.note("repeat", m.group(0))

    rest = _cut(rest, rf"\b(?:w\s+każd[ąey]|w\s+kazd[aey]|co|every|each)\s+((?:{WD})(?:\s*(?:,|i|and)\s*(?:{WD}))*)\b", every_weekday)

    simple = [
        (r"\b(?:w\s+dni\s+robocze|weekdays|every\s+weekday)\b", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
        (r"\b(?:codziennie|co\s+dzień|co\s+dzien|every\s+day|daily)\b", "FREQ=DAILY"),
        (r"\b(?:co\s+tydzień|co\s+tydzien|every\s+week|weekly)\b", "FREQ=WEEKLY"),
        (r"\b(?:co\s+dwa\s+tygodnie|every\s+(?:two|2)\s+weeks|biweekly|fortnightly)\b", "FREQ=WEEKLY;INTERVAL=2"),
        (r"\b(?:co\s+miesiąc|co\s+miesiac|every\s+month|monthly)\b", "FREQ=MONTHLY"),
        (r"\b(?:co\s+rok|co\s+roku|every\s+year|yearly|annually)\b", "FREQ=YEARLY"),
    ]
    for pattern, rule in simple:
        if p.rrule:
            break

        def set_rule(m, rule=rule):
            p.rrule = rule
            p.note("repeat", m.group(0))

        rest = _cut(rest, pattern, set_rule)

    # cały dzień
    def all_day(m):
        p.all_day = True
        p.note("all_day", m.group(0))

    rest = _cut(rest, r"\b(?:cały\s+dzień|caly\s+dzien|całodniowe|całodniowy|all[\s-]day)\b", all_day)

    # zakres dat „od 24 do 31 grudnia”, „24-31.12”, „from dec 24 to 31”
    def day_range(m):
        month = MONTHS[m.group(3).lower()] if m.group(3) else int(m.group(4))
        try:
            last = _year_for(today, month, int(m.group(2)), None)
            first_month = last if int(m.group(1)) <= last.day else (last.replace(day=1) - timedelta(days=1))  # „od 28 do 3 stycznia”
            first = first_month.replace(day=int(m.group(1)))
        except ValueError:
            return False
        p.day, p.last_day, p.all_day = first, last, True
        p.note("date", m.group(0))

    rest = _cut(rest, rf"\b(?:od\s+|from\s+)?(\d{{1,2}})\s*(?:do|to|-|–)\s*(\d{{1,2}})(?:\s+({MON})\b|\.(\d{{1,2}})\b)", day_range)

    # długość
    def duration(m):
        value = float(m.group(1).replace(",", "."))
        unit = m.group(2).lower()
        p.minutes = int(value * 60) if unit.startswith(("h", "g")) else int(value)
        p.note("duration", m.group(0))

    rest = _cut(rest, r"\b(?:przez\s+|for\s+)?(\d+(?:[.,]\d+)?)\s*(h|godz\w*|godzin\w*|hours?|hrs?|min\w*|m)\b", duration)

    # godziny: zakres „15-16:30”, „9:30–11”, potem pojedyncza
    def time_range(m):
        a = _hour(m.group(1), m.group(2), m.group(3) or m.group(6))
        b = _hour(m.group(4), m.group(5), m.group(6))
        if a is None or b is None:
            return False
        p.start, p.end = a, b
        p.note("time", m.group(0))

    rest = _cut(rest, r"\b(?:o\s+|at\s+|od\s+|from\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:-|–|do|to|until)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?(?=\s)", time_range)

    def single_time(m):
        value = _hour(m.group(1), m.group(2), m.group(3))
        if value is None:
            return False
        p.start = value
        p.note("time", m.group(0))

    if p.start is None:
        rest = _cut(rest, r"\b(?:o\s+|at\s+|godz\.?\s+)(\d{1,2})(?::(\d{2}))?\s*(am|pm)?(?=\s)", single_time)
    if p.start is None:
        rest = _cut(rest, r"\b(\d{1,2}):(\d{2})\s*(am|pm)?(?=\s)", single_time)
    if p.start is None:
        rest = _cut(rest, r"\b(\d{1,2})()\s*(am|pm)(?=\s)", single_time)

    # daty
    def iso(m):
        p.day = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        p.note("date", m.group(0))

    if p.day is None:
        rest = _cut(rest, r"\b(\d{4})-(\d{2})-(\d{2})\b", iso)

    def numeric(m):
        try:
            p.day = _year_for(today, int(m.group(2)), int(m.group(1)), m.group(3))
        except ValueError:
            return False
        p.note("date", m.group(0))

    if p.day is None:
        rest = _cut(rest, r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?\b", numeric)

    def named(m):
        day, month = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        try:
            p.day = _year_for(today, MONTHS[month.lower()], int(day), m.group(5))
        except ValueError:
            return False
        p.note("date", m.group(0))

    if p.day is None:
        rest = _cut(rest, rf"\b(?:(\d{{1,2}})\s+({MON})|({MON})\s+(\d{{1,2}}))(?:\s+(\d{{4}}))?\b", named)

    relative = [
        (r"\b(?:dziś|dzis|dzisiaj|today)\b", 0),
        (r"\b(?:pojutrze|day\s+after\s+tomorrow)\b", 2),
        (r"\b(?:jutro|tomorrow)\b", 1),
    ]
    for pattern, offset in relative:
        if p.day is not None:
            break

        def rel(m, offset=offset):
            p.day = today + timedelta(days=offset)
            p.note("date", m.group(0))

        rest = _cut(rest, pattern, rel)

    def in_days(m):
        n = int(m.group(1)) if m.group(1) else 1
        unit = m.group(2).lower()
        p.day = today + timedelta(days=n * (7 if unit.startswith(("tydz", "tyg", "week")) else 1))
        p.note("date", m.group(0))

    if p.day is None:
        rest = _cut(rest, r"\b(?:za|in)\s+(\d+)?\s*(dni|dzień|dzien|days?|tydzień|tydzien|tygodnie|tygodni|weeks?)\b", in_days)

    def weekday(m):
        target = WEEKDAYS[m.group(2).lower()]
        if m.group(1):  # „przyszły piątek” / „next Friday” = piątek w przyszłym tygodniu
            p.day = _next_weekday(today, target, include_today=False)
            if p.day.isocalendar()[:2] == today.isocalendar()[:2]:
                p.day += timedelta(days=7)
        else:
            p.day = _next_weekday(today, target, include_today=p.start is None or p.start > now.time())
            p.from_weekday = True
        p.note("date", m.group(0))

    if p.day is None:
        rest = _cut(rest, rf"\b(?:(next|przyszł[ya]|przyszl[ya])\s+)?({WD})\.?(?=\s)", weekday)

    # samotna liczba po dacie = godzina („jutro 15 dentysta”)
    if p.start is None and not p.all_day:
        rest = _cut(rest, r"(?:^|\s)(\d{1,2})()()(?=\s)", single_time)
    if p.from_weekday and p.day == today and p.start is not None and p.start <= now.time():
        p.day += timedelta(days=7)

    words = [w for w in rest.split() if w.lower() not in FILLERS]
    p.summary = " ".join(words).strip(" ,.-")
    return p


def to_event(p: Parsed, now: datetime, default_minutes: int = 60) -> dict:
    """Wynik parsowania → dane wydarzenia (bez kalendarza i kategorii)."""
    day = p.day or (now.date() if p.start is None or p.start > now.time() else now.date() + timedelta(days=1))
    if p.all_day or (p.start is None and p.minutes is None):
        last = p.last_day or day
        if p.minutes and p.minutes >= 24 * 60:
            last = day + timedelta(days=p.minutes // (24 * 60) - 1)
        return {"summary": p.summary, "all_day": True, "start": day.isoformat(), "end": (last + timedelta(days=1)).isoformat(), "rrule": p.rrule, "location": p.location}
    start = datetime.combine(day, p.start or time(9, 0))
    if p.end is not None:
        end = datetime.combine(day, p.end)
        if end <= start:
            end += timedelta(days=1)  # „22-6” kończy się następnego dnia
    else:
        end = start + timedelta(minutes=p.minutes or default_minutes)
    return {
        "summary": p.summary,
        "all_day": False,
        "start": start.isoformat(timespec="seconds"),
        "end": end.isoformat(timespec="seconds"),
        "rrule": p.rrule,
        "location": p.location,
    }
