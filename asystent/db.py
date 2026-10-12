"""Baza SQLite: połączenie, migracje (Alembic) i kopie zapasowe."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _sqlite_pragmas(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        # URL.create nie parsuje ścieżki, więc „%”, spacje i „C:\\” w nazwach katalogów nie przeszkadzają.
        self.engine = create_engine(URL.create("sqlite", database=str(path)), connect_args={"check_same_thread": False})
        event.listen(self.engine, "connect", _sqlite_pragmas)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    def session(self) -> Session:
        return self._sessions()

    def alembic_config(self) -> AlembicConfig:
        cfg = AlembicConfig()
        cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
        # Alembic czyta opcje przez ConfigParser, w którym „%” jest znakiem specjalnym; na Windows ścieżka
        # ma dwukropek (C:), który w URL-u bywa kodowany jako %3A. Budujemy URL sami i podwajamy „%”.
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{self.path.as_posix()}".replace("%", "%%"))
        return cfg

    def current_revision(self) -> str | None:
        with self.engine.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()

    def head_revision(self) -> str | None:
        return ScriptDirectory.from_config(self.alembic_config()).get_current_head()

    def migrate(self, backup_dir: Path) -> Path | None:
        """Doprowadza schemat do najnowszej wersji. Przed zmianą istniejącej bazy robi kopię."""
        current = self.current_revision()
        if current == self.head_revision():
            return None
        backup = self.backup(backup_dir, "przed-migracja") if current is not None else None
        cfg = self.alembic_config()
        with self.engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        return backup

    def backup(self, backup_dir: Path, label: str = "kopia") -> Path:
        """Spójna kopia działającej bazy (API kopii SQLite, bezpieczne przy WAL)."""
        backup_dir.mkdir(parents=True, exist_ok=True)
        target = backup_dir / f"asystent-{datetime.now():%Y%m%d-%H%M%S}-{label}.db"
        source = sqlite3.connect(self.path)
        try:
            destination = sqlite3.connect(target)
            try:
                source.backup(destination)
            finally:
                destination.close()
        finally:
            source.close()
        return target

    def dispose(self) -> None:
        self.engine.dispose()
