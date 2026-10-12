import base64
import json
from types import SimpleNamespace

import httpx
import pytest

from asystent.services import ai_agent

from .test_shifts_api import codes, setup_calendar
from .test_tasks import titles


class FakeOllama:
    """Podstawiona Ollama: lista modeli, możliwości (narzędzia natywne albo nie) i kolejka odpowiedzi czatu."""

    def __init__(self):
        self.models = ["bielik:11b", "gemma3:12b"]
        self.tools_models = {"qwen3:14b"}
        self.replies: list[dict] = []
        self.requests: list[dict] = []
        self.offline = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.offline:
            raise httpx.ConnectError("brak połączenia", request=request)
        path = request.url.path
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": m, "size": 7_000_000_000, "details": {"family": m.split(":")[0], "parameter_size": "11B"}} for m in self.models]})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": self.models[0], "size_vram": 9_000_000_000}]})
        body = json.loads(request.content)
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion", "tools"] if body["model"] in self.tools_models else ["completion"]})
        assert path == "/api/chat"
        self.requests.append(body)
        message = self.replies.pop(0) if self.replies else {"content": json.dumps({"type": "answer", "text": "OK"})}
        return httpx.Response(200, json={"model": body["model"], "message": {"role": "assistant", **message}, "prompt_eval_count": 100, "eval_count": 20})

    def say(self, *items):
        for item in items:
            self.replies.append(item if "tool_calls" in item or "content" in item else {"content": json.dumps(item, ensure_ascii=False)})


@pytest.fixture
def ollama(client):
    fake = FakeOllama()
    client.app.state.ollama_transport = httpx.MockTransport(fake.handler)
    return fake


def chat(client, text, **extra):
    response = client.post("/api/ai/chat", json={"text": text, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_status_lists_local_models(logged_in, ollama):
    status = logged_in.get("/api/ai/status").json()
    assert status["ollama"] and status["mode"] == "local" and [m["name"] for m in status["models"]] == ["bielik:11b", "gemma3:12b"]
    assert status["active_model"] == "bielik:11b" and status["vision_available"] and status["loaded"][0]["name"] == "bielik:11b"
    ollama.offline = True
    status = logged_in.get("/api/ai/status").json()
    assert status["ollama"] is False and status["models"] == [] and "brak połączenia" in status["error"]


def test_json_protocol_proposal_needs_approval(logged_in, ollama):
    ollama.say(
        {"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Kupić mleko", "termin": "2026-12-01", "priorytet": 2}},
        {"type": "answer", "text": "Zaproponowałem zadanie – czeka na Twoje zatwierdzenie."},
    )
    out = chat(logged_in, "dodaj zadanie kupić mleko 1 grudnia")
    assert out["answer"].startswith("Zaproponowałem") and out["model"] == "bielik:11b" and out["provider"] == "ollama"
    first = ollama.requests[0]
    assert "format" in first and "tools" not in first and "dodaj_zadanie" in first["messages"][0]["content"]  # bielik: protokół JSON
    assert "NIE jest jeszcze wykonane" in ollama.requests[1]["messages"][-1]["content"]
    action = out["actions"][0]
    assert action["status"] == "pending" and action["category"] == "tasks" and "Kupić mleko" in action["preview"] and "P2" in action["preview"]
    assert "Kupić mleko" not in titles(logged_in, view="all")

    assert logged_in.get("/api/ai/actions").json()[0]["id"] == action["id"]
    wrong = logged_in.post(f"/api/ai/actions/{action['id']}/approve", json={"content_hash": "0" * 64})
    assert wrong.status_code == 409 and "treść" in wrong.json()["detail"]
    done = logged_in.post(f"/api/ai/actions/{action['id']}/approve", json={"content_hash": action["content_hash"]}).json()
    assert done["status"] == "executed" and done["result"]["title"] == "Kupić mleko"
    task = logged_in.get(f"/api/tasks/{done['result']['task_id']}").json()
    assert task["due"] == "2026-12-01" and task["priority"] == 2
    again = logged_in.post(f"/api/ai/actions/{action['id']}/approve", json={"content_hash": action["content_hash"]})
    assert again.status_code == 409
    assert logged_in.get("/api/ai/actions").json() == []

    kinds = [row["kind"] for row in logged_in.get("/api/ai/log").json()]
    assert kinds[:3] == ["executed", "chat", "proposal"]
    assert logged_in.get("/api/ai/log/verify").json() == {"ok": True, "entries": 3}
    history = logged_in.get(f"/api/ai/conversations/{out['conversation_id']}").json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"] and history["actions"][0]["status"] == "executed"


def test_reject_and_expiry(logged_in, ollama, monkeypatch):
    ollama.say({"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Odrzucone"}}, {"type": "answer", "text": "Czeka."})
    action = chat(logged_in, "dodaj zadanie odrzucone")["actions"][0]
    assert logged_in.post(f"/api/ai/actions/{action['id']}/reject").json()["status"] == "rejected"
    assert logged_in.post(f"/api/ai/actions/{action['id']}/approve", json={"content_hash": action["content_hash"]}).status_code == 409

    monkeypatch.setattr(ai_agent, "APPROVAL_HOURS", -1)
    ollama.say({"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Za późno"}}, {"type": "answer", "text": "Czeka."})
    late = chat(logged_in, "dodaj zadanie za późno")["actions"][0]
    response = logged_in.post(f"/api/ai/actions/{late['id']}/approve", json={"content_hash": late["content_hash"]})
    assert response.status_code == 409 and "wygasła" in response.json()["detail"]
    assert logged_in.get("/api/ai/actions", params={"status": "expired"}).json()[0]["id"] == late["id"]
    assert "Odrzucone" not in titles(logged_in, view="all") and "Za późno" not in titles(logged_in, view="all")


