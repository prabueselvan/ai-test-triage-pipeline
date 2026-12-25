"""The dashboard: reports of every project, and a chat that answers from them.

    python -m src.ask      then open http://localhost:8501

A host sets PORT. It then also needs APP_PASSWORD, because every question
spends the owner's OpenAI key.
"""

import base64
import hmac
import json
import os
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src import rag

HOSTED = "PORT" in os.environ
PORT = int(os.getenv("PORT") or os.getenv("ASK_PORT") or "8501")
PASSWORD = os.getenv("APP_PASSWORD", "")
DAILY_LIMIT = int(os.getenv("MAX_QUESTIONS_PER_DAY", "50"))
PAGE = Path(__file__).resolve().parent / "web" / "index.html"
asked = {}  # questions answered today


def within_limit() -> bool:
    today = date.today()
    asked[today] = asked.get(today, 0) + 1
    return not HOSTED or asked[today] <= DAILY_LIMIT


class Handler(BaseHTTPRequestHandler):
    def send(self, body: bytes, kind: str = "application/json") -> None:
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data) -> None:
        self.send(json.dumps(data).encode())

    def allowed(self) -> bool:
        """Password when hosted; on your Mac, only pages from your Mac."""
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin", "").split("://")[-1]
        if not HOSTED:
            local = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
            if host in local and origin in local | {""}:
                return True
            self.send_error(403)
            return False
        given = self.headers.get("Authorization", "").removeprefix("Basic ")
        try:
            password = base64.b64decode(given).decode().partition(":")[2]
        except ValueError:
            password = ""
        if origin in (host, "") and hmac.compare_digest(password.encode(), PASSWORD.encode()):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="AI Test Triage"')
        self.end_headers()
        return False

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/":
            self.send(PAGE.read_bytes(), "text/html")
        elif self.path == "/api/data":
            self.send_json({"projects": [rag.summary(p) for p in rag.projects()]})
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.allowed():
            return
        # Only our own page sends JSON; a plain form on another site cannot.
        if self.path != "/api/ask" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(404)
        length = min(int(self.headers.get("Content-Length", 0)), 10_000)
        data = json.loads(self.rfile.read(length) or b"{}")
        question = str(data.get("question", "")).strip()[:500]
        names = [str(n) for n in data.get("projects", [])]
        if not question:
            return self.send_error(400)
        ok = False
        if not within_limit():
            answer = "Today's question limit is used up. Please try again tomorrow."
        else:
            try:
                answer, ok = rag.ask(question, names), True
            except Exception as error:  # show it in the chat instead of crashing
                print(f"Could not answer: {error}")
                answer = f"Could not answer: {type(error).__name__}"
        self.send_json({"question": question, "answer": answer, "projects": names, "ok": ok,
                        "time": datetime.now().strftime("%d %b, %H:%M")})


if __name__ == "__main__":
    if HOSTED and not PASSWORD:
        raise SystemExit("Set APP_PASSWORD before hosting this.")
    print(f"Open http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("0.0.0.0" if HOSTED else "127.0.0.1", PORT), Handler).serve_forever()
