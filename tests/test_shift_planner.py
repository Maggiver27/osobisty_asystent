import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from shift_planner import (
    Override,
    OverrideMode,
    Roster,
    RotationPattern,
    ShiftType,
    Source,
    expand,
    resolve,
    rest_violations,
    summarize,
    to_ics,
)
from shift_planner.__main__ import main

DAY = ShiftType("D", "Zmiana dzienna", time(6), time(18), break_minutes=30)
NIGHT = ShiftType("N", "Zmiana nocna", time(19), time(7), break_minutes=30)
LEAVE = ShiftType("U", "Urlop")
TZ = "Europe/London"


def roster(spec: str, anchor: date, **kwargs) -> Roster:
    kwargs.setdefault("valid_from", anchor - timedelta(days=60))
    return Roster("r1", resolve(spec), (DAY, NIGHT, LEAVE), anchor, TZ, **kwargs)


def codes(shifts) -> str:
    return "".join(s.shift.code for s in shifts)


class PatternParsingTest(unittest.TestCase):
    def test_equivalent_notations(self):
        expected = ("D", "D", "N", "N", "O", "O", "O", "O")
        for spec in ("2D 2N 4O", "DDNNOOOO", "d d n n o o o o", "2D2N4O", "2 D 2 N 4 O"):
            self.assertEqual(RotationPattern.parse("x", spec).cycle, expected, spec)

    def test_invalid_notations(self):
        for spec in ("", "2", "0D", "4D-4O", "D4"):
            with self.assertRaises(ValueError, msg=spec):
                RotationPattern.parse("x", spec)

    def test_templates_have_expected_lengths(self):
        lengths = {"4na4": 8, "4na4-dn": 8, "4na4-rot": 16, "pitman": 14, "dupont": 28, "5na2": 7}
        for key, length in lengths.items():
            self.assertEqual(len(resolve(key)), length, key)


class RotationTest(unittest.TestCase):
    def test_four_on_four_off_repeats(self):
        shifts = expand([roster("4na4", date(2026, 10, 14))], date(2026, 10, 14), date(2026, 10, 29))
        self.assertEqual(codes(shifts), "DDDDOOOO" * 2)

    def test_days_before_anchor_follow_the_cycle(self):
        shifts = expand([roster("4na4", date(2026, 10, 14))], date(2026, 10, 10), date(2026, 10, 13))
        self.assertEqual(codes(shifts), "OOOO")

    def test_night_shift_belongs_to_start_day_and_ends_next_day(self):
        shifts = expand([roster("1N", date(2026, 10, 14))], date(2026, 10, 14), date(2026, 10, 14))
        night = shifts[0]
        self.assertEqual(night.day, date(2026, 10, 14))
        self.assertEqual(night.end.date(), date(2026, 10, 15))
        self.assertEqual(night.duration, timedelta(hours=12))
        self.assertEqual(night.worked, timedelta(hours=11, minutes=30))

    def test_night_shift_over_autumn_clock_change_lasts_13_hours(self):
        # 25.10.2026 o 02:00 BST zegar cofa się na 01:00 GMT.
        shifts = expand([roster("1N", date(2026, 10, 24))], date(2026, 10, 24), date(2026, 10, 24))
        self.assertEqual(shifts[0].duration, timedelta(hours=13))

    def test_night_shift_over_spring_clock_change_lasts_11_hours(self):
        # 28.03.2027 o 01:00 GMT zegar przeskakuje na 02:00 BST.
        shifts = expand([roster("1N", date(2027, 3, 27))], date(2027, 3, 27), date(2027, 3, 27))
        self.assertEqual(shifts[0].duration, timedelta(hours=11))

    def test_nonexistent_start_time_moves_past_the_gap(self):
        early = ShiftType("E", "Wczesna", time(1, 30), time(9, 30))
        r = Roster("r1", resolve("1E"), (early,), date(2027, 3, 28), TZ, date(2027, 3, 28))
        shift = expand([r], date(2027, 3, 28), date(2027, 3, 28))[0]
        self.assertEqual((shift.start.hour, shift.start.minute), (2, 30))
        self.assertEqual(shift.duration, timedelta(hours=7))

    def test_unknown_code_in_pattern_is_rejected(self):
        with self.assertRaises(ValueError):
            Roster("r1", resolve("2X 2O"), (DAY,), date(2026, 10, 14), TZ, date(2026, 10, 14))

    def test_unknown_timezone_is_rejected(self):
        with self.assertRaises(Exception):
            Roster("r1", resolve("4na4"), (DAY,), date(2026, 10, 14), "Europe/Atlantis", date(2026, 10, 14))


