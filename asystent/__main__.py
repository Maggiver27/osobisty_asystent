"""Uruchamianie: python -m asystent [serve | set-password | migrate | backup | restore PLIK | ai-eval [--model M]]."""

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


def _restore(config: Config, file: str | None) -> int:
    """Przywraca bazę z kopii. Asystent musi być zatrzymany (na Windows: Stop-Service OsobistyAsystent)."""
    from pathlib import Path

    from .services import backups

    if not file:
        print("Podaj plik kopii, np.: python -m asystent restore asystent-20261012-030000-auto.db", file=sys.stderr)
        for item in backups.list_backups(config.backup_dir)[:10]:
            print(f"  {item.path.name}", file=sys.stderr)
        return 1
    import httpx

    try:
        httpx.get(f"http://127.0.0.1:{config.port}/api/health/live", timeout=2)
        print("Asystent działa: najpierw go zatrzymaj (Windows: Stop-Service OsobistyAsystent).", file=sys.stderr)
        return 1
    except httpx.HTTPError:
        pass  # serwer nie odpowiada, można bezpiecznie podmienić bazę
    source = Path(file)
    if not source.exists() and (config.backup_dir / file).exists():
        source = config.backup_dir / file
    try:
        safety = backups.restore(config, source)
    except backups.RestoreError as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1
    Database(config.db_path).migrate(config.backup_dir)  # starsza kopia dostaje nowsze tabele
    print(f"Przywrócono z {source}.{f' Poprzednia baza: {safety}' if safety else ''}")
    return 0


def _ai_eval(config: Config, models: list[str], output: str | None) -> int:
    """AI-13: sprawdzian modeli z Ollamy na zestawie poleceń PL/EN (nic nie jest wykonywane)."""
    import json

    from .services import ai_agent, ai_eval, settings
    from .services.ai_llm import LlmError
    from .services.holidays import HolidayService
    from .services.weather import WeatherService

    db = Database(config.db_path)
    db.migrate(config.backup_dir)
    services = ai_agent.Services(ollama_url=config.ollama_url, holidays=HolidayService(config.data_dir / "holidays-uk.json"), weather=WeatherService(config.weather_url))

    def progress(model: str, row: dict) -> None:
        mark = "OK " if row["args_ok"] else ("~  " if row["tool_ok"] else "ŹLE")
        print(f"  [{mark}] {model:<24} {row['seconds']:>5.1f} s  {row['text'][:48]:<48} → {row['tool'] or '(odpowiedź)'} {row['error'] or ''}")

    with db.session() as session:
        try:
            report = ai_eval.run(session, services, models or [settings.get(session, "ai.model")], progress=progress)
        except LlmError as error:
            print(f"Błąd: {error}", file=sys.stderr)
            return 1
    print()
    print(f"{'model':<28}{'narzędzie':>10}{'argumenty':>11}{'śr. czas':>10}  natywne")
    for result in report["results"]:
        print(f"{result['model']:<28}{result['tool_accuracy']:>10.0%}{result['args_accuracy']:>11.0%}{result['avg_seconds']:>9.1f}s  {'tak' if result['native_tools'] else 'nie (JSON)'}")
    if output:
        with open(output, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print(f"Szczegóły: {output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m asystent", description="Osobisty asystent")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "set-password", "migrate", "backup", "restore", "ai-eval"])
    parser.add_argument("file", nargs="?", help="plik kopii (dla restore)")
    parser.add_argument("--model", action="append", default=[], help="model z Ollamy do sprawdzianu (można podać kilka razy)")
    parser.add_argument("--output", help="zapis wyników sprawdzianu do pliku JSON")
    args = parser.parse_args(argv)
    config = Config.from_env()
    config.data_dir.mkdir(parents=True, exist_ok=True)
    if args.command == "restore":
        return _restore(config, args.file)
    if args.command == "ai-eval":
        return _ai_eval(config, args.model, args.output)
    commands = {"serve": _serve, "set-password": _set_password, "migrate": _migrate, "backup": _backup}
    return commands[args.command](config)


if __name__ == "__main__":
    sys.exit(main())
