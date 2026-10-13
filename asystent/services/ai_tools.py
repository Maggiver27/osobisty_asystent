"""Narzędzia asystenta AI (AI-04): odczyt (grafik, kalendarz, zadania, wolny czas, wypłata, pogoda)
i działania (zadania, wydarzenia, grafik, planer, przypomnienia).

Działania nie wykonują się od razu: model dostaje podgląd, a wykonanie idzie według uprawnień
(Wyłączone / Pytaj mnie / Rób sam). Asystent nie ma narzędzi do zmiany ustawień ani swoich uprawnień.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from . import agenda, events, library, planner, quickadd, settings, shifts, taskquery
from . import tasks as T
from .ai_llm import ToolSpec

SOURCE = "asystent"


class ToolError(ValueError):
    pass


@dataclass
class Ctx:
    db: Session
    holidays: object
    weather: object | None = None
    cloud: bool = False  # odpowiedź idzie do modelu w chmurze: bez szczegółów prywatnych wpisów
    now: datetime = field(default_factory=lambda: datetime.now(ZoneInfo("UTC")))

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(settings.get(self.db, "location.timezone"))

    @property
    def today(self) -> date:
        return self.now.astimezone(self.zone).date()


@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    kind: str  # read | action
    run: Callable[[Ctx, dict], object]  # odczyt: dane; działanie: (podgląd, parametry do wykonania)
    category: str = ""
    execute: Callable[[Ctx, dict], dict] | None = None


# --- parametry ----------------------------------------------------------------------------------------


def _schema(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


S = {"type": "string"}
I = {"type": "integer"}  # noqa: E741
B = {"type": "boolean"}


def check_args(spec: ToolSpec, args: dict) -> dict:
    """Sprawdza argumenty od modelu (wymagane pola, typy, wartości z listy). Nieznane pola są pomijane."""
    if not isinstance(args, dict):
        raise ToolError("argumenty narzędzia muszą być obiektem")
    props = spec.parameters.get("properties", {})
    out = {}
    for name in spec.parameters.get("required", []):
        if args.get(name) in (None, ""):
            raise ToolError(f"brak parametru {name}")
    for name, value in args.items():
        if name not in props or value is None:
            continue
        rule = props[name]
        kind = rule.get("type")
        if kind == "integer":
            try:
                value = int(value)
            except (TypeError, ValueError) as error:
                raise ToolError(f"{name}: liczba całkowita") from error
        elif kind == "boolean":
            value = value if isinstance(value, bool) else str(value).lower() in ("true", "1", "tak", "yes")
        elif kind == "array":
            value = value if isinstance(value, list) else [x.strip() for x in str(value).split(",") if x.strip()]
        else:
            value = str(value)
        if "enum" in rule and value not in rule["enum"]:
            raise ToolError(f"{name}: dozwolone {', '.join(map(str, rule['enum']))}")
        out[name] = value
    return out


def _day(ctx: Ctx, value: str | None, default: date | None = None) -> date:
    if not value:
        if default is None:
            raise ToolError("brak daty")
        return default
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        parsed = quickadd.parse(text, ctx.now.astimezone(ctx.zone).replace(tzinfo=None))
        if parsed.day is None:
            raise ToolError(f"nie rozumiem daty {value!r} (podaj RRRR-MM-DD)") from None
        return parsed.day


def _moment(ctx: Ctx, value: str, all_day: bool = False) -> str:
    """Data albo data z godziną (lokalnie): ISO albo zwykły tekst („jutro 15:00”)."""
    text = str(value).strip()
    try:
        if len(text) <= 10:
            return date.fromisoformat(text).isoformat()
        moment = datetime.fromisoformat(text)
        if moment.tzinfo is not None:
            moment = moment.astimezone(ctx.zone).replace(tzinfo=None)
        return moment.replace(second=0, microsecond=0).isoformat(timespec="seconds")
    except ValueError:
        parsed = quickadd.parse(text, ctx.now.astimezone(ctx.zone).replace(tzinfo=None))
        if parsed.day is None and parsed.start is None:
            raise ToolError(f"nie rozumiem terminu {value!r} (podaj RRRR-MM-DDTGG:MM)") from None
        day = parsed.day or ctx.today
        if parsed.start is None or all_day:
            return day.isoformat()
        return datetime.combine(day, parsed.start).isoformat(timespec="seconds")


def _range(ctx: Ctx, args: dict, days: int = 7, limit: int = 62) -> tuple[date, date]:
    first = _day(ctx, args.get("od"), ctx.today)
    last = _day(ctx, args.get("do"), first + timedelta(days=days - 1))
    if last < first:
        first, last = last, first
    if (last - first).days > limit:
        raise ToolError(f"zakres najwyżej {limit} dni")
    return first, last


def _hhmm(value: str | None, zone: ZoneInfo) -> str:
    return datetime.fromisoformat(value).astimezone(zone).strftime("%H:%M") if value else ""


# --- odczyt -------------------------------------------------------------------------------------------


def grafik(ctx: Ctx, args: dict) -> dict:
    first, last = _range(ctx, args, 14)
    data = shifts.schedule(ctx.db, ctx.holidays, first, last)
    mine = {c.id for c in shifts.calendars(ctx.db) if c.owner == "me"}
    days = []
    for day in data["days"]:
        own = [s for s in day["shifts"] if s["calendar_id"] in mine]
        days.append(
            {
                "dzien": day["date"],
                "zmiany": [f"{s['code']} {s['name']}" + (f" {_hhmm(s['start'], ctx.zone)}–{_hhmm(s['end'], ctx.zone)}" if s.get("start") else "") for s in own if s["kind"] != "off"] or ["wolne"],
                "swieta": [h["name_pl"] for h in day["holidays"]],
                "notatka": (day["note"] or {}).get("text"),
            }
        )
    return {"zrodlo": "grafik", "dni": days, "ostrzezenia": [f"krótki odpoczynek przed {w['day']} ({w['rest_minutes'] // 60} h)" for w in data["warnings"]]}


def wolne_dni(ctx: Ctx, args: dict) -> dict:
    first, last = _range(ctx, args, 31)
    data = grafik(ctx, {"od": first.isoformat(), "do": last.isoformat()})
    return {"zrodlo": "grafik", "wolne": [d["dzien"] for d in data["dni"] if d["zmiany"] == ["wolne"]]}


def kalendarz(ctx: Ctx, args: dict) -> dict:
    first, last = _range(ctx, args, 7)
    start = datetime.combine(first, datetime.min.time(), ctx.zone)
    end = datetime.combine(last + timedelta(days=1), datetime.min.time(), ctx.zone)
    needle = str(args.get("szukaj") or "").casefold()
    out = []
    for occ in events.occurrences(ctx.db, start, end):
        event = occ.event
        private = event.privacy == "private"
        if needle and needle not in f"{event.summary} {event.location} {event.description}".casefold():
            continue
        when = occ.start.isoformat() if event.all_day else occ.start.astimezone(ctx.zone).strftime("%Y-%m-%d %H:%M")
        out.append(
            {
                "id": event.id,
                "tytul": "Zajęty (prywatne)" if private and ctx.cloud else event.summary,
                "kiedy": when,
                "do": occ.end.isoformat() if event.all_day else occ.end.astimezone(ctx.zone).strftime("%H:%M"),
                "caly_dzien": event.all_day,
                "miejsce": "" if private and ctx.cloud else event.location,
                "cykliczne": events.is_recurring(event),
            }
        )
    return {"zrodlo": "kalendarz", "wydarzenia": out[:100]}


def zadania(ctx: Ctx, args: dict) -> dict:
    query = str(args.get("zapytanie") or "dziś")
    try:
        rows, _ = taskquery.run(ctx.db, query, limit=60)
    except taskquery.QueryError as error:
        raise ToolError(f"zapytanie: {error}") from error
    names = {p.id: p.name for p in T.projects(ctx.db)}
    return {
        "zrodlo": "zadania",
        "zadania": [
            {
                "id": t.id,
                "tytul": "(prywatne)" if t.private and ctx.cloud else t.title,
                "termin": t.due,
                "priorytet": f"P{t.priority}",
                "projekt": names.get(t.project_id, "Skrzynka"),
                "etykiety": t.labels,
                "status": t.status,
                "szacunek_min": t.estimate_minutes,
                "zrobione": t.completed_at is not None,
            }
            for t in rows
        ],
    }


def wolny_czas(ctx: Ctx, args: dict) -> dict:
    first, last = _range(ctx, args, 7, 31)
    minutes = int(args.get("minuty") or 60)
    return {"zrodlo": "planer (grafik, sen po nocce, kalendarz)", "okna": planner.find_slots(ctx.db, minutes, first, last, limit=8)}


def dzien(ctx: Ctx, args: dict) -> dict:
    day = _day(ctx, args.get("dzien"), ctx.today)
    summary = planner.day_summary(ctx.db, day)
    events_today = kalendarz(ctx, {"od": day.isoformat(), "do": day.isoformat()})["wydarzenia"]
    due = zadania(ctx, {"zapytanie": f"termin = {day.isoformat()}"})["zadania"]
    return {"zrodlo": "grafik, kalendarz, zadania", "dzien": day.isoformat(), "zmiany": summary["shifts"] or ["wolne"], "po_nocce": summary["after_night"], "wolne_minuty": summary["free_minutes"], "wydarzenia": events_today, "zadania": due}


def wyplata(ctx: Ctx, args: dict) -> dict:
    first, last = _range(ctx, args, 31, 400)
    mine = [c for c in shifts.calendars(ctx.db) if c.owner == "me"]
    if not mine:
        return {"zrodlo": "grafik", "blad": "brak grafiku"}
    out = []
    for calendar in mine:
        data = shifts.stats(ctx.db, ctx.holidays, calendar.id, first, last)
        pay = data.get("pay") or {}
        out.append(
            {
                "grafik": calendar.name,
                "godziny": round(data.get("worked_minutes", 0) / 60, 1),
                "nocki": data.get("nights"),
                "wyplata_brutto": pay.get("gross"),
                "waluta": pay.get("currency"),
                "dni_wg_kodu": data.get("days_by_code"),
                "uwaga": None if pay else "brak stawek w ustawieniach grafiku – podaję tylko godziny",
            }
        )
    return {"zrodlo": "grafik (stawki z ustawień)", "od": first.isoformat(), "do": last.isoformat(), "wyniki": out}


def pogoda(ctx: Ctx, args: dict) -> dict:
    if ctx.weather is None:
        return {"zrodlo": "pogoda", "blad": "brak usługi pogody"}
    values = settings.get_all(ctx.db)
    data = ctx.weather.get(values["location.latitude"], values["location.longitude"], values["location.timezone"], values["location.name"])
    if not data.get("available"):
        return {"zrodlo": "pogoda", "blad": "pogoda niedostępna (brak internetu?)"}
    return {"zrodlo": "Open-Meteo", "teraz": data["current"], "dni": data["daily"][:7], "miejsce": data["location"]}


def co_teraz(ctx: Ctx, args: dict) -> dict:
    """ZAD-80: co zrobić teraz – wg czasu do zmiany, energii (po nocce lżej), priorytetu i terminów."""
    now_next = shifts.now_and_next(ctx.db, ctx.now)
    summary = planner.day_summary(ctx.db, ctx.today)
    rows = T.all_tasks(ctx.db)
    blocked = T.blocked_ids(ctx.db, rows)
    iso = ctx.today.isoformat()
    minutes_left = None
    if now_next.get("current"):
        return {"zrodlo": "grafik", "rada": f"Jesteś na zmianie ({now_next['current']['name']}) – zadania poczekają do jej końca."}
    if now_next.get("next"):
        minutes_left = int((datetime.fromisoformat(now_next["next"]["start"]) - ctx.now).total_seconds() // 60)
    candidates = [
        t
        for t in rows
        if t.id not in blocked and t.status in ("todo", "doing") and (not t.start_date or t.start_date <= iso) and (t.top3 == iso or t.my_day == iso or (t.due and t.due[:10] <= iso) or t.priority == 1)
    ]
    tired = summary["after_night"] or summary["heavy"]
    candidates.sort(key=lambda t: (t.top3 != iso, tired and t.energy == "high", t.priority, t.deadline or "9999", t.due or "9999"))
    if minutes_left is not None:
        fitting = [t for t in candidates if (t.estimate_minutes or 30) <= max(0, minutes_left - 30)]
        candidates = fitting or candidates
    pick = candidates[:3]
    return {
        "zrodlo": "zadania, grafik, planer",
        "minut_do_zmiany": minutes_left,
        "po_nocce": summary["after_night"],
        "propozycje": [{"id": t.id, "tytul": t.title, "priorytet": f"P{t.priority}", "szacunek_min": t.estimate_minutes, "energia": t.energy, "termin": t.due} for t in pick],
    }


# --- działania: podgląd i wykonanie --------------------------------------------------------------------


def _project_id(ctx: Ctx, name: str | None) -> tuple[int | None, str]:
    if not name:
        return None, "Skrzynka"
    wanted = name.strip().lstrip("#").casefold()
    for project in T.projects(ctx.db, include_archived=False):
        if project.name.casefold() == wanted:
            return project.id, project.name
    for project in T.projects(ctx.db, include_archived=False):
        if project.name.casefold().startswith(wanted):
            return project.id, project.name
    return None, f"Skrzynka (projektu „{name}” nie ma)"


def dodaj_zadanie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    project_id, project_name = _project_id(ctx, args.get("projekt"))
    data: dict = {"title": args["tytul"].strip()[:500], "project_id": project_id}
    if args.get("termin"):
        data["due"] = _moment(ctx, args["termin"])
    if args.get("priorytet"):
        data["priority"] = int(str(args["priorytet"]).lstrip("pP") or 4)
    if args.get("etykiety"):
        data["labels"] = args["etykiety"]
    if args.get("szacunek_min"):
        data["estimate_minutes"] = int(args["szacunek_min"])
    if args.get("notatka"):
        data["notes"] = str(args["notatka"])[:5000]
    if args.get("przypomnienie_min") is not None and data.get("due"):
        data["reminders"] = [{"minutes": int(args["przypomnienie_min"])}]
    T.clean_task(ctx.db, data)  # błędy od razu, nie dopiero przy zatwierdzeniu
    parts = [f"Nowe zadanie: „{data['title']}”", project_name]
    if data.get("due"):
        parts.append(f"termin {data['due'].replace('T', ' ')[:16]}")
    if data.get("priority"):
        parts.append(f"P{data['priority']}")
    if data.get("labels"):
        parts.append(" ".join(f"@{x}" for x in data["labels"]))
    return ", ".join(parts), data


def _exec_create_task(ctx: Ctx, data: dict) -> dict:
    task = T.create_task(ctx.db, data, SOURCE)
    return {"task_id": task.id, "title": task.title}


def odhacz_zadanie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    task = T.get_task(ctx.db, int(args["id"]))
    return f"Oznaczę jako zrobione: „{task.title}”", {"id": task.id}


def _exec_complete(ctx: Ctx, data: dict) -> dict:
    return T.complete_task(ctx.db, data["id"], SOURCE)


def przesun_zadanie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    task = T.get_task(ctx.db, int(args["id"]))
    due = _moment(ctx, args["termin"])
    return f"Nowy termin „{task.title}”: {due.replace('T', ' ')[:16]}", {"id": task.id, "due": due}


def _exec_move_task(ctx: Ctx, data: dict) -> dict:
    task = T.update_task(ctx.db, data["id"], {"due": data["due"]}, SOURCE)
    return {"task_id": task.id, "due": task.due}


def dodaj_wydarzenie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    all_day = bool(args.get("caly_dzien"))
    start = _moment(ctx, args["poczatek"], all_day)
    if len(start) == 10:
        all_day = True
    data: dict = {"summary": args["tytul"].strip()[:500], "start": start, "all_day": all_day, "tz": str(ctx.zone)}
    if args.get("koniec"):
        data["end"] = _moment(ctx, args["koniec"], all_day)
    elif not all_day:
        minutes = int(args.get("minuty") or 60)
        data["end"] = (datetime.fromisoformat(start) + timedelta(minutes=minutes)).isoformat(timespec="seconds")
    if args.get("miejsce"):
        data["location"] = str(args["miejsce"])[:500]
    if args.get("powtarzanie"):
        data["rrule"] = str(args["powtarzanie"])
    if args.get("przypomnienie_min") is not None:
        data["reminders"] = [{"minutes": int(args["przypomnienie_min"])}]
    events.ensure_default(ctx.db, str(ctx.zone))
    data["calendar_id"] = next(c.id for c in events.calendars(ctx.db) if c.kind == "local")
    events.clean(ctx.db, data)
    when = start.replace("T", " ")[:16] + (f"–{data['end'][11:16]}" if not all_day and data.get("end") else "")
    return f"Nowe wydarzenie: „{data['summary']}”, {when}" + (f", {data['location']}" if data.get("location") else "") + (" (powtarza się)" if data.get("rrule") else ""), data


def _exec_create_event(ctx: Ctx, data: dict) -> dict:
    event = events.create_event(ctx.db, data, SOURCE)
    return {"event_id": event.id, "title": event.summary}


def przesun_wydarzenie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    event = events.get_event(ctx.db, int(args["id"]))
    start = _moment(ctx, args["poczatek"], event.all_day)
    old_start = datetime.fromisoformat(event.start_local) if not event.all_day else None
    data: dict = {"start": start, "tz": str(ctx.zone)}
    if args.get("koniec"):
        data["end"] = _moment(ctx, args["koniec"], event.all_day)
    elif old_start is not None:
        length = datetime.fromisoformat(event.end_local) - old_start
        data["end"] = (datetime.fromisoformat(start) + length).isoformat(timespec="seconds")
    series = " (cała seria)" if events.is_recurring(event) else ""
    return f"Przesunę „{event.summary}”{series} na {start.replace('T', ' ')[:16]}", {"id": event.id, **data}


def _exec_move_event(ctx: Ctx, data: dict) -> dict:
    event_id = data.pop("id")
    event = events.update_event(ctx.db, event_id, data, "all", source=SOURCE)
    return {"event_id": event.id}


def usun_wydarzenie(ctx: Ctx, args: dict) -> tuple[str, dict]:
    event = events.get_event(ctx.db, int(args["id"]))
    return f"Usunę wydarzenie „{event.summary}” ({event.start_local.replace('T', ' ')[:16]}) – trafi do kosza", {"id": event.id}


def _exec_delete_event(ctx: Ctx, data: dict) -> dict:
    events.delete_event(ctx.db, data["id"], "all", source=SOURCE)
    return {"deleted": data["id"]}


def zmiana_w_grafiku(ctx: Ctx, args: dict) -> tuple[str, dict]:
    mine = [c for c in shifts.calendars(ctx.db) if c.owner == "me"]
    if not mine:
        raise ToolError("nie masz jeszcze grafiku")
    calendar = mine[0]
    first = _day(ctx, args["dzien"])
    last = _day(ctx, args.get("do_dnia"), first)
    code = str(args["kod"]).strip()
    types = {t.code.upper(): t for t in shifts.types_of(ctx.db, calendar.id)}
    if code.lower() in ("wolne", "off", "o", "-"):
        code, label = shifts.OFF, "wolne"
    elif code.upper() in types:
        code = types[code.upper()].code
        label = f"{code} {types[code.upper()].name}"
    else:
        by_name = {t.name.casefold(): t for t in types.values()}
        match = by_name.get(code.casefold())
        if match is None:
            raise ToolError(f"nie ma zmiany {code!r}; dostępne: {', '.join(t.code + ' ' + t.name for t in types.values())}")
        code, label = match.code, f"{match.code} {match.name}"
    span = f"{first:%d.%m}" + (f"–{last:%d.%m}" if last != first else "")
    return f"Grafik „{calendar.name}”: {span} → {label}", {"calendar_id": calendar.id, "first": first.isoformat(), "last": last.isoformat(), "code": code, "note": str(args.get("notatka") or "")[:200]}


def _exec_shift(ctx: Ctx, data: dict) -> dict:
    rows = shifts.add_overrides(ctx.db, data["calendar_id"], date.fromisoformat(data["first"]), date.fromisoformat(data["last"]), shifts.OverrideIn(code=data["code"], note=data["note"]))
    return {"days": len(rows)}


def przypomnij(ctx: Ctx, args: dict) -> tuple[str, dict]:
    due = _moment(ctx, args["kiedy"])
    if len(due) == 10:
        due += f"T{settings.get(ctx.db, 'tasks.default_time')}:00"
    data = {"title": args["tekst"].strip()[:500], "due": due, "reminders": [{"minutes": 0}], "labels": ["przypomnienie"]}
    T.clean_task(ctx.db, data)
    return f"Przypomnienie {due.replace('T', ' ')[:16]}: „{data['title']}”", data


def zaplanuj(ctx: Ctx, args: dict) -> tuple[str, dict]:
    days = max(1, min(int(args.get("dni") or 1), 14))
    result = planner.plan(ctx.db, ctx.today, days, include_habits=True, now=ctx.now)
    if not result["proposals"]:
        raise ToolError("planer nie ma propozycji (brak zadań z szacunkiem albo wolnego czasu)")
    lines = [f"{datetime.fromisoformat(p['start']).astimezone(ctx.zone):%d.%m %H:%M}–{datetime.fromisoformat(p['end']).astimezone(ctx.zone):%H:%M} {p['title']}" for p in result["proposals"]]
    return "Bloki w kalendarzu:\n" + "\n".join(lines), {"proposals": result["proposals"]}


def _exec_plan(ctx: Ctx, data: dict) -> dict:
    return {"events": planner.apply(ctx.db, data["proposals"], source=SOURCE)}


def szukaj(ctx: Ctx, args: dict) -> dict:
    try:
        hits = library.search(ctx.db, str(args.get("tekst") or ""))
    except library.LibraryError as error:
        raise ToolError(str(error)) from error
    if ctx.cloud:
        hits = [hit for hit in hits if hit["kind"] != "memory"]
    return {"zrodlo": "biblioteka, zadania, kalendarz", "wyniki": hits}


def pokaz_biblioteke(ctx: Ctx, args: dict) -> dict:
    kind = str(args.get("rodzaj") or "note")
    try:
        rows = library.items(ctx.db, kind)
    except library.LibraryError as error:
        raise ToolError(str(error)) from error
    if ctx.cloud and kind == "memory":
        rows = []
    return {"zrodlo": "biblioteka", "rodzaj": kind, "wpisy": rows[:40]}


_LIBRARY_EXTRA = {
    "folder": "folder",
    "tagi": "tags",
    "zrodlo": "source",
    "opcje": "options",
    "zrodla": "sources",
    "email": "email",
    "telefon": "phone",
    "firma": "company",
    "urodziny": "birthday",
    "lista": "list",
    "miejsce": "place",
    "od": "start",
    "do_dnia": "end",
    "kiedy": "when",
    "kto": "who",
    "nastepny": "next",
}


def zapisz_wpis(ctx: Ctx, args: dict) -> tuple[str, dict]:
    extra = {field: args[name] for name, field in _LIBRARY_EXTRA.items() if args.get(name)}
    if "vip" in args:
        extra["vip"] = args["vip"]
    if "zrobione" in args:
        extra["done"] = args["zrobione"]
    if args.get("rodzaj_zdrowia"):
        extra["kind"] = args["rodzaj_zdrowia"]
    try:
        data = library.clean(str(args["rodzaj"]), str(args["tytul"]), str(args.get("tresc") or ""), extra)
    except library.LibraryError as error:
        raise ToolError(str(error)) from error
    if args.get("id"):
        data["item_id"] = int(args["id"])
    label = data["title"]
    return f"Zapis w bibliotece ({data['kind']}): {label}", data


def _exec_save_item(ctx: Ctx, data: dict) -> dict:
    try:
        return library.save(ctx.db, data["kind"], data["title"], data["body"], data["extra"], data.get("item_id"))
    except library.LibraryError as error:
        raise ToolError(str(error)) from error


def usun_wpis(ctx: Ctx, args: dict) -> tuple[str, dict]:
    row = ctx.db.get(library.LibraryItem, int(args["id"]))
    if row is None or row.deleted_at is not None:
        raise ToolError("nie ma takiego wpisu")
    return f"Usuń z biblioteki ({row.kind}): {row.title}", {"id": row.id}


def _exec_remove_item(ctx: Ctx, data: dict) -> dict:
    try:
        library.remove(ctx.db, int(data["id"]))
    except library.LibraryError as error:
        raise ToolError(str(error)) from error
    return {"deleted": data["id"]}


TOOLS: dict[str, Tool] = {
    tool.spec.name: tool
    for tool in [
        Tool(ToolSpec("grafik", "Moje zmiany z grafiku w zakresie dni (domyślnie 14 dni od dziś).", _schema({"od": S, "do": S})), "read", grafik),
        Tool(ToolSpec("wolne_dni", "Lista dni wolnych od pracy wg grafiku.", _schema({"od": S, "do": S})), "read", wolne_dni),
        Tool(ToolSpec("kalendarz", "Wydarzenia z kalendarza w zakresie dni; opcjonalnie filtr tekstu.", _schema({"od": S, "do": S, "szukaj": S})), "read", kalendarz),
        Tool(ToolSpec("zadania", "Zadania wg zapytania: dziś, jutro, zaległe, 7 dni, p1, #Projekt, @etykieta, zrobione, \"tekst\"; łączenie & | !.", _schema({"zapytanie": S})), "read", zadania),
        Tool(ToolSpec("wolny_czas", "Wolne okna (bez zmian, snu po nocce i zajętych wydarzeń) na N minut.", _schema({"od": S, "do": S, "minuty": I})), "read", wolny_czas),
        Tool(ToolSpec("dzien", "Podsumowanie dnia: zmiany, po nocce, wolny czas, wydarzenia i zadania.", _schema({"dzien": S})), "read", dzien),
        Tool(ToolSpec("wyplata", "Godziny i szacowana wypłata brutto z grafiku w zakresie dni.", _schema({"od": S, "do": S})), "read", wyplata),
        Tool(ToolSpec("pogoda", "Pogoda teraz i prognoza na 7 dni.", _schema({})), "read", pogoda),
        Tool(ToolSpec("co_teraz", "Co zrobić teraz: najlepsze zadania wg czasu do zmiany, energii i priorytetów.", _schema({})), "read", co_teraz),
        Tool(
            ToolSpec(
                "dodaj_zadanie",
                "Nowe zadanie (wymaga zatwierdzenia wg uprawnień). termin: RRRR-MM-DD albo RRRR-MM-DDTGG:MM.",
                _schema({"tytul": S, "termin": S, "priorytet": I, "projekt": S, "etykiety": {"type": "array", "items": S}, "szacunek_min": I, "przypomnienie_min": I, "notatka": S}, ["tytul"]),
            ),
            "action",
            dodaj_zadanie,
            "tasks",
            _exec_create_task,
        ),
        Tool(ToolSpec("odhacz_zadanie", "Oznacz zadanie (id z narzędzia zadania) jako zrobione.", _schema({"id": I}, ["id"])), "action", odhacz_zadanie, "tasks", _exec_complete),
        Tool(ToolSpec("przesun_zadanie", "Zmień termin zadania (id z narzędzia zadania).", _schema({"id": I, "termin": S}, ["id", "termin"])), "action", przesun_zadanie, "tasks", _exec_move_task),
        Tool(
            ToolSpec(
                "dodaj_wydarzenie",
                "Nowe wydarzenie w kalendarzu. poczatek/koniec: RRRR-MM-DDTGG:MM (albo RRRR-MM-DD dla całego dnia); powtarzanie: RRULE, np. FREQ=WEEKLY.",
                _schema({"tytul": S, "poczatek": S, "koniec": S, "minuty": I, "caly_dzien": B, "miejsce": S, "powtarzanie": S, "przypomnienie_min": I}, ["tytul", "poczatek"]),
            ),
            "action",
            dodaj_wydarzenie,
            "calendar",
            _exec_create_event,
        ),
        Tool(ToolSpec("przesun_wydarzenie", "Przesuń wydarzenie (id z narzędzia kalendarz) na nowy początek.", _schema({"id": I, "poczatek": S, "koniec": S}, ["id", "poczatek"])), "action", przesun_wydarzenie, "calendar", _exec_move_event),
        Tool(ToolSpec("usun_wydarzenie", "Usuń wydarzenie (id z narzędzia kalendarz); trafi do kosza.", _schema({"id": I}, ["id"])), "action", usun_wydarzenie, "delete", _exec_delete_event),
        Tool(
            ToolSpec("zmiana_w_grafiku", "Wyjątek w grafiku: dzień (albo zakres do_dnia) na inną zmianę, urlop albo „wolne”. kod: skrót zmiany (np. D, N, U) albo „wolne”.", _schema({"dzien": S, "do_dnia": S, "kod": S, "notatka": S}, ["dzien", "kod"])),
            "action",
            zmiana_w_grafiku,
            "shifts",
            _exec_shift,
        ),
        Tool(ToolSpec("przypomnij", "Przypomnienie na telefon o wskazanej porze (kiedy: RRRR-MM-DDTGG:MM).", _schema({"tekst": S, "kiedy": S}, ["tekst", "kiedy"])), "action", przypomnij, "reminders", _exec_create_task),
        Tool(ToolSpec("zaplanuj", "Ułóż zadania i nawyki w wolnym czasie na najbliższe dni (bloki w kalendarzu).", _schema({"dni": I})), "action", zaplanuj, "planner", _exec_plan),
        Tool(ToolSpec("szukaj", "Szukaj w notatkach, kontaktach, pamięci, zakupach, zadaniach i kalendarzu.", _schema({"tekst": S}, ["tekst"])), "read", szukaj),
        Tool(
            ToolSpec(
                "pokaz_biblioteke",
                "Lista wpisów jednego rodzaju: note, document, memory, decision, research, learning, agent, contact, shopping, trip, health, home.",
                _schema({"rodzaj": {"type": "string", "enum": list(library.KINDS)}}),
            ),
            "read",
            pokaz_biblioteke,
        ),
        Tool(
            ToolSpec(
                "zapisz_wpis",
                "Zapisz albo popraw wpis w bibliotece (notatka, kontakt, pamięć, zakupy, podróż, zdrowie, dom, decyzja, research, nauka, agent). id podajesz tylko przy poprawce.",
                _schema(
                    {
                        "rodzaj": {"type": "string", "enum": list(library.KINDS)},
                        "tytul": S,
                        "tresc": S,
                        "id": I,
                        "folder": S,
                        "tagi": S,
                        "zrodlo": S,
                        "opcje": S,
                        "zrodla": S,
                        "email": S,
                        "telefon": S,
                        "firma": S,
                        "urodziny": S,
                        "vip": B,
                        "lista": S,
                        "zrobione": B,
                        "miejsce": S,
                        "od": S,
                        "do_dnia": S,
                        "kiedy": S,
                        "rodzaj_zdrowia": {"type": "string", "enum": ["visit", "med"]},
                        "kto": S,
                        "nastepny": S,
                    },
                    ["rodzaj", "tytul"],
                ),
            ),
            "action",
            zapisz_wpis,
            "library",
            _exec_save_item,
        ),
        Tool(ToolSpec("usun_wpis", "Usuń wpis z biblioteki (id z szukaj albo pokaz_biblioteke).", _schema({"id": I}, ["id"])), "action", usun_wpis, "delete", _exec_remove_item),
    ]
}


def specs() -> list[ToolSpec]:
    return [tool.spec for tool in TOOLS.values()]


def dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)[:12000]
