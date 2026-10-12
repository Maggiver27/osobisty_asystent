"""Modele językowe: lokalna Ollama (domyślnie) i opcjonalnie Claude w chmurze (tylko z Twoim kluczem API).

Ollama: narzędzia natywne (`tools` w /api/chat, dla modeli, które je obsługują) albo uniwersalny protokół
JSON (odpowiedź zgodna ze schematem przez `format`), który działa z każdym modelem, także z Bielikiem.
Chmura: oficjalne SDK Anthropic; każde wywołanie zapisuje tokeny i koszt (limit miesięczny w ustawieniach).
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx

log = logging.getLogger(__name__)

PREFERRED = ("qwen3", "bielik", "gemma3", "gpt-oss", "llama3.1", "llama3.2", "mistral", "qwen2.5")
VISION = ("gemma3", "qwen2.5vl", "qwen3-vl", "llava", "llama3.2-vision", "minicpm-v")
# USD za milion tokenów (wejście, wyjście)
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}


class LlmError(RuntimeError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Reply:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    provider: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Any = None  # do odtworzenia tury asystenta w transkrypcji (różne u dostawców)

    @property
    def cost_usd(self) -> float:
        price = PRICES.get(self.model)
        if self.provider != "anthropic" or price is None:
            return 0.0
        return round(self.input_tokens / 1e6 * price[0] + self.output_tokens / 1e6 * price[1], 6)


def json_protocol_instructions(tools: list[ToolSpec], language: str) -> str:
    """Opis narzędzi dla modeli bez natywnego wywoływania funkcji: odpowiedź zawsze jako jeden obiekt JSON."""
    lines = [
        "NARZĘDZIA (wywołujesz je, odpowiadając JSON-em; wyniki dostaniesz w kolejnej wiadomości):",
    ]
    for tool in tools:
        lines.append(f"- {tool.name}: {tool.description} Parametry (JSON Schema): {json.dumps(tool.parameters, ensure_ascii=False)}")
    lines += [
        "",
        "ZAWSZE odpowiadaj jednym obiektem JSON:",
        '- wywołanie narzędzia: {"type": "tool", "tool": "<nazwa>", "args": {...}}',
        f'- odpowiedź dla użytkownika: {{"type": "answer", "text": "<odpowiedź {"po polsku" if language == "pl" else "in English"}>"}}',
        "Najpierw sprawdź dane narzędziem, potem odpowiedz. Nie zgaduj dat ani godzin.",
    ]
    return "\n".join(lines)


def _json_schema(tools: list[ToolSpec]) -> dict:
    return {
        "type": "object",
        "properties": {
            "type": {"type": "string", "enum": ["tool", "answer"]},
            "tool": {"type": "string", "enum": [t.name for t in tools] or ["none"]},
            "args": {"type": "object"},
            "text": {"type": "string"},
        },
        "required": ["type"],
    }


def _loads(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        value = json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("oczekiwano obiektu JSON")
    return value


def _media_type(data: str) -> str:
    """Typ obrazu z początku base64 (zdjęcie z telefonu to zwykle JPEG, zrzut ekranu – PNG)."""
    for prefix, kind in (("iVBOR", "image/png"), ("R0lGOD", "image/gif"), ("UklGR", "image/webp")):
        if data.startswith(prefix):
            return kind
    return "image/jpeg"


class OllamaProvider:
    name = "ollama"

    def __init__(self, url: str, model: str = "", protocol: str = "auto", transport: httpx.BaseTransport | None = None, timeout: float = 180):
        self.url = url.rstrip("/")
        self.model = model
        self.protocol = protocol
        self.transport = transport
        self.timeout = timeout
        self._caps: dict[str, list[str]] = {}

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(transport=self.transport, timeout=timeout or self.timeout)

    def models(self) -> list[dict]:
        with self._client(5) as client:
            response = client.get(f"{self.url}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])

    def loaded(self) -> list[dict]:
        with self._client(5) as client:
            response = client.get(f"{self.url}/api/ps")
            response.raise_for_status()
            return response.json().get("models", [])

    def capabilities(self, model: str) -> list[str]:
        if model not in self._caps:
            try:
                with self._client(10) as client:
                    response = client.post(f"{self.url}/api/show", json={"model": model})
                    response.raise_for_status()
                    self._caps[model] = list(response.json().get("capabilities") or [])
            except (httpx.HTTPError, ValueError):
                self._caps[model] = []
        return self._caps[model]

    def pick_model(self, wanted: str = "", vision: bool = False) -> str:
        """Wybrany model albo pierwszy pasujący z zainstalowanych (preferencje: qwen3, bielik, gemma3…)."""
        if wanted:
            return wanted
        try:
            names = [m["name"] for m in self.models()]
        except (httpx.HTTPError, ValueError) as error:
            raise LlmError(f"Ollama nie odpowiada pod {self.url}: {error}") from error
        if not names:
            raise LlmError("w Ollamie nie ma żadnego modelu (np. ollama pull qwen3:14b)")
        for prefix in VISION if vision else PREFERRED:
            for name in names:
                if name.lower().startswith(prefix):
                    return name
        if vision:
            raise LlmError("brak modelu rozumiejącego obrazy (np. ollama pull gemma3:12b)")
        return names[0]

    def uses_native(self, model: str) -> bool:
        if self.protocol == "native":
            return True
        if self.protocol == "json":
            return False
        return "tools" in self.capabilities(model)

    def chat(self, system: str, messages: list[dict], tools: list[ToolSpec], language: str = "pl", images: list[str] | None = None, schema: dict | None = None) -> Reply:
        model = self.pick_model(self.model, vision=bool(images))
        native = bool(tools) and self.uses_native(model)
        body: dict = {"model": model, "stream": False, "options": {"temperature": 0.2}, "keep_alive": "30m"}
        system_text = system if native or not tools else system + "\n\n" + json_protocol_instructions(tools, language)
        chat = [{"role": "system", "content": system_text}, *messages]
        if images:
            chat[-1] = {**chat[-1], "images": images}
        body["messages"] = chat
        if native:
            body["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}} for t in tools]
        elif tools:
            body["format"] = _json_schema(tools)
        elif schema:
            body["format"] = schema
        try:
            with self._client() as client:
                response = client.post(f"{self.url}/api/chat", json=body)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as error:
            raise LlmError(f"Ollama ({model}): {error}") from error
        message = data.get("message") or {}
        reply = Reply(model=model, provider="ollama", input_tokens=int(data.get("prompt_eval_count") or 0), output_tokens=int(data.get("eval_count") or 0))
        content = message.get("content") or ""
        if native:
            reply.text = content
            for call in message.get("tool_calls") or []:
                fn = call.get("function") or {}
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                reply.calls.append(ToolCall(id=uuid.uuid4().hex[:12], name=fn.get("name", ""), args=args))
            reply.raw = {"role": "assistant", "content": content, **({"tool_calls": message["tool_calls"]} if message.get("tool_calls") else {})}
            return reply
        reply.raw = {"role": "assistant", "content": content}
        if not tools:
            reply.text = content
            return reply
        try:
            decision = _loads(content)
        except ValueError:
            reply.text = content  # model nie trzymał się formatu: traktujemy jako zwykłą odpowiedź
            return reply
        if decision.get("type") == "tool" and decision.get("tool"):
            reply.calls.append(ToolCall(id=uuid.uuid4().hex[:12], name=str(decision["tool"]), args=decision.get("args") or {}))
        else:
            reply.text = str(decision.get("text") or "")
        return reply

    def assistant_turn(self, reply: Reply) -> dict:
        return reply.raw or {"role": "assistant", "content": reply.text}

    def tool_results(self, results: list[tuple[ToolCall, str]], native: bool) -> list[dict]:
        if native:
            return [{"role": "tool", "content": text, "tool_name": call.name} for call, text in results]
        joined = "\n\n".join(f"WYNIK NARZĘDZIA {call.name}:\n{text}" for call, text in results)
        return [{"role": "user", "content": joined + "\n\nOdpowiedz JSON-em zgodnie z instrukcją (kolejne narzędzie albo odpowiedź)."}]


class AnthropicProvider:
    """Claude przez oficjalne SDK Anthropic (tylko gdy w ustawieniach jest klucz i tryb hybryda / chmura)."""

    name = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-opus-5-5", client: Any = None):
        self.model = model
        if client is None:
            import anthropic  # noqa: PLC0415 (zależność potrzebna tylko w trybie chmury)

            client = anthropic.Anthropic(api_key=api_key, timeout=120.0, max_retries=2)
        self.client = client

    def chat(self, system: str, messages: list[dict], tools: list[ToolSpec], language: str = "pl", images: list[str] | None = None, schema: dict | None = None) -> Reply:
        if images:
            last = messages[-1]
            blocks = [{"type": "image", "source": {"type": "base64", "media_type": _media_type(data), "data": data}} for data in images]
            messages = [*messages[:-1], {"role": last["role"], "content": [*blocks, {"type": "text", "text": last["content"]}]}]
        params: dict = {"model": self.model, "max_tokens": 8000, "system": system, "messages": messages}
        if tools:
            params["tools"] = [{"name": t.name, "description": t.description, "input_schema": t.parameters} for t in tools]
        try:
            response = self.client.messages.create(**params)
        except Exception as error:  # SDK ma własne typy błędów; dla panelu wystarczy komunikat
            raise LlmError(f"Claude ({self.model}): {error}") from error
        usage = getattr(response, "usage", None)
        reply = Reply(model=self.model, provider="anthropic", input_tokens=getattr(usage, "input_tokens", 0) or 0, output_tokens=getattr(usage, "output_tokens", 0) or 0, raw=response.content)
        if getattr(response, "stop_reason", None) == "refusal":
            reply.text = "Model w chmurze odmówił odpowiedzi na to pytanie."
            reply.raw = [{"type": "text", "text": reply.text}]
            return reply
        texts = []
        for block in response.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "tool_use":
                reply.calls.append(ToolCall(id=block.id, name=block.name, args=dict(block.input or {})))
        reply.text = "\n".join(texts).strip()
        return reply

    def assistant_turn(self, reply: Reply) -> dict:
        return {"role": "assistant", "content": reply.raw}

    def tool_results(self, results: list[tuple[ToolCall, str]], native: bool = True) -> list[dict]:
        return [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": call.id, "content": text} for call, text in results]}]
