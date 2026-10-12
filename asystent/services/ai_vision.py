"""Grafik ze zdjęcia (AI-08): zdjęcie lub zrzut grafiku z pracy → tabela dni i kodów → podgląd różnic → zapis.

Lokalnie model rozumiejący obrazy (np. gemma3 w Ollamie), w trybie hybryda/chmura opcjonalnie Claude.
Model tylko odczytuje tabelę; kody są sprawdzane z rodzajami zmian w grafiku, a zapis robisz Ty po podglądzie.
"""

from __future__ import annotations

import base64
import json
from datetime import date

from sqlalchemy.orm import Session

from . import settings, shifts
from .ai_llm import LlmError

SCHEMA = {
    "type": "object",
    "properties": {"days": {"type": "array", "items": {"type": "object", "properties": {"date": {"type": "string"}, "code": {"type": "string"}}, "required": ["date", "code"]}}},
    "required": ["days"],
}


class VisionError(ValueError):
    pass


def read_rota(db: Session, services, image: bytes, calendar_id: int, month: str | None = None, prefer_cloud: bool = False) -> dict:
    from . import ai_agent  # noqa: PLC0415

    calendar = shifts.get_calendar(db, calendar_id)
    types = shifts.types_of(db, calendar_id)
    legend = ", ".join(f"{t.code} = {t.name}" + (f" {t.start}–{t.end}" if t.start else "") for t in types)
    if len(image) > 8 * 1024 * 1024:
        raise VisionError("zdjęcie jest za duże (najwyżej 8 MB)")
    provider, note = ai_agent.provider_for(db, services, prefer_cloud, vision=True)
    prompt = (
        "To zdjęcie grafiku pracy. Odczytaj dla KAŻDEGO dnia datę i kod zmiany. "
        f"Dostępne kody: {legend}; dzień wolny oznacz kodem „-”. "
        + (f"Miesiąc grafiku: {month}. " if month else "")
        + 'Zwróć JSON: {"days": [{"date": "RRRR-MM-DD", "code": "D"}]}. Nie zgaduj dni, których nie widać.'
    )
    try:
        reply = provider.chat("Odczytujesz tabele z obrazów dokładnie i bez zgadywania.", [{"role": "user", "content": prompt}], [], images=[base64.b64encode(image).decode()], schema=SCHEMA)
        ai_agent._record_usage(db, reply, "vision")
    except LlmError as error:
        raise VisionError(str(error)) from error
    try:
        start = reply.text.find("{")
        data = json.loads(reply.text[start:] if start >= 0 else reply.text)
    except ValueError as error:
        raise VisionError("model nie zwrócił tabeli – spróbuj wyraźniejszego zdjęcia albo innego modelu") from error
    codes = {t.code.upper(): t.code for t in types}
    rows, problems = [], []
    for item in data.get("days", [])[:62]:
        try:
            day = date.fromisoformat(str(item.get("date"))[:10])
        except ValueError:
            problems.append(f"nieczytelna data: {item.get('date')!r}")
            continue
        raw = str(item.get("code") or "").strip().upper()
        if raw in ("-", "", "O", "OFF", "WOLNE"):
            code = shifts.OFF
        elif raw in codes:
            code = codes[raw]
        else:
            problems.append(f"{day}: nieznany kod {raw!r}")
            continue
        rows.append({"day": day.isoformat(), "code": code})
    rows.sort(key=lambda r: r["day"])
    current = {}
    if rows:
        _, items = shifts.instances(db, calendar, date.fromisoformat(rows[0]["day"]), date.fromisoformat(rows[-1]["day"]))
        for item in items:
            current.setdefault(item.day.isoformat(), []).append(item.shift.code)
    for row in rows:
        now = current.get(row["day"], [])
        row["current"] = "".join(now) or shifts.OFF
        row["changed"] = row["code"] != (now[0] if now else shifts.OFF)
    return {"calendar_id": calendar_id, "model": reply.model, "note": note, "rows": rows, "problems": problems, "mode": settings.get(db, "ai.mode")}


def apply_rows(db: Session, calendar_id: int, rows: list[dict]) -> int:
    """Zapisuje zatwierdzone dni jako wyjątki w grafiku (tylko te, które różnią się od wzorca)."""
    count = 0
    for row in rows:
        day = date.fromisoformat(row["day"])
        shifts.add_overrides(db, calendar_id, day, day, shifts.OverrideIn(code=row["code"], note="ze zdjęcia grafiku"))
        count += 1
    return count
