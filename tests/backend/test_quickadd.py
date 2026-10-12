from datetime import datetime

import pytest

from asystent.services.quickadd import parse, to_event

NOW = datetime(2026, 10, 12, 14, 0)  # poniedziałek 14:00


def event(text: str) -> dict:
    return to_event(parse(text, NOW), NOW)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("jutro 15 dentysta 30 min", {"summary": "dentysta", "start": "2026-10-13T15:00:00", "end": "2026-10-13T15:30:00"}),
        ("pt 9:30 call z Markiem #praca", {"summary": "call z Markiem", "start": "2026-10-16T09:30:00", "end": "2026-10-16T10:30:00"}),
        ("co drugi wtorek 18 siłownia", {"summary": "siłownia", "start": "2026-10-13T18:00:00", "rrule": "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"}),
        ("w każdą środę i piątek o 7 bieganie", {"summary": "bieganie", "start": "2026-10-14T07:00:00", "rrule": "FREQ=WEEKLY;BYDAY=WE,FR"}),
        ("24.12 cały dzień Wigilia", {"summary": "Wigilia", "all_day": True, "start": "2026-12-24", "end": "2026-12-25"}),
        ("od 24 do 31 grudnia urlop", {"summary": "urlop", "all_day": True, "start": "2026-12-24", "end": "2027-01-01"}),
        ("od 28 do 3 stycznia narty", {"summary": "narty", "start": "2026-12-28", "end": "2027-01-04"}),
        ("dziś 22-6 nocka u mamy", {"summary": "nocka u mamy", "start": "2026-10-12T22:00:00", "end": "2026-10-13T06:00:00"}),
        ("przyszły piątek o 10 przez 2 h przegląd auta @Newark", {"summary": "przegląd auta", "start": "2026-10-23T10:00:00", "end": "2026-10-23T12:00:00", "location": "Newark"}),
        ("poniedziałek 10 kawa", {"summary": "kawa", "start": "2026-10-19T10:00:00"}),  # dziś 10:00 już minęła
        ("poniedziałek 16 kawa", {"summary": "kawa", "start": "2026-10-12T16:00:00"}),
        ("3 listopada 2027 18:30 koncert", {"summary": "koncert", "start": "2027-11-03T18:30:00"}),
        ("codziennie 8:00 leki", {"summary": "leki", "rrule": "FREQ=DAILY", "start": "2026-10-13T08:00:00"}),
        ("w dni robocze 7:15 dojazd 45 min", {"rrule": "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "end": "2026-10-13T08:00:00"}),
        ("tomorrow 3pm dentist 30 min", {"summary": "dentist", "start": "2026-10-13T15:00:00", "end": "2026-10-13T15:30:00"}),
        ("every other tue 6pm gym", {"summary": "gym", "start": "2026-10-13T18:00:00", "rrule": "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"}),
        ("next friday 9:30-11 review", {"summary": "review", "start": "2026-10-23T09:30:00", "end": "2026-10-23T11:00:00"}),
        ("Dec 24 all day Christmas Eve", {"summary": "Christmas Eve", "all_day": True, "start": "2026-12-24"}),
        ("za 3 dni urodziny Ani", {"summary": "urodziny Ani", "all_day": True, "start": "2026-10-15"}),
        ("co roku 28.02 urodziny Ani", {"rrule": "FREQ=YEARLY", "start": "2027-02-28", "all_day": True}),
    ],
)
def test_quick_add(text, expected):
    result = event(text)
    assert {k: result[k] for k in expected} == expected, result


def test_recognized_parts_and_tags():
    parsed = parse("pt 9:30 call z Markiem #praca", NOW)
    assert parsed.tags == ["praca"]
    assert {r["type"] for r in parsed.recognized} == {"category", "time", "date"}
