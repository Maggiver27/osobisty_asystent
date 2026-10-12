"""Praca w tle serwera: powiadomienia (co 5 min i po każdej zmianie), subskrypcje kalendarzy, raz na dobę
święta z gov.uk, kopia bazy i opróżnianie kosza."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import date

from . import agenda, backups, events, settings, taskrules, tasks

log = logging.getLogger(__name__)


@dataclass
class JobsStatus:
    last_backup_error: str | None = None
    last_backup: str | None = None


async def run(config, database, holidays, notifier, status: JobsStatus) -> None:
    notifier.attach()
    daily_done: date | None = None
    while True:
        if daily_done != date.today():
            if await asyncio.to_thread(holidays.refresh):
                log.info("Święta UK odświeżone z gov.uk")
            await asyncio.to_thread(_auto_backup, config, database, status)
            await asyncio.to_thread(_purge_trash, database)
            daily_done = date.today()
        await asyncio.to_thread(_refresh_subscriptions, database)
        await asyncio.to_thread(notifier.sync_with_session, database, holidays)
        await notifier.wait()


def _auto_backup(config, database, status: JobsStatus) -> None:
    with database.session() as db:
        keep = int(settings.get(db, "backup.keep"))
        copy_to = str(settings.get(db, "backup.copy_to"))
    try:
        path = backups.auto_backup(database, config.backup_dir, keep, copy_to)
    except OSError as error:
        status.last_backup_error = f"{error.__class__.__name__}: {error}"
        log.error("Kopia zapasowa nie powiodła się: %s", error)
        return
    status.last_backup_error = None
    if path is not None:
        status.last_backup = path.name
        log.info("Kopia zapasowa: %s", path)


def _purge_trash(database) -> None:
    with database.session() as db:
        removed = events.purge(db)
        removed_tasks = tasks.purge(db)
        applied = taskrules.run_daily(db)
    if removed:
        log.info("Kosz kalendarza: trwale usunięto %d wydarzeń starszych niż 30 dni", removed)
    if removed_tasks:
        log.info("Kosz zadań: trwale usunięto %d pozycji starszych niż 30 dni", removed_tasks)
    if applied:
        log.info("Automatyzacje zadań: zmieniono %d zadań", applied)


def _refresh_subscriptions(database) -> None:
    with database.session() as db:
        for calendar in agenda.due_subscriptions(db):
            result = agenda.refresh_subscription(db, calendar)
            if not result["ok"]:
                log.warning("Subskrypcja %s: %s", calendar.name, result["error"])