def test_permissions_auto_and_off(logged_in, ollama):
    ollama.say({"type": "tool", "tool": "przypomnij", "args": {"tekst": "Zadzwonić do mamy", "kiedy": "2026-12-02T18:30"}}, {"type": "answer", "text": "Ustawione."})
    out = chat(logged_in, "przypomnij mi zadzwonić do mamy")
    assert out["actions"][0]["status"] == "executed"  # przypomnienia: domyślnie „Rób sam”
    task = logged_in.get(f"/api/tasks/{out['actions'][0]['result']['task_id']}").json()
    assert task["due"] == "2026-12-02T18:30:00" and task["labels"] == ["przypomnienie"] and task["reminders"] == [{"minutes": 0}]

    assert logged_in.put("/api/settings", json={"ai.permissions": {"delete": "auto"}}).status_code == 422
    assert logged_in.put("/api/settings", json={"ai.permissions": {"tasks": "off"}}).status_code == 200
    ollama.say({"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Zakazane"}}, {"type": "answer", "text": "Nie mogę – zrób to ręcznie."})
    out = chat(logged_in, "dodaj zadanie zakazane")
    assert out["actions"] == [] and out["tools"][0]["denied"] and "Brak uprawnienia" in ollama.requests[-1]["messages"][-1]["content"]
    assert logged_in.get("/api/ai/log").json()[1]["kind"] == "rejected"


def test_native_tools_read_schedule(logged_in, ollama):
    setup_calendar(logged_in)
    logged_in.put("/api/settings", json={"ai.model": "qwen3:14b"})
    ollama.say(
        {"content": "", "tool_calls": [{"function": {"name": "grafik", "arguments": {"od": "2026-10-14", "do": "2026-10-17"}}}]},
        {"content": "Wg grafiku: 14–15 dzień, 16–17 noc."},
    )
    out = chat(logged_in, "jakie mam zmiany w tym tygodniu?")
    assert out["answer"] == "Wg grafiku: 14–15 dzień, 16–17 noc." and out["sources"] == ["grafik"]
    first, second = ollama.requests
    assert "tools" in first and "format" not in first and any(t["function"]["name"] == "zmiana_w_grafiku" for t in first["tools"])
    tool_message = second["messages"][-1]
    assert tool_message["role"] == "tool" and tool_message["tool_name"] == "grafik"
    days = json.loads(tool_message["content"])["dni"]
    assert [d["zmiany"][0][:1] for d in days] == ["D", "D", "N", "N"]


def test_bad_tool_arguments_and_offline(logged_in, ollama):
    ollama.say({"type": "tool", "tool": "przesun_zadanie", "args": {"id": 999}}, {"type": "tool", "tool": "nie_ma", "args": {}}, {"type": "answer", "text": "Nie udało się."})
    out = chat(logged_in, "przesuń zadanie")
    assert out["tools"][0]["error"] == "brak parametru termin" and out["tools"][1]["error"] == "nieznane narzędzie"
    ollama.offline = True
    out = chat(logged_in, "co dziś?")
    assert "niedostępny" in out["answer"] and out["error"]
    assert logged_in.get("/api/ai/log").json()[0]["kind"] == "error"


