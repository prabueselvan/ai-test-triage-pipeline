"""The ticket flow for the web page: the same graph as run_ticket, one reply at a time."""

import re
import subprocess
import uuid
from pathlib import Path

from langgraph.types import Command

from src import config, publish, tools
from src.graph import build_graph
from src.run_ticket import PLAN_FILE, load_ticket

graph = build_graph()
sessions: dict[str, str] = {}  # session id -> ticket key


def example() -> str:
    return load_ticket("PARA-101")["ticket"]


def ticket_key(ticket: str) -> str:
    """The number in the ticket, such as PARA-102. It names the script folder."""
    found = re.search(r"\b[A-Z][A-Z0-9]{1,9}-\d{1,6}\b", ticket)
    return found.group() if found else "NEW-TICKET"


def _config(session: str) -> dict:
    return {"configurable": {"thread_id": session}, "recursion_limit": 100}


def _view(session: str, save_plan: bool) -> dict:
    """What the page should show now."""
    snapshot = graph.get_state(_config(session))
    state = snapshot.values
    waiting = [i.value for task in snapshot.tasks for i in task.interrupts]
    view = {"id": session, "ticket_key": sessions[session]}
    if waiting:
        view.update(stage=waiting[0]["checkpoint"], shown=waiting[0]["shown"],
                    unclear=waiting[0]["unclear"])
    elif snapshot.next:  # a step failed; a reply tries it again
        view.update(stage="retry")
    else:
        if save_plan:
            PLAN_FILE.write_text(state["test_cases"] + "\n")
            plan = PLAN_FILE.parent / "plans" / f"{sessions[session]}.md"
            plan.parent.mkdir(exist_ok=True)
            plan.write_text(state["test_cases"] + "\n")
        files = state.get("script_files", [])
        view.update(stage="done", shown=state["test_cases"], scripts=[
            {"name": f, "code": (config.PLAYWRIGHT_DIR / f).read_text()} for f in files])
    return view


def start(ticket: str) -> str:
    if not ticket:
        raise ValueError("Paste a ticket first")
    session = uuid.uuid4().hex
    sessions[session] = ticket_key(ticket)
    # The application under test is ParaBank; only the ticket comes from the user.
    state = {**load_ticket("PARA-101"), "ticket": ticket, "ticket_key": sessions[session]}
    graph.invoke(state, _config(session))
    return session


def reply(session: str, text: str) -> None:
    snapshot = graph.get_state(_config(session))
    waiting = any(task.interrupts for task in snapshot.tasks)
    # None runs the failed step again.
    graph.invoke(Command(resume=text) if waiting else None, _config(session))


def view(session: str, save_plan: bool = True) -> dict:
    return _view(session, save_plan)


def publish_scripts(session: str) -> str:
    """Push this ticket's scripts, the page objects and its test cases."""
    key = sessions[session]
    if not (config.PLAYWRIGHT_DIR / "tests" / "generated" / key).is_dir():
        raise ValueError("There are no scripts to push yet.")
    return publish.push([f"playwright/tests/generated/{key}", "playwright/tests/pages",
                         f"plans/{key}.md", "plan.md"], f"Add approved test scripts for {key}")


def run_tests(session: str) -> str:
    """Run the scripts of this session in Chrome and return what Playwright printed."""
    key = sessions[session]
    root: Path = config.PLAYWRIGHT_DIR
    if not (root / "node_modules" / "@playwright").is_dir():
        return f"Playwright is not installed. Run once: cd {root} && npm ci"
    done = subprocess.run(
        ["npx", "playwright", "test", f"tests/generated/{key}", "--project=chromium",
         "--headed", "--workers=1", "--reporter=list"],
        cwd=root, env={**tools.safe_env(), "FORCE_COLOR": "0"},
        capture_output=True, text=True, timeout=900, check=False)
    return (done.stdout + done.stderr)[-6000:]
