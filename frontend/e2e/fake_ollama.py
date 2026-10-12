"""Udawana Ollama do testów panelu: jeden model (protokół JSON), przewidywalne odpowiedzi.

„dodaj zadanie X” → propozycja narzędzia dodaj_zadanie; wynik narzędzia → krótka odpowiedź; inne pytania → echo.
Uruchamiane przez Playwright: python e2e/fake_ollama.py 8799
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "bielik:11b"


class Handler(BaseHTTPRequestHandler):
    def _send(self, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/api/tags":
            return self._send({"models": [{"name": MODEL, "size": 7_000_000_000, "details": {"family": "bielik", "parameter_size": "11B"}}]})
        if self.path == "/api/ps":
            return self._send({"models": []})
        self.send_error(404)

    def do_POST(self):  # noqa: N802
        request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/api/show":
            return self._send({"capabilities": ["completion"]})
        if self.path != "/api/chat":
            return self.send_error(404)
        last = request["messages"][-1]["content"]
        if "format" not in request:
            content = "Dzień dobry! To briefing testowy."
        elif last.startswith("WYNIK NARZĘDZIA"):
            content = json.dumps({"type": "answer", "text": "Zaproponowałem zadanie – czeka na Twoje zatwierdzenie."}, ensure_ascii=False)
        elif last.lower().startswith("dodaj zadanie "):
            title = last[len("dodaj zadanie ") :].strip()
            content = json.dumps({"type": "tool", "tool": "dodaj_zadanie", "args": {"tytul": title, "priorytet": 2}}, ensure_ascii=False)
        else:
            content = json.dumps({"type": "answer", "text": f"Odpowiedź testowa: {last}"}, ensure_ascii=False)
        return self._send({"model": request["model"], "message": {"role": "assistant", "content": content}, "prompt_eval_count": 10, "eval_count": 5})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
