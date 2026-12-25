"""The dashboard: reports of every project, and a chat that answers from them.

    python -m src.ask      then open http://localhost:8501
"""

import json
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src import rag

PORT = int(os.getenv("ASK_PORT", "8501"))
ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "src" / "web" / "index.html"
HISTORY = ROOT / "chat_history.json"
LOCK = threading.Lock()  # two answers must not write the history together


def history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


class Handler(BaseHTTPRequestHandler):
    def send(self, body: bytes, kind: str = "application/json") -> None:
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data) -> None:
        self.send(json.dumps(data).encode())

    def from_this_mac(self) -> bool:
        """Stops other websites from sending questions, which cost money."""
        allowed = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        origin = self.headers.get("Origin", "")
        ok = self.headers.get("Host") in allowed and origin.removeprefix("http://") in allowed | {""}
        if not ok:
            self.send_error(403)
        return ok

    def do_GET(self):
        if not self.from_this_mac():
            return
        if self.path == "/":
            self.send(PAGE.read_bytes(), "text/html")
        elif self.path == "/api/data":
            self.send_json({"projects": [rag.summary(p) for p in rag.projects()],
                            "history": history()})
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.from_this_mac():
            return
        # Only our own page sends JSON; a plain form on another site cannot.
        if self.path != "/api/ask" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(404)
        length = min(int(self.headers.get("Content-Length", 0)), 10_000)
        data = json.loads(self.rfile.read(length) or b"{}")
        question = str(data.get("question", "")).strip()
        names = [str(n) for n in data.get("projects", [])]
        if not question:
            return self.send_error(400)
        try:
            answer, ok = rag.ask(question, names), True
        except Exception as error:  # show it in the chat instead of crashing
            answer, ok = f"Could not answer: {type(error).__name__}: {error}", False
        entry = {"question": question, "answer": answer, "projects": names,
                 "time": datetime.now().strftime("%d %b, %H:%M")}
        if ok:
            with LOCK:
                HISTORY.write_text(json.dumps(history() + [entry], indent=1))
        self.send_json(entry)

    def do_DELETE(self):
        if self.from_this_mac():
            with LOCK:
                HISTORY.unlink(missing_ok=True)
            self.send_json([])


if __name__ == "__main__":
    print(f"Open http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
