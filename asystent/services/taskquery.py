"""Język filtrów zadań i gotowe widoki (Dziś, Nadchodzące, Zaległe, Skrzynka…).

Składnia jak w Todoist, po polsku i angielsku: `dziś & p1`, `@telefon & !zablokowane`,
`#Praca & 7 dni & energia:niska`, `(p1 | p2) & zaległe`, `"faktura"`. `&` = i, `|` = lub, `!` = nie.
Nierozpoznane słowa szukają w tytule i opisie. Zamknięte zadania są pomijane, chyba że zapytanie
o nie pyta (`zrobione`, `anulowane`, `wszystkie`).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from ..models import Task
from . import tasks as T

Pred = Callable[["Ctx", Task], bool]


class QueryError(ValueError):
    pass


@dataclass
class Ctx:
    today: date
    now: datetime
    projects: dict[int, object]
    project_tree: dict[str, set[int]]  # nazwa (casefold) -> projekt z podprojektami
    blocked: set[int]


STATUS_WORDS = {
    "do zrobienia": "todo", "todo": "todo", "w toku": "doing", "doing": "doing", "in progress": "doing",
    "czekam": "waiting", "czekam na": "waiting", "waiting": "waiting", "waiting for": "waiting",
    "kiedyś": "someday", "kiedys": "someday", "someday": "someday", "zrobione": "done", "done": "done",
    "completed": "done", "anulowane": "cancelled", "cancelled": "cancelled",
}  # fmt: skip
ENERGY = {"wysoka": "high", "high": "high", "niska": "low", "low": "low"}
CLOSED_WORDS = ("zrobione", "done", "completed", "anulowane", "cancelled", "wszystkie", "all")


def _due(t: Task) -> date | None:
    return T.due_day(t)


def _term(text: str) -> Pred:
    raw = text.strip()
    word = raw.casefold()
    if not word:
        raise QueryError("puste wyrażenie")
    if word.startswith('"') and word.endswith('"') and len(word) > 1:
        needle = word[1:-1]
        return lambda c, t: needle in t.title.casefold() or needle in t.notes.casefold()
    if word in ("dziś", "dzis", "dzisiaj", "today"):
        return lambda c, t: _due(t) == c.today
    if word in ("jutro", "tomorrow"):
        return lambda c, t: _due(t) == c.today + timedelta(days=1)
    if word in ("zaległe", "zalegle", "overdue"):
        return lambda c, t: _due(t) is not None and _due(t) < c.today
    if word in ("bez terminu", "no date", "no due date"):
        return lambda c, t: t.due is None
    if word in ("z terminem", "has date"):
        return lambda c, t: t.due is not None
    if word in ("deadline", "z deadline"):
        return lambda c, t: t.deadline is not None
    if word in ("skrzynka", "inbox"):
        return lambda c, t: t.project_id is None
    if word in ("mój dzień", "moj dzien", "my day"):
        return lambda c, t: t.my_day == c.today.isoformat()
    if word in ("3 najważniejsze", "top3", "priorities"):
        return lambda c, t: t.top3 == c.today.isoformat()
    if word in ("zablokowane", "blocked"):
        return lambda c, t: t.id in c.blocked or t.status == "blocked"
    if word in ("cykliczne", "recurring"):
        return lambda c, t: T.is_recurring(t)
    if word in ("podzadania", "subtasks"):
        return lambda c, t: t.parent_id is not None
    if word in ("kamienie", "milestones"):
        return lambda c, t: t.milestone
    if word in ("wszystkie", "all"):
        return lambda c, t: True
    if word in ("pilne", "urgent"):
        return lambda c, t: T.eisenhower(t, c.today)[0]
    if word in ("ważne", "wazne", "important"):
        return lambda c, t: T.eisenhower(t, c.today)[1]
    if word in ("rozpoczęte", "started", "do zrobienia teraz", "available"):
        return lambda c, t: not t.start_date or t.start_date <= c.today.isoformat()
    if word in STATUS_WORDS:
        status = STATUS_WORDS[word]
        return lambda c, t: t.status == status
    if m := re.fullmatch(r"p([1-4])", word):
        level = int(m.group(1))
        return lambda c, t: t.priority == level
    if m := re.fullmatch(r"(?:następne|nastepne|next)?\s*(\d{1,3})\s*(?:dni|dzień|dzien|days?)", word):
        n = int(m.group(1))
        return lambda c, t: _due(t) is not None and c.today <= _due(t) < c.today + timedelta(days=n)
    if m := re.fullmatch(r"(?:energia|energy):\s*(\S+)", word):
        level = ENERGY.get(m.group(1))
        if level is None:
            raise QueryError("energia: niska albo wysoka")
        return lambda c, t: t.energy == level
    if m := re.fullmatch(r"status:\s*(.+)", word):
        status = STATUS_WORDS.get(m.group(1), m.group(1))
        return lambda c, t: t.status == status
    if m := re.fullmatch(r"(?:szacunek|estimate)\s*([<>]=?)\s*(\d+)\s*(?:min)?", word):
        op, n = m.group(1), int(m.group(2))
        ops = {"<": int.__lt__, "<=": int.__le__, ">": int.__gt__, ">=": int.__ge__}
        return lambda c, t: t.estimate_minutes is not None and ops[op](t.estimate_minutes, n)
    if m := re.fullmatch(r"(?:termin|due)\s*(<|<=|>|>=|=)\s*(\d{4}-\d{2}-\d{2})", word):
        op, day = m.group(1), date.fromisoformat(m.group(2))
        ops = {"<": date.__lt__, "<=": date.__le__, ">": date.__gt__, ">=": date.__ge__, "=": date.__eq__}
        return lambda c, t: _due(t) is not None and ops[op](_due(t), day)
    if raw.startswith("#"):
        name = raw[1:].strip().strip('"').casefold()
        return lambda c, t: t.project_id in c.project_tree.get(name, set())
    if raw.startswith("@"):
        label = raw[1:].strip().strip('"').casefold()
        return lambda c, t: label in {x.casefold() for x in t.labels}
    needle = word
    return lambda c, t: needle in t.title.casefold() or needle in t.notes.casefold()


def _tokens(query: str) -> list[str]:
    out, buf, quoted = [], "", False
    for ch in query:
        if ch == '"':
            quoted = not quoted
            buf += ch
        elif not quoted and ch in "&|!()":
            if buf.strip():
                out.append(buf.strip())
            buf = ""
            out.append(ch)
        else:
            buf += ch
    if quoted:
        raise QueryError("niezamknięty cudzysłów")
    if buf.strip():
        out.append(buf.strip())
    return out


def compile_query(query: str) -> Pred:
    """Zapytanie → funkcja (ctx, zadanie) → bool. Błąd składni: QueryError."""
    tokens = _tokens(query)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def or_expr():
        left = and_expr()
        while peek() == "|":
            take()
            right = and_expr()
            left = (lambda a, b: lambda c, t: a(c, t) or b(c, t))(left, right)
        return left

    def and_expr():
        left = unary()
        while peek() == "&":
            take()
            right = unary()
            left = (lambda a, b: lambda c, t: a(c, t) and b(c, t))(left, right)
        return left

    def unary():
        token = peek()
        if token == "!":
            take()
            inner = unary()
            return lambda c, t: not inner(c, t)
        if token == "(":
            take()
            inner = or_expr()
            if peek() != ")":
                raise QueryError("brakuje nawiasu zamykającego")
            take()
            return inner
        if token is None or token in "&|)":
            raise QueryError("niepełne wyrażenie")
        return _term(take())

    if not tokens:
        return lambda c, t: True
    pred = or_expr()
    if pos != len(tokens):
        raise QueryError(f"nieoczekiwane: {tokens[pos]!r}")
    return pred


def context(db: Session, rows: list[Task]) -> Ctx:
    now = T.local_now(db)
    projects = {p.id: p for p in T.projects(db)}
    children: dict[int | None, list[int]] = {}
    for p in projects.values():
        children.setdefault(p.parent_id, []).append(p.id)
    tree: dict[str, set[int]] = {}
    for p in projects.values():
        ids, stack = {p.id}, [p.id]
        while stack:
            for child in children.get(stack.pop(), []):
                ids.add(child)
                stack.append(child)
        tree.setdefault(p.name.casefold(), set()).update(ids)
    return Ctx(today=now.date(), now=now, projects=projects, project_tree=tree, blocked=T.blocked_ids(db, rows))


def wants_closed(query: str) -> bool:
    lowered = query.casefold()
    return any(re.search(rf"(?<![\w]){re.escape(w)}(?![\w])", lowered) for w in CLOSED_WORDS)


def run(db: Session, query: str, limit: int = 2000) -> tuple[list[Task], Ctx]:
    pred = compile_query(query)
    closed = wants_closed(query)
    rows = T.all_tasks(db, include_closed=closed)
    ctx = context(db, rows)
    found = [t for t in rows if pred(ctx, t)]
    return found[:limit], ctx


# --- gotowe widoki --------------------------------------------------------------------------------------


def _sort_key(t: Task):
    return (t.due or "9999", t.priority, t.sort_order, t.id)


def _started(t: Task, today: date) -> bool:
    return not t.start_date or t.start_date <= today.isoformat()


def view(db: Session, name: str, days: int = 14) -> dict:
    """Zadania widoku: today | upcoming | overdue | inbox | nodate | waiting | someday | my_day | next | done | all."""
    rows = T.all_tasks(db, include_closed=name == "done")
    ctx = context(db, rows)
    today = ctx.today
    top = [t for t in rows if t.parent_id is None or name in ("today", "upcoming", "overdue", "my_day", "done")]
    if name == "today":
        found = [t for t in top if t.due and _due(t) <= today and _started(t, today)]
    elif name == "upcoming":
        found = [t for t in top if t.due and today <= _due(t) < today + timedelta(days=days)]
    elif name == "overdue":
        found = [t for t in top if t.due and _due(t) < today]
    elif name == "inbox":
        found = [t for t in top if t.project_id is None]
    elif name == "nodate":
        found = [t for t in top if not t.due and t.status not in ("someday", "waiting")]
    elif name == "waiting":
        found = [t for t in top if t.status == "waiting"]
    elif name == "someday":
        found = [t for t in top if t.status == "someday"]
    elif name == "my_day":
        found = [t for t in top if t.my_day == today.isoformat() or t.top3 == today.isoformat()]
    elif name == "next":
        # GTD „następne działania”: do zrobienia teraz, nic ich nie blokuje
        found = [t for t in top if t.status in ("todo", "doing") and t.id not in ctx.blocked and _started(t, today)]
    elif name == "done":
        found = sorted((t for t in rows if t.completed_at is not None), key=lambda t: t.completed_at, reverse=True)[:500]
        return {"view": name, "today": today.isoformat(), "tasks": found, "ctx": ctx}
    elif name == "all":
        found = list(top)
    else:
        raise QueryError(f"nieznany widok: {name}")
    if name not in ("upcoming",):
        found = [t for t in found if _started(t, today) or name in ("inbox", "all", "someday", "waiting")]
    found.sort(key=_sort_key)
    return {"view": name, "today": today.isoformat(), "tasks": found, "ctx": ctx}


def counts(db: Session) -> dict[str, int]:
    """Liczniki w bocznym menu."""
    rows = T.all_tasks(db)
    today = T.local_now(db).date()
    iso = today.isoformat()
    top = [t for t in rows if t.parent_id is None]
    return {
        "inbox": sum(1 for t in top if t.project_id is None),
        "today": sum(1 for t in rows if t.due and _due(t) <= today and _started(t, today)),
        "overdue": sum(1 for t in rows if t.due and _due(t) < today),
        "upcoming": sum(1 for t in rows if t.due and today <= _due(t) < today + timedelta(days=7)),
        "my_day": sum(1 for t in rows if t.my_day == iso or t.top3 == iso),
        "waiting": sum(1 for t in top if t.status == "waiting"),
        "someday": sum(1 for t in top if t.status == "someday"),
        "nodate": sum(1 for t in top if not t.due and t.status not in ("someday", "waiting")),
    }