class OverrideTest(unittest.TestCase):
    def setUp(self):
        self.roster = roster("4na4", date(2026, 10, 14))

    def test_swap_replaces_pattern_day(self):
        swaps = [Override(date(2026, 10, 15), "U", note="urlop"), Override(date(2026, 10, 19), "N")]
        shifts = expand([self.roster], date(2026, 10, 14), date(2026, 10, 21), swaps)
        self.assertEqual(codes(shifts), "DUDDONOO")
        self.assertEqual(shifts[1].source, Source.OVERRIDE)

    def test_extra_shift_is_added_next_to_pattern(self):
        extra = [Override(date(2026, 10, 18), "D", OverrideMode.ADD, "nadgodziny")]
        shifts = expand([self.roster], date(2026, 10, 18), date(2026, 10, 18), extra)
        self.assertEqual(codes(shifts), "OD")
        self.assertEqual(summarize(shifts).shifts, 1)

    def test_two_swaps_on_one_day_are_rejected(self):
        swaps = [Override(date(2026, 10, 15), "U"), Override(date(2026, 10, 15), "N")]
        with self.assertRaises(ValueError):
            expand([self.roster], date(2026, 10, 14), date(2026, 10, 16), swaps)

    def test_extra_day_off_is_rejected(self):
        with self.assertRaises(ValueError):
            expand([self.roster], date(2026, 10, 14), date(2026, 10, 14), [Override(date(2026, 10, 14), "O", OverrideMode.ADD)])

    def test_unknown_override_code_is_rejected(self):
        with self.assertRaises(ValueError):
            expand([self.roster], date(2026, 10, 14), date(2026, 10, 14), [Override(date(2026, 10, 14), "X")])


class RosterVersionTest(unittest.TestCase):
    def test_new_version_applies_from_its_start_date_only(self):
        old = roster("4na4", date(2026, 10, 14), valid_from=date(2026, 10, 1), valid_to=date(2026, 10, 21))
        new = Roster("r2", resolve("3na3"), (DAY,), date(2026, 10, 22), TZ, date(2026, 10, 22))
        shifts = expand([new, old], date(2026, 10, 14), date(2026, 10, 27))
        self.assertEqual(codes(shifts), "DDDDOOOO" + "DDDOOO")
        self.assertEqual({s.roster_id for s in shifts[:8]}, {"r1"})
        self.assertEqual({s.roster_id for s in shifts[8:]}, {"r2"})

    def test_overlapping_versions_are_rejected(self):
        old = roster("4na4", date(2026, 10, 14), valid_from=date(2026, 10, 1))
        new = Roster("r2", resolve("3na3"), (DAY,), date(2026, 10, 22), TZ, date(2026, 10, 22))
        with self.assertRaises(ValueError):
            expand([old, new], date(2026, 10, 14), date(2026, 10, 27))


class AnalysisTest(unittest.TestCase):
    def test_summary_counts_hours_and_days(self):
        shifts = expand([roster("4na4-dn", date(2026, 10, 14))], date(2026, 10, 14), date(2026, 10, 21))
        summary = summarize(shifts)
        self.assertEqual(summary.shifts, 4)
        self.assertEqual(summary.worked, timedelta(hours=4 * 11.5))
        self.assertEqual(summary.days_by_code, {"D": 2, "N": 2, "O": 4})

    def test_typical_four_on_four_off_has_enough_rest(self):
        shifts = expand([roster("4na4-dn", date(2026, 10, 14))], date(2026, 10, 14), date(2026, 12, 31))
        self.assertEqual(rest_violations(shifts), [])

    def test_quick_return_is_reported(self):
        # Nocka kończy się o 07:00, a następna zmiana dzienna zaczyna o 06:00.
        shifts = expand([roster("1N 1D", date(2026, 10, 14))], date(2026, 10, 14), date(2026, 10, 15))
        violations = rest_violations(shifts)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].rest, timedelta(hours=-1))


class IcsTest(unittest.TestCase):
    def setUp(self):
        self.shifts = expand(
            [roster("4na4-dn", date(2026, 10, 14))],
            date(2026, 10, 14),
            date(2026, 10, 21),
            [Override(date(2026, 10, 18), "D", OverrideMode.ADD, "nadgodziny; za Tomka, płatne x1,5")],
        )
        self.now = datetime(2026, 10, 12, tzinfo=timezone.utc)

    def test_structure_and_utc_times(self):
        text = to_ics(self.shifts, now=self.now)
        self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertTrue(text.endswith("END:VCALENDAR\r\n"))
        self.assertEqual(text.count("BEGIN:VEVENT"), 5)
        # 06:00 BST = 05:00 UTC
        self.assertIn("DTSTART:20261014T050000Z", text)
        self.assertNotIn("\n", text.replace("\r\n", ""))

    def test_lines_are_folded_and_text_escaped(self):
        text = to_ics(self.shifts, now=self.now)
        for line in text.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        unfolded = text.replace("\r\n ", "")
        self.assertIn("nadgodziny\\; za Tomka\\, płatne x1\\,5", unfolded)

    def test_uids_are_stable_between_exports(self):
        later = datetime(2026, 11, 1, tzinfo=timezone.utc)
        uids = lambda text: [line for line in text.split("\r\n") if line.startswith("UID:")]
        self.assertEqual(uids(to_ics(self.shifts, now=self.now)), uids(to_ics(self.shifts, now=later)))
        self.assertEqual(len(set(uids(to_ics(self.shifts, now=self.now)))), 5)