def test_shift_change_through_assistant(logged_in, ollama):
    setup_calendar(logged_in)
    ollama.say({"type": "tool", "tool": "zmiana_w_grafiku", "args": {"dzien": "2026-10-16", "do_dnia": "2026-10-17", "kod": "urlop"}}, {"type": "answer", "text": "Czeka na zatwierdzenie."})
    action = chat(logged_in, "wpisz urlop 16–17 października")["actions"][0]
    assert action["category"] == "shifts" and "U Urlop" in action["preview"]
    assert codes(logged_in, "2026-10-16", "2026-10-17") == "NN"
    logged_in.post(f"/api/ai/actions/{action['id']}/approve", json={"content_hash": action["content_hash"]})
    assert codes(logged_in, "2026-10-16", "2026-10-17") == "UU"


def test_conversation_continues_and_deletes(logged_in, ollama):
    ollama.say({"type": "answer", "text": "Cześć!"}, {"type": "answer", "text": "Nadal tu jestem."})
    first = chat(logged_in, "cześć")
    second = chat(logged_in, "jesteś?", conversation_id=first["conversation_id"])
    assert second["conversation_id"] == first["conversation_id"]
    assert [m["content"] for m in ollama.requests[1]["messages"][1:]] == ["cześć", "Cześć!", "jesteś?"]
    assert logged_in.get("/api/ai/conversations").json()[0]["title"] == "cześć"
    assert logged_in.delete(f"/api/ai/conversations/{first['conversation_id']}").status_code == 200
    assert logged_in.get(f"/api/ai/conversations/{first['conversation_id']}").status_code == 404
    assert logged_in.post("/api/ai/chat", json={"text": "x", "conversation_id": first["conversation_id"]}).status_code == 404


def test_briefing_template_and_ai(logged_in, ollama):
    logged_in.post("/api/tasks", json={"title": "Pilne", "priority": 1, "due": "2020-01-01"})
    out = logged_in.get("/api/ai/briefing").json()
    assert out["ai"] is False and out["facts"]["overdue"] == 1 and "zaległe: 1" in out["text"] and ollama.requests == []
    logged_in.put("/api/settings", json={"ai.briefing_ai": True})
    ollama.say({"content": "Dzień dobry! Masz jedno zaległe zadanie."})
    out = logged_in.get("/api/ai/briefing").json()
    assert out["ai"] and out["text"] == "Dzień dobry! Masz jedno zaległe zadanie." and "zaległe: 1" in ollama.requests[0]["messages"][1]["content"]
    assert logged_in.get("/api/ai/briefing").json()["text"] == out["text"] and len(ollama.requests) == 1  # z pamięci na dziś


def test_rota_photo_preview_and_apply(logged_in, ollama):
    calendar = setup_calendar(logged_in)
    days = [{"date": "2026-10-14", "code": "D"}, {"date": "2026-10-15", "code": "n"}, {"date": "2026-10-16", "code": "-"}, {"date": "2026-10-17", "code": "X"}, {"date": "jutro", "code": "D"}]
    ollama.say({"content": json.dumps({"days": days})})
    image = base64.b64encode(b"\x89PNG\r\n\x1a\nobraz").decode()
    preview = logged_in.post("/api/ai/rota-photo", json={"calendar_id": calendar["id"], "image": f"data:image/png;base64,{image}", "month": "2026-10"}).json()
    assert preview["model"] == "gemma3:12b" and ollama.requests[0]["messages"][-1]["images"] == [image] and "format" in ollama.requests[0]
    assert [(r["day"], r["code"], r["current"], r["changed"]) for r in preview["rows"]] == [
        ("2026-10-14", "D", "D", False),
        ("2026-10-15", "N", "D", True),
        ("2026-10-16", "O", "N", True),
    ]
    assert len(preview["problems"]) == 2
    applied = logged_in.post("/api/ai/rota-photo/apply", json={"calendar_id": calendar["id"], "rows": preview["rows"]}).json()
    assert applied == {"days": 2}
    assert codes(logged_in, "2026-10-14", "2026-10-17") == "DNON"
    assert logged_in.post("/api/ai/rota-photo", json={"calendar_id": calendar["id"], "image": "nie base64!"}).status_code == 422


