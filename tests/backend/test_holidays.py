import json
from datetime import date

import httpx

from asystent.services.holidays import HolidayService, easter, england_wales, poland


def test_easter_known_years():
    assert easter(2024) == date(2024, 3, 31)
    assert easter(2026) == date(2026, 4, 5)
    assert easter(2027) == date(2027, 3, 28)
    assert easter(2038) == date(2038, 4, 25)


def test_england_wales_2026_matches_gov_uk():
    days = [h.day for h in england_wales(2026)]
    assert days == [
        date(2026, 1, 1),
        date(2026, 4, 3),
        date(2026, 4, 6),
        date(2026, 5, 4),
        date(2026, 5, 25),
        date(2026, 8, 31),
        date(2026, 12, 25),
        date(2026, 12, 28),  # 26.12 w sobotę: zastępczy poniedziałek
    ]


def test_substitute_days():
    # 2022: Boże Narodzenie w niedzielę -> drugi dzień 26.12 (pon), zastępcze 27.12 (wt)
    assert {h.day for h in england_wales(2022) if h.day.month == 12} == {date(2022, 12, 26), date(2022, 12, 27)}
    # 2021: Boże Narodzenie w sobotę -> 27 i 28.12
    assert {h.day for h in england_wales(2021) if h.day.month == 12} == {date(2021, 12, 27), date(2021, 12, 28)}
    # 2028: Nowy Rok w sobotę -> poniedziałek 3.01
    assert england_wales(2028)[0].day == date(2028, 1, 3)


def test_poland_2026():
    days = {h.day: h.name_pl for h in poland(2026)}
    assert days[date(2026, 6, 4)] == "Boże Ciało"
    assert days[date(2026, 12, 24)] == "Wigilia"
    assert len(days) == 14
    assert date(2024, 12, 24) not in {h.day for h in poland(2024)}


def test_gov_uk_overrides_algorithm(tmp_path):
    raw = {
        "england-and-wales": {
            "division": "england-and-wales",
            "events": [
                {"title": "New Year’s Day", "date": "2026-01-01", "notes": "", "bunting": True},
                {"title": "Extra royal holiday", "date": "2026-06-08", "notes": "", "bunting": True},
            ],
        }
    }
    service = HolidayService(tmp_path / "uk.json", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=raw)))
    assert service.refresh() is True
    names = {h.day: h.name_pl for h in service.year(2026, "england-and-wales")}
    assert names == {date(2026, 1, 1): "Nowy Rok", date(2026, 6, 8): "Extra royal holiday"}
    # Rok bez danych gov.uk -> algorytm; kopia na dysku przetrwa restart.
    assert len(service.year(2030, "england-and-wales")) == 8
    again = HolidayService(tmp_path / "uk.json")
    assert len(again.year(2026, "england-and-wales")) == 2
    assert json.loads((tmp_path / "uk.json").read_text(encoding="utf-8"))["england-and-wales"]


def test_offline_falls_back_to_algorithm(tmp_path):
    def offline(request):
        raise httpx.ConnectError("brak sieci", request=request)

    service = HolidayService(tmp_path / "uk.json", transport=httpx.MockTransport(offline))
    assert service.refresh() is False
    found = service.between(date(2026, 12, 20), date(2027, 1, 7), ["england-and-wales", "poland"])
    assert [(h.day.isoformat(), h.region) for h in found][:2] == [("2026-12-24", "poland"), ("2026-12-25", "england-and-wales")]
