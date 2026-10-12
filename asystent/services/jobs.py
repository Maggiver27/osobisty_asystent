"""Praca w tle serwera: powiadomienia (co 5 min i po każdej zmianie), raz na dobę święta z gov.uk i kopia bazy."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import date

from . import backups, settings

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
            daily_done = date.today()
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
