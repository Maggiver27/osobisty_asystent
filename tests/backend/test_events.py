from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from asystent.db import Database
from asystent.models import Event, EventTombstone
from asystent.services import events, shifts
from asystent.services.events import EventError

UTC = timezone.utc


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "e.db")
    database.migrate(tmp_path / "backups")
    with database.session() as session:
        yield session
    database.dispose()


@pytest.fixture
def cal(db):
    return events.create_calendar(db, {"name": "Prywatne", "timezone": "Europe/London"})


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def window(db, start: str, end: str):
    return events.occurrences(db, utc(start), utc(end))


def starts(db, start: str, end: str) -> list[str]:
    return [o.start.astimezone(UTC).strftime("%m-%d %H:%M") for o in window(db, start, end)]


def test_single_event_trash_restore_and_undo(db, cal):
    event = events.create_event(db, {"calendar_id": cal.id, "summary": "Dentysta", "start": "2026-10-20T15:00:00", "end": "2026-10-20T15:30:00"})
    assert event.tz == "Europe/London" and event.uid.endswith("@osobisty-asystent")
    assert starts(db, "2026-10-20T00:00", "2026-10-21T00:00") == ["10-20 14:00"]  # BST

    events.update_event(db, event.id, {"summary": "Dentysta – kontrola", "location": "Newark"})
    assert db.get(Event, event.id).summary == "Dentysta – kontrola"
    group = events.history(db)[0]["group_id"]
    events.undo(db, group)
    assert db.get(Event, event.id).summary == "Dentysta" and db.get(Event, event.id).location == ""

    events.delete_event(db, event.id)
    assert window(db, "2026-10-20T00:00", "2026-10-21T00:00") == []
    assert [e.id for e in events.trash(db)] == [event.id]
    events.restore(db, event.id)
    assert len(window(db, "2026-10-20T00:00", "2026-10-21T00:00")) == 1


def test_every_second_tuesday_keeps_wall_time_across_dst(db, cal):
    events.create_event(db, {"calendar_id": cal.id, "summary": "Siłownia", "start": "2026-10-13T09:00:00", "end": "2026-10-13T10:00:00", "rrule": "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"})
    # 25.10 kończy się czas letni: 9:00 to raz 08:00 UTC, raz 09:00 UTC.
    assert starts(db, "2026-10-01T00:00", "2026-11-30T00:00") == ["10-13 08:00", "10-27 09:00", "11-10 09:00", "11-24 09:00"]


def test_edit_and_delete_single_occurrence(db, cal):
    series = events.create_event(db, {"calendar_id": cal.id, "summary": "Siłownia", "start": "2026-10-13T09:00:00", "end": "2026-10-13T10:00:00", "rrule": "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"})
    moved = events.update_event(db, series.id, {"start": "2026-10-27T11:00:00", "end": "2026-10-27T12:30:00"}, scope="this", occurrence="2026-10-27T09:00:00")
    assert moved.parent_id == series.id and moved.recurrence_id == "2026-10-27T09:00:00" and moved.uid == series.uid
    events.delete_event(db, series.id, scope="this", occurrence="2026-11-10T09:00:00")
    assert starts(db, "2026-10-01T00:00", "2026-11-30T00:00") == ["10-13 08:00", "10-27 11:00", "11-24 09:00"]
    # Ponowna edycja tego samego wystąpienia zmienia istniejący wyjątek, a nie tworzy drugiego.
    events.update_event(db, series.id, {"summary": "Siłownia z Markiem"}, scope="this", occurrence="2026-10-27T09:00:00")
    assert db.scalar(select(Event).where(Event.parent_id == series.id)).summary == "Siłownia z Markiem"
    assert len(list(db.scalars(select(Event).where(Event.parent_id == series.id)))) == 1


def test_edit_following_splits_series(db, cal):
    series = events.create_event(db, {"calendar_id": cal.id, "summary": "Basen", "start": "2026-10-13T09:00:00", "end": "2026-10-13T10:00:00", "rrule": "FREQ=WEEKLY;BYDAY=TU"})
    events.update_event(db, series.id, {"start": "2026-11-03T18:00:00", "end": "2026-11-03T19:00:00", "summary": "Basen wieczorem"}, scope="following", occurrence="2026-11-03T09:00:00")
    found = [(o.start.astimezone(UTC).strftime("%m-%d %H:%M"), o.event.summary) for o in window(db, "2026-10-26T00:00", "2026-11-12T00:00")]
    assert found == [("10-27 09:00", "Basen"), ("11-03 18:00", "Basen wieczorem"), ("11-10 18:00", "Basen wieczorem")]
    assert "UNTIL=20261103T085959" in db.get(Event, series.id).rrule  # sekundę przed odciętym wystąpieniem


