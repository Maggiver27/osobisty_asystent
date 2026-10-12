from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from asystent.services import shifts

D = {"code": "D", "name": "Dzień", "kind": "work", "start": "06:00", "end": "18:00", "break_minutes": 30, "color": "#38bdf8", "alarm_minutes": 60}
N = {"code": "N", "name": "Noc", "kind": "work", "start": "18:00", "end": "06:00", "break_minutes": 30, "color": "#a855f7"}
U = {"code": "U", "name": "Urlop", "kind": "leave", "color": "#22c55e"}
C = {"code": "C", "name": "L4", "kind": "sick", "color": "#ef4444"}


def setup_calendar(client, pattern="2D 2N 4O", anchor="2026-10-14", **calendar):
    body = {"calendar": {"name": "Praca", **calendar}, "types": [D, N, U, C], "pattern": pattern, "anchor": anchor}
    response = client.post("/api/shifts/setup", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def codes(client, start, end, calendar_id=None):
    params = {"start": start, "end": end} | ({"calendars": str(calendar_id)} if calendar_id else {})
    days = client.get("/api/shifts/schedule", params=params).json()["days"]
    return "".join("".join(s["code"] for s in d["shifts"]) for d in days)


def test_setup_and_schedule(logged_in):
    cal = setup_calendar(logged_in)
    assert [t["code"] for t in cal["types"]] == ["D", "N", "U", "C"]
    assert cal["rosters"][0]["pattern"] == "2D 2N 4O"
    assert codes(logged_in, "2026-10-14", "2026-10-29") == "DDNNOOOO" * 2
    day = logged_in.get("/api/shifts/schedule", params={"start": "2026-10-16", "end": "2026-10-16"}).json()["days"][0]
    night = day["shifts"][0]
    assert night["code"] == "N" and night["minutes"] == 720 and night["worked_minutes"] == 690
    assert night["start"].startswith("2026-10-16T18:00") and night["end"].startswith("2026-10-17T06:00")


def test_setup_validation(logged_in):
    bad_pattern = {"calendar": {"name": "X"}, "types": [D], "pattern": "2D 2N", "anchor": "2026-10-14"}
    assert "N" in logged_in.post("/api/shifts/setup", json=bad_pattern).json()["detail"]
    duplicate = {"calendar": {"name": "X"}, "types": [D, D]}
    assert logged_in.post("/api/shifts/setup", json=duplicate).status_code == 422
    no_times = {"calendar": {"name": "X"}, "types": [{"code": "D", "name": "Dzień", "kind": "work"}]}
    assert logged_in.post("/api/shifts/setup", json=no_times).status_code == 422
    bad_tz = {"calendar": {"name": "X", "timezone": "Mars/Base"}, "types": [D]}
    assert logged_in.post("/api/shifts/setup", json=bad_tz).status_code == 422
    assert logged_in.get("/api/shifts/calendars").json() == []


def test_overrides_leave_range_overtime_and_clear(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    leave = logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "last": "2026-10-17", "code": "U", "note": "urlop"})
    assert len(leave.json()) == 4
    extra = {"first": "2026-10-19", "code": "D", "mode": "add", "note": "nadgodziny"}
    assert logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json=extra).status_code == 200
    custom = {"first": "2026-10-22", "code": "D", "start": "07:00", "end": "20:00"}
    assert logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json=custom).status_code == 200
    assert codes(logged_in, "2026-10-14", "2026-10-22", cid) == "UUUU" + "OOD" + "OO" + "D"
    day = logged_in.get("/api/shifts/schedule", params={"start": "2026-10-22", "end": "2026-10-22"}).json()["days"][0]
    assert day["shifts"][0]["custom_times"] is True and day["shifts"][0]["minutes"] == 13 * 60
    # Druga zamiana tego samego dnia zastępuje pierwszą.
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "code": "C"})
    assert codes(logged_in, "2026-10-14", "2026-10-14", cid) == "C"
    assert logged_in.delete(f"/api/shifts/calendars/{cid}/days/2026-10-14").json() == {"removed": 1}
    assert codes(logged_in, "2026-10-14", "2026-10-14", cid) == "D"
    unknown = logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "code": "X"})
    assert unknown.status_code == 422
    off_extra = logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "code": "U", "mode": "add"})
    assert off_extra.status_code == 422