class CliTest(unittest.TestCase):
    def test_generates_table_and_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grafik.ics"
            out = io.StringIO()
            with redirect_stdout(out):
                code = main([
                    "--pattern", "4na4-dn", "--anchor", "2026-10-14",
                    "--shift", "D=06:00-18:00/30", "--shift", "N=18:00-06:00/30",
                    "--to", "2026-10-21", "--swap", "2026-10-15=U", "--ics", str(path),
                ])
            self.assertEqual(code, 0)
            self.assertIn("Razem: 3 zmian", out.getvalue())
            self.assertIn("Urlop", out.getvalue())
            self.assertEqual(path.read_text(encoding="utf-8").count("BEGIN:VEVENT"), 3)

    def test_missing_shift_definition_is_reported(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = main(["--pattern", "4na4-dn", "--anchor", "2026-10-14", "--shift", "D=06:00-18:00"])
        self.assertEqual(code, 2)
        self.assertIn("nieznany kod zmiany 'N'", err.getvalue())

    def test_unknown_timezone_is_reported_with_hint(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = main(["--pattern", "4na4", "--anchor", "2026-10-14", "--shift", "D=06:00-18:00", "--tz", "Nie/Istnieje"])
        self.assertEqual(code, 2)
        self.assertIn("pip install tzdata", err.getvalue())


if __name__ == "__main__":
    unittest.main()


class FlexibilityTest(unittest.TestCase):
    """Rodzaje dni, godziny wg dnia tygodnia, własne godziny na dzień, przerwy płatne."""

    def test_kind_defaults_and_validation(self):
        from shift_planner import Kind

        self.assertIs(ShiftType("D", "Dzień", time(6), time(18)).kind, Kind.WORK)
        self.assertIs(ShiftType("O", "Wolne").kind, Kind.OFF)
        self.assertIs(ShiftType("U", "Urlop", kind="leave").kind, Kind.LEAVE)
        with self.assertRaises(ValueError):
            ShiftType("Y", "Dyżur bez godzin", kind="on_call")

    def test_weekday_times(self):
        saturday_short = ShiftType("D", "Dzień", time(6), time(18), weekday_times=((6, time(8), time(16)),))
        r = Roster("r1", resolve("1D"), (saturday_short,), date(2026, 10, 16), TZ, date(2026, 10, 16))
        shifts = expand([r], date(2026, 10, 16), date(2026, 10, 17))  # piątek, sobota
        self.assertEqual([(s.start.hour, s.end.hour) for s in shifts], [(6, 18), (8, 16)])
        with self.assertRaises(ValueError):
            ShiftType("D", "x", time(6), time(18), weekday_times=((8, time(1), time(2)),))

    def test_custom_times_for_one_day(self):
        r = roster("4na4", date(2026, 10, 14))
        late = Override(date(2026, 10, 15), "D", start=time(6), end=time(20), note="zostaję dłużej", ref=42)
        shifts = expand([r], date(2026, 10, 15), date(2026, 10, 15), [late])
        self.assertEqual(shifts[0].duration, timedelta(hours=14))
        self.assertEqual(shifts[0].ref, 42)

    def test_partial_leave_does_not_count_as_work(self):
        r = roster("4na4", date(2026, 10, 14))
        half = Override(date(2026, 10, 15), "U", start=time(6), end=time(12))
        shifts = expand([r], date(2026, 10, 15), date(2026, 10, 15), [half])
        self.assertEqual(shifts[0].duration, timedelta(hours=6))
        self.assertEqual(shifts[0].worked, timedelta(0))
        self.assertEqual(summarize(shifts).shifts, 0)

    def test_paid_break_and_on_call(self):
        paid = ShiftType("D", "Dzień", time(6), time(18), break_minutes=30, break_paid=True)
        call = ShiftType("Y", "Dyżur", time(18), time(6), kind="on_call")
        r = Roster("r1", resolve("1D 1Y"), (paid, call), date(2026, 10, 14), TZ, date(2026, 10, 14))
        shifts = expand([r], date(2026, 10, 14), date(2026, 10, 15))
        summary = summarize(shifts)
        self.assertEqual(summary.worked, timedelta(hours=12))
        self.assertEqual(summary.on_call, timedelta(hours=12))
        self.assertEqual(summary.days_by_kind, {"work": 1, "on_call": 1})

    def test_override_times_must_be_complete(self):
        with self.assertRaises(ValueError):
            Override(date(2026, 10, 15), "D", start=time(6))
