"""Kopie zapasowe bazy: automatyczna co dobę (gdy komputer działa), ręczna, kopia w drugim miejscu, przywracanie.

Kopia to spójny plik SQLite (API kopii SQLite, bezpieczne przy pracującym serwerze). Przywracanie robi się
przy zatrzymanym asystencie: `python -m asystent restore <plik>` (najpierw zapisuje kopię bieżącej bazy).
"""

from __future__ import annotations

import re
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..db import Database

AUTO = "auto"
NAME = re.compile(r"^asystent-(\d{8}-\d{6})-([a-z-]+)\.db$")
AUTO_EVERY = timedelta(hours=23)


@dataclass(frozen=True)
class BackupFile:
    path: Path
    label: str
    created: datetime
    size: int

    def as_dict(self) -> dict:
        return {"name": self.path.name, "label": self.label, "created": self.created.isoformat(), "size": self.size}


def list_backups(directory: Path) -> list[BackupFile]:
    """Kopie w katalogu, od najnowszej. Pliki o innych nazwach są pomijane."""
    if not directory.is_dir():
        return []
    found = []
    for path in directory.iterdir():
        match = NAME.match(path.name)
        if not match or not path.is_file():
            continue
        created = datetime.strptime(match.group(1), "%Y%m%d-%H%M%S").astimezone(timezone.utc)
        found.append(BackupFile(path, match.group(2), created, path.stat().st_size))
    return sorted(found, key=lambda b: (b.created, b.path.name), reverse=True)


def find(directory: Path, name: str) -> Path | None:
    """Plik kopii po nazwie; nazwy spoza wzorca (np. ze ścieżką) nie przechodzą."""
    if not NAME.match(name):
        return None
    path = directory / name
    return path if path.is_file() else None


def _prune(directory: Path, keep: int) -> None:
    autos = [b for b in list_backups(directory) if b.label == AUTO]
    for old in autos[keep:]:
        old.path.unlink(missing_ok=True)


def auto_backup(db: Database, directory: Path, keep: int, copy_to: str = "", now: datetime | None = None) -> Path | None:
    """Kopia automatyczna, jeśli ostatnia jest starsza niż ~doba. Zostawia `keep` najnowszych (także w drugim miejscu)."""
    now = now or datetime.now(timezone.utc)
    latest = next((b for b in list_backups(directory) if b.label == AUTO), None)
    if latest is not None and now - latest.created < AUTO_EVERY:
        return None
    path = db.backup(directory, AUTO)
    _prune(directory, keep)
    if copy_to:
        target = Path(copy_to)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target / path.name)
        _prune(target, keep)
    return path


class RestoreError(RuntimeError):
    pass


def restore(config, source: Path) -> Path | None:
    """Zastępuje bazę zawartością kopii. Wcześniej zapisuje kopię bieżącej bazy (label „przed-przywroceniem”)."""
    if not source.is_file():
        raise RestoreError(f"nie ma pliku {source}")
    check = sqlite3.connect(source)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RestoreError("plik kopii jest uszkodzony")
        if not check.execute("SELECT name FROM sqlite_master WHERE name = 'alembic_version'").fetchone():
            raise RestoreError("to nie jest kopia bazy asystenta")
    except sqlite3.DatabaseError as error:
        raise RestoreError(f"to nie jest plik bazy SQLite: {error}") from error
    finally:
        check.close()  # na Windows otwarty plik blokowałby dalsze operacje
    db = Database(config.db_path)
    try:
        safety = db.backup(config.backup_dir, "przed-przywroceniem") if config.db_path.exists() else None
    finally:
        db.dispose()
    src = sqlite3.connect(source)
    dst = sqlite3.connect(config.db_path)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    return safety