def test_pattern_versions_and_undo(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    change = logged_in.post(f"/api/shifts/calendars/{cid}/pattern", json={"pattern": "3D 3O", "anchor": "2026-11-01", "valid_from": "2026-11-01"})
    assert change.status_code == 200
    assert codes(logged_in, "2026-10-28", "2026-11-06", cid) == "OODD" + "DDDOOO"  # 30–31.10 to jeszcze dni ze starego cyklu
    rosters = logged_in.get("/api/shifts/calendars").json()[0]["rosters"]
    assert [(r["valid_from"], r["valid_to"]) for r in rosters] == [("2026-10-14", "2026-10-31"), ("2026-11-01", None)]
    history = logged_in.get("/api/shifts/history").json()
    assert history[0]["summary"].startswith("Wzorzec 3D 3O")
    assert logged_in.post(f"/api/shifts/history/{history[0]['group_id']}/undo").status_code == 200
    assert codes(logged_in, "2026-11-01", "2026-11-06", cid) == "NNOOOO"  # 1.11 to 18. dzień cyklu: 18 mod 8 = 2 -> nocka
    again = logged_in.post(f"/api/shifts/history/{history[0]['group_id']}/undo")
    assert again.status_code == 422


def test_delete_calendar_and_undo_restores_everything(logged_in):
    cal = setup_calendar(logged_in)
    logged_in.post(f"/api/shifts/calendars/{cal['id']}/overrides", json={"first": "2026-10-15", "code": "U"})
    assert logged_in.delete(f"/api/shifts/calendars/{cal['id']}").status_code == 200
    assert logged_in.get("/api/shifts/calendars").json() == []
    group = logged_in.get("/api/shifts/history").json()[0]["group_id"]
    logged_in.post(f"/api/shifts/history/{group}/undo")
    restored = logged_in.get("/api/shifts/calendars").json()
    assert len(restored) == 1 and len(restored[0]["types"]) == 4
    assert codes(logged_in, "2026-10-14", "2026-10-17", cal["id"]) == "DUNN"


def test_types_edit_and_protection(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    d = next(t for t in cal["types"] if t["code"] == "D")
    patched = logged_in.patch(f"/api/shifts/calendars/{cid}/types/{d['id']}", json={"start": "07:00", "weekday_times": [{"weekday": 6, "start": "08:00", "end": "16:00"}]})
    assert patched.status_code == 200 and patched.json()["start"] == "07:00"
    # Zmiana kodu używanego we wzorcu jest zablokowana; usunięcie też.
    assert logged_in.patch(f"/api/shifts/calendars/{cid}/types/{d['id']}", json={"code": "E"}).status_code == 422
    assert logged_in.delete(f"/api/shifts/types/{d['id']}").status_code == 422
    new = logged_in.post(f"/api/shifts/calendars/{cid}/types", json={"code": "E", "name": "Ranna", "start": "06:00", "end": "14:00"})
    assert new.status_code == 200
    assert logged_in.post(f"/api/shifts/calendars/{cid}/types", json={"code": "E", "name": "x", "start": "06:00", "end": "14:00"}).status_code == 422
    assert logged_in.delete(f"/api/shifts/types/{new.json()['id']}").status_code == 200


def test_stats_and_pay_minute_by_minute(logged_in):
    cal = setup_calendar(logged_in, pattern="1N", anchor="2026-10-16")
    cid = cal["id"]
    rule = {"valid_from": "2026-01-01", "base_rate": 12, "night_multiplier": 1.25, "weekend_multiplier": 1.5}
    assert logged_in.put(f"/api/shifts/calendars/{cid}/pay-rules", json=rule).status_code == 200
    stats = logged_in.get(f"/api/shifts/calendars/{cid}/stats", params={"start": "2026-10-16", "end": "2026-10-16"}).json()
    # Pt 18–22 baza (240 min), 22–24 noc ×1.25 (120), sob 00–06 weekend ×1.5 (360); przerwa 30 min niepłatna.
    assert stats["pay"]["minutes"] == {"base": 240, "night": 120, "weekend": 360, "holiday": 0, "overtime": 0}
    assert stats["pay"]["gross"] == pytest.approx(186 * 690 / 720, abs=0.01)
    assert stats["nights"] == 1 and stats["weekend_shifts"] == 0 and stats["worked_minutes"] == 690
    # Podwyżka od 17.10 nie zmienia wyliczenia za 16.10.
    logged_in.put(f"/api/shifts/calendars/{cid}/pay-rules", json={**rule, "valid_from": "2026-10-17", "base_rate": 20})
    again = logged_in.get(f"/api/shifts/calendars/{cid}/stats", params={"start": "2026-10-16", "end": "2026-10-16"}).json()
    assert again["pay"]["gross"] == stats["pay"]["gross"]


def test_dst_night_counts_13_hours(logged_in):
    cal = setup_calendar(logged_in, pattern="1N", anchor="2026-10-24")
    stats = logged_in.get(f"/api/shifts/calendars/{cal['id']}/stats", params={"start": "2026-10-24", "end": "2026-10-24"}).json()
    assert stats["worked_minutes"] == 13 * 60 - 30


def test_holiday_pay_and_schedule(logged_in):
    cal = setup_calendar(logged_in, pattern="1D", anchor="2026-12-25")
    cid = cal["id"]
    logged_in.put(f"/api/shifts/calendars/{cid}/pay-rules", json={"valid_from": "2026-01-01", "base_rate": 10, "holiday_multiplier": 2})
    stats = logged_in.get(f"/api/shifts/calendars/{cid}/stats", params={"start": "2026-12-25", "end": "2026-12-25"}).json()
    assert stats["holiday_shifts"] == 1
    assert stats["pay"]["minutes"]["holiday"] == 720
    days = logged_in.get("/api/shifts/schedule", params={"start": "2026-12-25", "end": "2026-12-25"}).json()["days"]
    assert days[0]["holidays"][0]["name_pl"] == "Boże Narodzenie"


def test_leave_allowance(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    logged_in.put(f"/api/shifts/calendars/{cid}/leave", json={"year_start": "2026-04-01", "amount": 28, "carried_over": 2})
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "last": "2026-10-15", "code": "U"})
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-12-01", "code": "U", "start": "06:00", "end": "12:00"})
    status = logged_in.get(f"/api/shifts/calendars/{cid}/leave", params={"on": "2026-11-01"}).json()["status"]
    assert status["used"] == 2 and status["planned"] == 0.5 and status["remaining"] == 27.5


def test_swap_ledger_and_rest_warning(logged_in):
    cal = setup_calendar(logged_in, pattern="1N 1D", anchor="2026-10-14")
    cid = cal["id"]
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-20", "code": "N", "mode": "add", "swap": "took", "counterpart": "Tomek"})
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-21", "code": "O", "swap": "gave", "counterpart": "Ania"})
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-22", "code": "D", "mode": "add", "start": "06:00", "end": "10:00", "swap": "took", "counterpart": "Tomek"})
    ledger = logged_in.get(f"/api/shifts/calendars/{cid}/swaps").json()
    assert {e["person"]: e["balance"] for e in ledger} == {"Tomek": 2, "Ania": -1}
    warnings = logged_in.get("/api/shifts/schedule", params={"start": "2026-10-14", "end": "2026-10-15"}).json()["warnings"]
    assert warnings and warnings[0]["type"] == "rest" and warnings[0]["rest_minutes"] == 0


def test_notes(logged_in):
    assert logged_in.put("/api/shifts/notes/2026-10-20", json={"text": "dentysta 10:00", "reminder_time": "08:00"}).status_code == 200
    day = logged_in.get("/api/shifts/schedule", params={"start": "2026-10-20", "end": "2026-10-20"}).json()["days"][0]
    assert day["note"]["text"] == "dentysta 10:00"
    assert logged_in.put("/api/shifts/notes/2026-10-20", json={"text": ""}).json() == {"deleted": "2026-10-20"}


def test_preview_and_templates(logged_in):
    templates = logged_in.get("/api/shifts/templates").json()
    assert {"key": "4na4-dn", "name": "4 na 4: 2 dni, 2 noce, 4 wolne", "pattern": "2D 2N 4O"} in templates
    days = logged_in.post("/api/shifts/preview", json={"pattern": "4D 4O", "types": [D], "anchor": "2026-10-14", "start": "2026-10-14", "days": 8}).json()
    assert "".join(d["code"] for d in days) == "DDDDOOOO"
    assert logged_in.post("/api/shifts/preview", json={"pattern": "4X", "types": [D], "anchor": "2026-10-14", "start": "2026-10-14"}).status_code == 422


def test_ics_export_share_and_csv(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    ics = logged_in.get(f"/api/shifts/calendars/{cid}/export.ics", params={"start": "2026-10-14", "end": "2026-10-21"})
    assert ics.text.count("BEGIN:VEVENT") == 4 and "TRIGGER:-PT60M" in ics.text
    token = logged_in.post(f"/api/shifts/calendars/{cid}/share").json()["token"]
    anonymous = TestClient(logged_in.app)
    assert "BEGIN:VCALENDAR" in anonymous.get(f"/ics/{token}.ics").text
    logged_in.post(f"/api/shifts/calendars/{cid}/share", params={"enable": False})
    assert anonymous.get(f"/ics/{token}.ics").status_code == 404
    csv = logged_in.get(f"/api/shifts/calendars/{cid}/stats.csv", params={"start": "2026-10-14", "end": "2026-10-15"})
    assert csv.text.startswith("﻿data;kod;zmiana") and "2026-10-14;D;Dzień;work;06:00;18:00;720;690;" in csv.text


def test_requires_login(client):
    assert client.get("/api/shifts/calendars").status_code == 401


def test_now_next_and_off_block(logged_in):
    setup_calendar(logged_in, pattern="2D 2N 4O", anchor="2026-10-14")
    db = logged_in.app.state.db.session()
    try:
        during_day = shifts.now_and_next(db, datetime(2026, 10, 14, 9, 0, tzinfo=timezone.utc))
        assert during_day["current"]["code"] == "D" and during_day["next"]["day"] == "2026-10-15"
        off = shifts.now_and_next(db, datetime(2026, 10, 19, 12, 0, tzinfo=timezone.utc))
        assert off["current"] is None and off["off_block"]["day"] == 2 and off["off_block"]["of"] == 4
        assert off["next"]["day"] == "2026-10-22"
    finally:
        db.close()


def test_override_on_day_without_pattern(logged_in):
    cal = setup_calendar(logged_in, pattern=None, anchor=None)
    cid = cal["id"]
    assert logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-20", "code": "D"}).status_code == 200
    assert codes(logged_in, "2026-10-19", "2026-10-21", cid) == "ODO"


def test_export_import_round_trip_and_undo(logged_in):
    cal = setup_calendar(logged_in)
    cid = cal["id"]
    logged_in.post(f"/api/shifts/calendars/{cid}/overrides", json={"first": "2026-10-14", "last": "2026-10-15", "code": "U"})
    logged_in.put(f"/api/shifts/calendars/{cid}/pay-rules", json={"valid_from": "2026-01-01", "base_rate": 13.5})
    logged_in.put("/api/shifts/notes/2026-10-20", json={"text": "Dentysta", "reminder_time": "08:00"})
    exported = logged_in.get("/api/shifts/export.json")
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"]
    data = exported.json()
    assert data["format"] == "osobisty-asystent/grafik" and len(data["calendars"]) == 1
    assert "id" not in data["calendars"][0] and "share_token" not in data["calendars"][0]

    result = logged_in.post("/api/shifts/import.json", json=data).json()
    assert result == {"calendars": 1, "overrides": 2, "notes": 0}  # notatka na ten dzień już jest
    calendars = logged_in.get("/api/shifts/calendars").json()
    assert [c["name"] for c in calendars] == ["Praca", "Praca (import)"]
    imported = calendars[1]["id"]
    assert codes(logged_in, "2026-10-14", "2026-10-17", imported) == "UUNN"
    assert logged_in.get(f"/api/shifts/calendars/{imported}/pay-rules").json()[0]["base_rate"] == 13.5

    group = logged_in.get("/api/shifts/history").json()[0]
    assert group["summary"] == "Import grafiku z pliku"
    logged_in.post(f"/api/shifts/history/{group['group_id']}/undo")
    assert [c["name"] for c in logged_in.get("/api/shifts/calendars").json()] == ["Praca"]


def test_import_rejects_bad_files(logged_in):
    assert logged_in.post("/api/shifts/import.json", json={"format": "inny"}).status_code == 422
    bad_pattern = {"format": "osobisty-asystent/grafik", "version": 1, "calendars": [{"name": "X", "types": [D], "rosters": [{"pattern": "2Z", "anchor": "2026-10-14", "valid_from": "2026-10-14"}]}]}
    response = logged_in.post("/api/shifts/import.json", json=bad_pattern)
    assert response.status_code == 422 and "Z" in response.json()["detail"]
    broken = {"format": "osobisty-asystent/grafik", "version": 1, "calendars": [{"name": "X", "types": [{"name": "bez kodu"}]}]}
    assert logged_in.post("/api/shifts/import.json", json=broken).status_code == 422
    assert logged_in.get("/api/shifts/calendars").json() == []  # nic nie zostało zapisane w połowie
