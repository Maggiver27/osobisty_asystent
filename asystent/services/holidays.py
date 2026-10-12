"""Święta: Anglia i Walia (gov.uk + algorytm zapasowy) oraz Polska (algorytm).

Algorytm działa bez internetu. Gdy serwer ma internet, dane gov.uk (z wyjątkowymi dniami,
np. dodatkowymi świętami królewskimi) zastępują algorytm dla lat, które obejmują.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import httpx

GOV_UK_URL = "https://www.gov.uk/bank-holidays.json"
REGIONS = ("england-and-wales", "poland")


@dataclass(frozen=True)
class Holiday:
    day: date
    name_pl: str
    name_en: str
    region: str

    def as_dict(self) -> dict:
        return {"date": self.day.isoformat(), "name_pl": self.name_pl, "name_en": self.name_en, "region": self.region}


def easter(year: int) -> date:
    """Niedziela Wielkanocna (algorytm Meeusa/Jonesa/Butchera, kalendarz gregoriański)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _first_monday(year: int, month: int) -> date:
    d = date(year, month, 1)
    return d + timedelta(days=(7 - d.weekday()) % 7)


def _last_monday(year: int, month: int) -> date:
    d = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return d - timedelta(days=d.weekday())


def england_wales(year: int) -> list[Holiday]:
    region = "england-and-wales"
    new_year = date(year, 1, 1)
    if new_year.weekday() >= 5:
        new_year += timedelta(days=7 - new_year.weekday())
    e = easter(year)
    days = [
        (new_year, "Nowy Rok", "New Year's Day"),
        (e - timedelta(days=2), "Wielki Piątek", "Good Friday"),
        (e + timedelta(days=1), "Poniedziałek Wielkanocny", "Easter Monday"),
        (_first_monday(year, 5), "Majowe święto bankowe", "Early May bank holiday"),
        (_last_monday(year, 5), "Wiosenne święto bankowe", "Spring bank holiday"),
        (_last_monday(year, 8), "Letnie święto bankowe", "Summer bank holiday"),
    ]
    christmas, boxing = date(year, 12, 25), date(year, 12, 26)
    if christmas.weekday() == 5:  # sobota: zastępcze pon i wt
        christmas, boxing = date(year, 12, 27), date(year, 12, 28)
    elif christmas.weekday() == 6:  # niedziela: drugi dzień w pon, zastępcze Boże Narodzenie we wt
        christmas, boxing = date(year, 12, 27), date(year, 12, 26)
    elif boxing.weekday() == 5:  # 26.12 w sobotę: zastępczy poniedziałek
        boxing = date(year, 12, 28)
    days += [(christmas, "Boże Narodzenie", "Christmas Day"), (boxing, "Drugi dzień świąt", "Boxing Day")]
    return sorted((Holiday(d, pl, en, region) for d, pl, en in days), key=lambda h: h.day)


def poland(year: int) -> list[Holiday]:
    region = "poland"
    e = easter(year)
    days = [
        (date(year, 1, 1), "Nowy Rok", "New Year's Day"),
        (date(year, 1, 6), "Trzech Króli", "Epiphany"),
        (e, "Wielkanoc", "Easter Sunday"),
        (e + timedelta(days=1), "Poniedziałek Wielkanocny", "Easter Monday"),
        (date(year, 5, 1), "Święto Pracy", "Labour Day"),
        (date(year, 5, 3), "Święto Konstytucji 3 Maja", "Constitution Day"),
        (e + timedelta(days=49), "Zielone Świątki", "Pentecost"),
        (e + timedelta(days=60), "Boże Ciało", "Corpus Christi"),
        (date(year, 8, 15), "Wniebowzięcie NMP", "Assumption Day"),
        (date(year, 11, 1), "Wszystkich Świętych", "All Saints' Day"),
        (date(year, 11, 11), "Święto Niepodległości", "Independence Day"),
        (date(year, 12, 25), "Boże Narodzenie", "Christmas Day"),
        (date(year, 12, 26), "Drugi dzień świąt", "Second Day of Christmas"),
    ]
    if year >= 2025:  # Wigilia dniem wolnym od 2025 r.
        days.append((date(year, 12, 24), "Wigilia", "Christmas Eve"))
    return sorted((Holiday(d, pl, en, region) for d, pl, en in days), key=lambda h: h.day)


@dataclass
class HolidayService:
    cache_file: Path
    url: str = GOV_UK_URL
    transport: httpx.BaseTransport | None = None
    _gov: dict[int, list[Holiday]] | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _load_cache(self) -> dict[int, list[Holiday]]:
        with self._lock:
            if self._gov is None:
                self._gov = {}
                if self.cache_file.exists():
                    try:
                        self._gov = _parse_gov(json.loads(self.cache_file.read_text(encoding="utf-8")))
                    except (ValueError, KeyError):
                        self._gov = {}
            return self._gov

    def refresh(self) -> bool:
        """Pobiera aktualne święta z gov.uk; bez internetu zostaje algorytm/ostatnia kopia."""
        try:
            with httpx.Client(timeout=10, transport=self.transport) as client:
                response = client.get(self.url)
                response.raise_for_status()
                raw = response.json()
            parsed = _parse_gov(raw)
        except (httpx.HTTPError, ValueError, KeyError):
            return False
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self.cache_file.write_text(json.dumps(raw), encoding="utf-8")
        with self._lock:
            self._gov = parsed
        return True

    def year(self, year: int, region: str) -> list[Holiday]:
        if region == "poland":
            return poland(year)
        if region == "england-and-wales":
            return self._load_cache().get(year) or england_wales(year)
        raise ValueError(f"nieznany region świąt: {region}")

    def between(self, start: date, end: date, regions: tuple[str, ...] | list[str]) -> list[Holiday]:
        found = []
        for region in regions:
            for year in range(start.year, end.year + 1):
                found += [h for h in self.year(year, region) if start <= h.day <= end]
        return sorted(found, key=lambda h: (h.day, h.region))


def _parse_gov(raw: dict) -> dict[int, list[Holiday]]:
    by_year: dict[int, list[Holiday]] = {}
    pl_names = {h.name_en: h.name_pl for h in england_wales(2026)}
    for event in raw["england-and-wales"]["events"]:
        day = date.fromisoformat(event["date"])
        title = event["title"].replace("’", "'")
        base = title.split(" (")[0]
        by_year.setdefault(day.year, []).append(Holiday(day, pl_names.get(base, title), title, "england-and-wales"))
    return by_year