def test_split_with_count_counts_excluded_days(db, cal):
    series = events.create_event(db, {"calendar_id": cal.id, "summary": "Kurs", "start": "2026-11-02T19:00:00", "end": "2026-11-02T20:00:00", "rrule": "FREQ=DAILY;COUNT=5"})
    events.delete_event(db, series.id, scope="this", occurrence="2026-11-03T19:00:00")
    events.update_event(db, series.id, {"summary": "Kurs (sala B)"}, scope="following", occurrence="2026-11-05T19:00:00")
    found = [(o.start.day, o.event.summary) for o in window(db, "2026-11-01T00:00", "2026-11-30T00:00")]
    assert found == [(2, "Kurs"), (4, "Kurs"), (5, "Kurs (sala B)"), (6, "Kurs (sala B)")]


def test_change_all_from_an_occurrence_moves_whole_series(db, cal):
    series = events.create_event(db, {"calendar_id": cal.id, "summary": "Spacer", "start": "2026-11-02T08:00:00", "end": "2026-11-02T09:00:00", "rrule": "FREQ=DAILY;COUNT=4"})
    events.update_event(db, series.id, {"summary": "Spacer z psem"}, scope="this", occurrence="2026-11-04T08:00:00")
    events.delete_event(db, series.id, scope="this", occurrence="2026-11-03T08:00:00")
    # Na 3. wystąpieniu: „wszystkie o 7:30” – seria dalej zaczyna się 2.11, wyjątki przesuwają się razem z nią.
    events.update_event(db, series.id, {"start": "2026-11-04T07:30:00", "end": "2026-11-04T08:30:00"}, scope="all", occurrence="2026-11-04T08:00:00")
    master = db.get(Event, series.id)
    assert master.start_local == "2026-11-02T07:30:00" and master.exdates == ["2026-11-03T07:30:00"]
    override = db.scalar(select(Event).where(Event.parent_id == series.id))
    assert override.recurrence_id == "2026-11-04T07:30:00"
    assert [o.start.day for o in window(db, "2026-11-01T00:00", "2026-11-30T00:00")] == [2, 4, 5]


def test_delete_following_and_all_day_series(db, cal):
    birthday = events.create_event(db, {"calendar_id": cal.id, "summary": "Urodziny Ani", "all_day": True, "start": "2026-02-28", "rrule": "FREQ=YEARLY"})
    assert birthday.end_local == "2026-03-01"
    days = [o.start.isoformat() for o in window(db, "2026-01-01T00:00", "2028-03-01T00:00")]
    assert days == ["2026-02-28", "2027-02-28", "2028-02-28"]
    events.delete_event(db, birthday.id, scope="following", occurrence="2028-02-28")
    assert [o.start.year for o in window(db, "2027-01-01T00:00", "2029-03-01T00:00")] == [2027]
    trip = events.create_event(db, {"calendar_id": cal.id, "summary": "Urlop w Polsce", "all_day": True, "start": "2026-12-22", "end": "2027-01-03"})
    assert [o.event.summary for o in window(db, "2026-12-31T00:00", "2027-01-01T00:00")] == ["Urlop w Polsce"]
    assert trip.last_utc == utc("2027-01-03T00:00")  # GMT


def test_flight_with_two_time_zones(db, cal):
    flight = events.create_event(db, {"calendar_id": cal.id, "summary": "Lot LTN → WAW", "start": "2026-12-20T10:00:00", "end": "2026-12-20T13:30:00", "end_tz": "Europe/Warsaw"})
    occ = window(db, "2026-12-20T00:00", "2026-12-21T00:00")[0]
    assert occ.end - occ.start == timedelta(hours=2, minutes=30)
    assert flight.end_tz == "Europe/Warsaw"