class FakeClaude:
    """Podstawiony klient SDK Anthropic: kolejka odpowiedzi i zapis wysłanych żądań."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.messages = self

    def create(self, **params):
        self.requests.append(json.loads(json.dumps(params, default=lambda o: o.__dict__)))
        return self.replies.pop(0)


def block(kind, **fields):
    return SimpleNamespace(type=kind, **fields)


def test_cloud_mode_hides_private_and_counts_cost(logged_in, ollama):
    logged_in.post("/api/calendar/events", json={"summary": "Wizyta u psychiatry", "start": "2026-11-20T15:00:00", "end": "2026-11-20T16:00:00", "privacy": "private", "location": "Klinika"})
    usage = SimpleNamespace(input_tokens=1000, output_tokens=200)
    fake = FakeClaude(
        [
            SimpleNamespace(content=[block("tool_use", id="tu_1", name="kalendarz", input={"od": "2026-11-20", "do": "2026-11-20"})], stop_reason="tool_use", usage=usage),
            SimpleNamespace(content=[block("text", text="20.11 o 15:00 masz prywatny termin.")], stop_reason="end_turn", usage=usage),
            SimpleNamespace(content=[], stop_reason="refusal", usage=usage),
        ]
    )
    logged_in.app.state.anthropic_client = fake
    logged_in.put("/api/settings", json={"ai.mode": "hybrid", "ai.cloud_key": "sk-ant-test"})
    local = chat(logged_in, "co mam 20 listopada?")
    assert local["provider"] == "ollama" and fake.requests == []  # hybryda: domyślnie lokalnie

    out = chat(logged_in, "co mam 20 listopada?", cloud=True)
    assert out["provider"] == "anthropic" and out["model"] == "claude-opus-5-5" and out["answer"].startswith("20.11")
    sent = json.dumps(fake.requests[1], ensure_ascii=False)
    assert "Zajęty (prywatne)" in sent and "psychiatry" not in sent and "Klinika" not in sent
    result = fake.requests[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "tu_1"
    assert "thinking" not in fake.requests[0] and fake.requests[0]["tools"][0]["input_schema"]["type"] == "object"
    assert logged_in.get("/api/ai/status").json()["cost_month_usd"] == 0.016  # 2 × (1000 × $4 + 200 × $20) / 1 mln

    refused = chat(logged_in, "coś", cloud=True)
    assert "odmówił" in refused["answer"]
    logged_in.put("/api/settings", json={"ai.cloud_limit_usd": 0})
    capped = chat(logged_in, "coś", cloud=True)
    assert capped["provider"] == "ollama" and capped["answer"].startswith("Limit kosztów chmury")
    assert logged_in.get("/api/settings").json()["ai.cloud_key"] not in ("", "sk-ant-test")


def test_next_action(logged_in, ollama):
    logged_in.post("/api/tasks", json={"title": "Najważniejsze", "priority": 1})
    out = logged_in.get("/api/ai/next").json()
    assert out["propozycje"][0]["tytul"] == "Najważniejsze"


def test_ai_requires_login(client):
    assert client.get("/api/ai/status").status_code == 401
    assert client.post("/api/ai/chat", json={"text": "x"}).status_code == 401


def test_ai_eval_scores_models(logged_in, ollama):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from asystent.services import ai_eval

    tomorrow = (datetime.now(ZoneInfo("Europe/London")).date() + timedelta(days=1)).isoformat()
    cases = [ai_eval.Case("Dodaj zadanie kupić mleko na jutro", ("dodaj_zadanie",), {"tytul": "mleko", "termin": "{jutro}"}), ai_eval.Case("Cześć!", ())]
    ollama.say(
        {"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Kupić mleko", "termin": tomorrow}},
        {"type": "answer", "text": "Cześć!"},
        {"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": "Mleko", "termin": "2020-01-01"}},
        {"type": "tool", "tool": "zadania", "args": {}},
    )
    state = logged_in.app.state
    services = ai_agent.Services(ollama_url="http://ollama", holidays=state.holidays, ollama_transport=state.ollama_transport)
    with state.db.session() as session:
        report = ai_eval.run(session, services, ["bielik:11b", "gemma3:12b"], cases)
    good, bad = report["results"]
    assert (good["tool_accuracy"], good["args_accuracy"]) == (1.0, 1.0)
    assert (bad["tool_accuracy"], bad["args_accuracy"]) == (0.5, 0.0) and bad["cases"][0]["bad_args"] == ["termin"]
    assert logged_in.get("/api/tasks", params={"view": "all"}).json()["tasks"] == []  # sprawdzian niczego nie wykonuje
    assert len(ai_eval.CASES) >= 20


def test_ai_eval_cli_without_ollama(tmp_path, monkeypatch, capsys):
    from asystent.__main__ import main

    monkeypatch.setenv("ASYSTENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ASYSTENT_OLLAMA_URL", "http://127.0.0.1:9")
    assert main(["ai-eval"]) == 1
    assert "Ollama nie odpowiada" in capsys.readouterr().err
