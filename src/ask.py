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

from src import fix, flow, rag

HOSTED = "PORT" in os.environ
PORT = int(os.getenv("PORT") or os.getenv("ASK_PORT") or "8501")
PASSWORD = os.getenv("APP_PASSWORD", "")
DAILY_LIMIT = int(os.getenv("MAX_QUESTIONS_PER_DAY", "50"))
PAGE = Path(__file__).resolve().parent / "web" / "index.html"
LIMIT_MESSAGE = "Today's AI limit is used up. Please try again tomorrow."
asked = {}  # AI requests today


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
            projects = []
            for name in rag.projects():
                rows = rag.load_runs(name)[-1]["rows"]
                projects.append({**rag.summary(name), "coverage": fix.coverage(rows)})
            self.send_json({"projects": projects, "requests": fix.listed(),
                            "example": flow.example(), "hosted": HOSTED})
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.allowed():
            return
        routes = {"/api/ask": self.ask, "/api/flow/start": self.flow_step,
                  "/api/flow/reply": self.flow_step, "/api/flow/run": self.flow_run,
                  "/api/flow/push": self.change, "/api/fix/request": self.fix_step,
                  "/api/fix/decide": self.fix_step}
        # Only our own page sends JSON; a plain form on another site cannot.
        if self.path not in routes or self.headers.get("Content-Type") != "application/json":
            return self.send_error(404)
        length = min(int(self.headers.get("Content-Length", 0)), 20_000)
        routes[self.path](json.loads(self.rfile.read(length) or b"{}"))

    def ask(self, data: dict) -> None:
        question = str(data.get("question", "")).strip()[:500]
        names = [str(n) for n in data.get("projects", [])]
        if not question:
            return self.send_error(400)
        ok = False
        if not within_limit():
            answer = LIMIT_MESSAGE
        else:
            try:
                answer, ok = rag.ask(question, names), True
            except Exception as error:  # show it in the chat instead of crashing
                print(f"Could not answer: {error}")
                answer = f"Could not answer: {type(error).__name__}"
        self.send_json({"question": question, "answer": answer, "projects": names, "ok": ok,
                        "time": datetime.now().strftime("%d %b, %H:%M")})

    def change(self, data: dict) -> None:
        """Pushing scripts straight to GitHub: your own computer only."""
        if HOSTED:
            return self.send_json({"error": "This works only on your own computer."})
        try:
            session = str(data.get("id", ""))
            if session not in flow.sessions:
                raise ValueError("This session has ended.")
            self.send_json({"message": flow.publish_scripts(session)})
        except Exception as error:
            print(f"Change failed: {error}")
            self.send_json({"error": str(error)[:300]})

    def fix_step(self, data: dict) -> None:
        """Ask for a fix, or approve or deny it. It can only ever end in a pull request."""
        try:
            if self.path.endswith("request"):
                fix.ask_for_fix(str(data.get("project", "")), int(data.get("build", 0)),
                                str(data.get("name", "")), str(data.get("reason", "")))
            else:
                approve = data.get("approve") is True
                if approve and not within_limit():
                    raise ValueError(LIMIT_MESSAGE)
                fix.decide(str(data.get("id", "")), approve)
            self.send_json({"requests": fix.listed()})
        except Exception as error:
            self.send_json({"error": str(error)[:300], "requests": fix.listed()})

    def flow_step(self, data: dict) -> None:
        """Start a ticket, or pass the tester's reply to it."""
        session = str(data.get("id", ""))
        text = str(data.get("reply", "")).strip()[:2000]
        if self.path.endswith("reply") and (session not in flow.sessions or not text):
            return self.send_json({"error": "This session has ended. Please start again."})
        if not within_limit():
            return self.send_json({"error": LIMIT_MESSAGE})
        error_text = ""
        try:
            if self.path.endswith("start"):
                session = flow.start(str(data.get("ticket", "")).strip()[:5000])
            else:
                flow.reply(session, text)
        except Exception as error:  # keep the session, so the step can be tried again
            print(f"Flow step failed: {error}")
            error_text = f"That step failed: {type(error).__name__}: {str(error)[:300]}"
        if session not in flow.sessions:
            return self.send_json({"error": error_text})
        self.send_json({**flow.view(session, save_plan=not HOSTED), "error": error_text})

    def flow_run(self, data: dict) -> None:
        # AI-written code never runs on a shared server.
        session = str(data.get("id", ""))
        if HOSTED or session not in flow.sessions:
            return self.send_json({"error": "Running tests works only on your own computer."})
        try:
            self.send_json({"output": flow.run_tests(session)})
        except Exception as error:
            self.send_json({"error": f"Could not run: {type(error).__name__}"})


if __name__ == "__main__":
    if HOSTED and not PASSWORD:
        raise SystemExit("Set APP_PASSWORD before hosting this.")
    print(f"Open http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("0.0.0.0" if HOSTED else "127.0.0.1", PORT), Handler).serve_forever()
