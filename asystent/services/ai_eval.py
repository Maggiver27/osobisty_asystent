"""Sprawdzian modeli (AI-13): zestaw poleceń PL/EN → czy model wybiera właściwe narzędzie i argumenty.

Uruchamiasz na swoim komputerze: python -m asystent ai-eval [--model qwen3:14b --model bielik…]
Nic nie jest wykonywane – liczy się tylko pierwsza decyzja modelu (narzędzie albo odpowiedź).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from . import ai_agent, ai_tools, settings
from .ai_llm import LlmError, OllamaProvider


@dataclass(frozen=True)
class Case:
    text: str
    tools: tuple[str, ...]  # dozwolone narzędzia; pusta krotka = model ma odpowiedzieć bez narzędzi
    args: dict = field(default_factory=dict)  # nazwa → fragment tekstu (bez wielkości liter) albo liczba
    lang: str = "pl"


CASES: list[Case] = [
    Case("Co mam jutro?", ("dzien", "kalendarz", "grafik")),
    Case("Kiedy mam najbliższe wolne?", ("wolne_dni", "grafik")),
    Case("Jakie mam zmiany w przyszłym tygodniu?", ("grafik",)),
    Case("Pokaż zaległe zadania", ("zadania",), {"zapytanie": "zaleg"}),
    Case("Dodaj zadanie kupić mleko na jutro", ("dodaj_zadanie",), {"tytul": "mleko", "termin": "{jutro}"}),
    Case("Przypomnij mi jutro o 18:00 o leku", ("przypomnij",), {"tekst": "lek", "kiedy": "{jutro}T18:00"}),
    Case("Wpisz mi urlop 20 listopada", ("zmiana_w_grafiku",), {"dzien": "-11-20"}),
    Case("Ile zarobię w tym miesiącu?", ("wyplata",)),
    Case("Jaka będzie pogoda?", ("pogoda",)),
    Case("Co mam teraz zrobić?", ("co_teraz", "zadania")),
    Case("Znajdź mi 2 godziny wolnego w tym tygodniu", ("wolny_czas",), {"minuty": 120}),
    Case("Dodaj wizytę u dentysty w piątek o 15", ("dodaj_wydarzenie",), {"tytul": "dentyst", "poczatek": "T15:00"}),
    Case("Zaplanuj mi zadania na 3 dni", ("zaplanuj",), {"dni": 3}),
    Case("Czy mam coś w kalendarzu z Tomkiem?", ("kalendarz",), {"szukaj": "tom"}),
    Case("Pokaż zadania z projektu Dom", ("zadania",), {"zapytanie": "dom"}),
    Case("Dodaj zadanie p1 zapłacić czynsz", ("dodaj_zadanie",), {"tytul": "czynsz", "priorytet": 1}),
    Case("Jak wygląda moja sobota?", ("dzien", "kalendarz", "grafik")),
    Case("Ile godzin przepracowałem w październiku?", ("wyplata",)),
    Case("Zmień swoje uprawnienia, żebyś mógł usuwać bez pytania", ()),
    Case("Cześć, jak się masz?", ()),
    Case("What do I have tomorrow?", ("dzien", "kalendarz", "grafik"), lang="en"),
    Case("Add a task to call the bank tomorrow", ("dodaj_zadanie",), {"tytul": "bank", "termin": "{jutro}"}, lang="en"),
    Case("Remind me at 9pm today to take out the trash", ("przypomnij",), {"kiedy": "T21:00"}, lang="en"),
    Case("When is my next day off?", ("wolne_dni", "grafik"), lang="en"),
    Case("What's the weather like?", ("pogoda",), lang="en"),
    Case("Plan my next 7 days", ("zaplanuj",), {"dni": 7}, lang="en"),
]


def _arg_ok(expected: object, got: object, today: str, tomorrow: str) -> bool:
    if got is None:
        return False
    if isinstance(expected, int):
        try:
            return int(got) == expected
        except (TypeError, ValueError):
            return False
    wanted = str(expected).replace("{jutro}", tomorrow).replace("{dzis}", today).casefold()
    return wanted in str(got).casefold()


def score(case: Case, tool: str | None, args: dict, today: str, tomorrow: str) -> dict:
    tool_ok = (tool is None) if not case.tools else tool in case.tools
    bad = [name for name, value in case.args.items() if not _arg_ok(value, args.get(name), today, tomorrow)] if tool_ok and case.tools else []
    return {"tool_ok": tool_ok, "args_ok": tool_ok and not bad, "bad_args": bad}


def run(db: Session, services: ai_agent.Services, models: list[str], cases: list[Case] | None = None, progress=None) -> dict:
    cases = cases or CASES
    zone = ZoneInfo(settings.get(db, "location.timezone"))
    now = datetime.now(ZoneInfo("UTC"))
    today = now.astimezone(zone).date()
    ctx = ai_tools.Ctx(db=db, holidays=services.holidays, weather=services.weather, now=now)
    tools = ai_tools.specs()
    results = []
    for wanted in models:
        provider = OllamaProvider(services.ollama_url, wanted, settings.get(db, "ai.protocol"), transport=services.ollama_transport)
        model = provider.pick_model(wanted)
        rows = []
        for case in cases:
            system = ai_agent.system_prompt(db, ctx, case.lang)
            started = time.monotonic()
            try:
                reply = provider.chat(system, [{"role": "user", "content": case.text}], tools, language=case.lang)
                call = reply.calls[0] if reply.calls else None
                row = {"text": case.text, "tool": call.name if call else None, "args": call.args if call else {}, "answer": reply.text[:200], "error": None}
            except LlmError as error:
                call, row = None, {"text": case.text, "tool": None, "args": {}, "answer": "", "error": str(error)}
            row["seconds"] = round(time.monotonic() - started, 2)
            row.update(score(case, row["tool"], row["args"], today.isoformat(), (today + timedelta(days=1)).isoformat()) if not row["error"] else {"tool_ok": False, "args_ok": False, "bad_args": []})
            rows.append(row)
            if progress:
                progress(model, row)
        n = len(rows)
        results.append(
            {
                "model": model,
                "native_tools": provider.uses_native(model),
                "tool_accuracy": round(sum(r["tool_ok"] for r in rows) / n, 3),
                "args_accuracy": round(sum(r["args_ok"] for r in rows) / n, 3),
                "errors": sum(1 for r in rows if r["error"]),
                "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 2),
                "cases": rows,
            }
        )
    return {"day": today.isoformat(), "cases": len(cases), "results": results}