def test_nonexistent_local_time_moves_past_the_gap(db, cal):
    events.create_event(db, {"calendar_id": cal.id, "summary": "Leki", "start": "2027-03-27T01:30:00", "end": "2027-03-27T01:45:00", "rrule": "FREQ=DAILY;COUNT=3"})
    found = [o.start.strftime("%d %H:%M %Z") for o in window(db, "2027-03-26T00:00", "2027-03-31T00:00")]
    assert found == ["27 01:30 GMT", "28 02:30 BST", "29 01:30 BST"]


def test_shift_dependent_series(db, cal):
    rota = shifts.create_calendar(
        db,
        {"name": "Praca"},
        [{"code": "D", "name": "Dzień", "kind": "work", "start": "06:00", "end": "18:00"}, {"code": "N", "name": "Noc", "kind": "work", "start": "18:00", "end": "06:00"}],
        "2D 2N 4O",
        datetime(2026, 10, 14).date(),
        None,
    )
    events.create_event(db, {"calendar_id": cal.id, "summary": "Siłownia", "start": "2026-10-14T10:00:00", "end": "2026-10-14T11:30:00", "shift_rule": {"calendar_id": rota.id, "on": "off"}})
    events.create_event(db, {"calendar_id": cal.id, "summary": "Sen po nockach", "all_day": True, "start": "2026-10-14", "shift_rule": {"calendar_id": rota.id, "on": "after", "codes": ["N"]}})
    found = [(o.event.summary, str(o.start)[:10]) for o in window(db, "2026-10-14T00:00", "2026-10-24T00:00")]
    assert found == [
        ("Sen po nockach", "2026-10-18"),
        ("Siłownia", "2026-10-18"),
        ("Siłownia", "2026-10-19"),
        ("Siłownia", "2026-10-20"),
        ("Siłownia", "2026-10-21"),
    ]
    # Zmiana grafiku od razu zmienia cykl: 19.10 dzień zamiast wolnego.
    shifts.add_overrides(db, rota.id, datetime(2026, 10, 19).date(), datetime(2026, 10, 19).date(), shifts.OverrideIn("D"))
    assert "2026-10-19" not in [str(o.start)[:10] for o in window(db, "2026-10-14T00:00", "2026-10-24T00:00") if o.event.summary == "Siłownia"]


def test_undo_of_create_leaves_tombstone_and_purge(db, cal):
    event = events.create_event(db, {"calendar_id": cal.id, "summary": "Test", "start": "2026-10-20T15:00:00"})
    assert event.end_local == "2026-10-20T16:00:00"  # domyślnie godzina
    events.undo(db, events.history(db)[0]["group_id"])
    assert db.get(Event, event.id) is None
    assert db.scalar(select(EventTombstone)).dav_name.endswith(".ics")
    old = events.create_event(db, {"calendar_id": cal.id, "summary": "Stare", "start": "2026-01-01T10:00:00"})
    events.delete_event(db, old.id)
    assert events.purge(db, now=datetime.now(UTC) + timedelta(days=31)) == 1
    assert len(list(db.scalars(select(EventTombstone)))) == 2


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"start": "2026-10-20T15:00:00", "end": "2026-10-20T14:00:00"}, "po początku"),
        ({"start": "2026-10-20T15:00:00", "rrule": "FREQ=SECONDLY"}, "dozwolone"),
        ({"start": "2026-10-20T15:00:00", "tz": "Mars/Base"}, "strefa"),
        ({"start": "2026-10-20T15:00:00", "rrule": "FREQ=DAILY;COUNT=2;UNTIL=20261030"}, "albo liczba"),
        ({"start": "2026-10-20T15:00:00", "summary": ""}, "tytuł"),
        ({"start": "2026-10-20"}, "godzinę"),
    ],
)
def test_validation(db, cal, data, message):
    with pytest.raises(EventError, match=message):
        events.create_event(db, {"calendar_id": cal.id, "summary": "X", **data})


def test_until_in_utc_is_converted_to_local_time(db, cal):
    series = events.create_event(db, {"calendar_id": cal.id, "summary": "Kurs", "start": "2026-10-19T18:00:00", "end": "2026-10-19T19:00:00", "rrule": "RRULE:FREQ=WEEKLY;UNTIL=20261102T180000Z"})
    assert series.rrule == "FREQ=WEEKLY;UNTIL=20261102T180000"  # 18:00 UTC = 18:00 GMT
    assert [o.start.day for o in window(db, "2026-10-01T00:00", "2026-12-01T00:00")] == [19, 26, 2]
    assert series.last_utc == utc("2026-11-02T19:00")
