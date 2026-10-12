"""Uruchamianie: python -m asystent [serve | set-password | migrate | backup]."""

from __future__ import annotations

import argparse
import getpass
import sys

from .config import Config
from .db import Database


def _serve(config: Config) -> int:
    import uvicorn

    from .app import create_app

    uvicorn.run(create_app(config), host=config.host, port=config.port, log_level="info")
    return 0


def _set_password(config: Config) -> int:
    """Awaryjne ustawienie hasła z konsoli komputera (np. gdy zapomnisz hasła)."""
    from .services import auth

    db = Database(config.db_path)
    db.migrate(config.backup_dir)
    first = getpass.getpass("Nowe hasło: ")
    if first != getpass.getpass("Powtórz hasło: "):
        print("Hasła się różnią.", file=sys.stderr)
        return 1
    with db.session() as session:
        try:
            auth.set_password(session, first)
        except auth.AuthError as error:
            print(f"Błąd: {error}", file=sys.stderr)
            return 1
    print("Hasło ustawione. Wszystkie urządzenia zostały wylogowane.")
    return 0


def _migrate(config: Config) -> int:
    backup = Database(config.db_path).migrate(config.backup_dir)
    print(f"Schemat aktualny.{f' Kopia przed migracją: {backup}' if backup else ''}")
    return 0


def _backup(config: Config) -> int:
    print(Database(config.db_path).backup(config.backup_dir, "reczna"))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m asystent", description="Osobisty asystent")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "set-password", "migrate", "backup"])
    args = parser.parse_args(argv)
    config = Config.from_env()
    config.data_dir.mkdir(parents=True, exist_ok=True)
    commands = {"serve": _serve, "set-password": _set_password, "migrate": _migrate, "backup": _backup}
    return commands[args.command](config)


if __name__ == "__main__":
    sys.exit(main())
