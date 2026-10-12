import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from asystent.__main__ import main
from asystent.db import Database
from asystent.services import backups


def make_db(tmp_path):
    db = Database(tmp_path / "data" / "asystent.db")
    db.migrate(tmp_path / "data" / "backups")
    return db


def test_auto_backup_once_a_day_with_retention_and_second_copy(tmp_path):
    db = make_db(tmp_path)
    directory = tmp_path / "data" / "backups"
    second = tmp_path / "dysk-D" / "Kopie"
    first = backups.auto_backup(db, directory, keep=2, copy_to=str(second))
    assert first is not None and (second / first.name).exists()
    assert backups.auto_backup(db, directory, keep=2) is None  # mniej niż doba od ostatniej
    # Kolejne doby: starsze kopie automatyczne znikają, ręczne zostają.
    for n, label in enumerate(["20260101-030000", "20260102-030000", "20260103-030000"]):
        (directory / f"asystent-{label}-auto.db").write_bytes(b"x")
    (directory / "asystent-20250101-030000-reczna.db").write_bytes(b"x")
    later = datetime.now(timezone.utc) + timedelta(days=2)
    assert backups.auto_backup(db, directory, keep=2, now=later) is not None
    autos = [b for b in backups.list_backups(directory) if b.label == "auto"]
    assert len(autos) == 2
    assert any(b.label == "reczna" for b in backups.list_backups(directory))
    db.dispose()


def test_find_rejects_paths(tmp_path):
    directory = tmp_path / "b"
    directory.mkdir()
    (directory / "asystent-20261012-030000-auto.db").write_bytes(b"x")
    assert backups.find(directory, "asystent-20261012-030000-auto.db") is not None
    assert backups.find(directory, "../asystent.db") is None
    assert backups.find(directory, "asystent-20261012-030000-auto.db/../../x") is None


def test_restore_round_trip(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setenv("ASYSTENT_DATA_DIR", str(data))
    monkeypatch.setenv("ASYSTENT_PORT", "9")  # nic tam nie słucha: serwer „zatrzymany”
    db = make_db(tmp_path)
    with db.engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO settings (key, value, updated_at) VALUES ('profile.name', '\"Przed\"', '2026-10-12 10:00:00')")
    copy = db.backup(data / "backups", "reczna")
    with db.engine.begin() as conn:
        conn.exec_driver_sql("UPDATE settings SET value = '\"Po\"' WHERE key = 'profile.name'")
    db.dispose()
    assert main(["restore", copy.name]) == 0
    with sqlite3.connect(data / "asystent.db") as conn:
        assert conn.execute("SELECT value FROM settings WHERE key = 'profile.name'").fetchone()[0] == '"Przed"'
    assert any(b.label == "przed-przywroceniem" for b in backups.list_backups(data / "backups"))


def test_restore_rejects_other_files(tmp_path, monkeypatch):
    monkeypatch.setenv("ASYSTENT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ASYSTENT_PORT", "9")
    junk = tmp_path / "zdjecie.db"
    junk.write_bytes(b"to nie jest baza" * 100)
    assert main(["restore", str(junk)]) == 1
    other = tmp_path / "inna.db"
    sqlite3.connect(other).execute("CREATE TABLE x (a)").connection.close()
    assert main(["restore", str(other)]) == 1


def test_backup_api(logged_in):
    assert logged_in.get("/api/backups").json()["items"] == []
    made = logged_in.post("/api/backups").json()
    assert made["label"] == "reczna" and made["size"] > 0
    listing = logged_in.get("/api/backups").json()
    assert [i["name"] for i in listing["items"]] == [made["name"]] and listing["keep"] == 14
    download = logged_in.get(f"/api/backups/{made['name']}")
    assert download.status_code == 200 and download.content.startswith(b"SQLite format 3")
    assert logged_in.get("/api/backups/..%2Fasystent.db").status_code == 404
    assert logged_in.put("/api/settings", json={"backup.copy_to": "Kopie"}).status_code == 422
    assert logged_in.put("/api/settings", json={"backup.copy_to": "D:\\Kopie"}).status_code == 200
    assert logged_in.put("/api/settings", json={"backup.keep": 0}).status_code == 422


@pytest.fixture
def anon(client):
    return client


def test_backup_api_requires_login(anon):
    assert anon.get("/api/backups").status_code == 401
    assert anon.post("/api/backups").status_code == 401
