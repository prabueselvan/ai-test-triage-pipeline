"""RAG over the test reports: find the relevant parts, then let the AI answer.

Counts, dates and "what changed" are worked out by code, so the AI does not
guess them. Only the matching failure details are picked by similarity search.
"""

import json
import os
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

from src import config, prompt
from src.nodes import get_llm
from src.rules import allowed_reason

JENKINS_HOME = Path(os.getenv("JENKINS_HOME_DIR", Path.home() / "jenkins-local/home"))
JENKINS_URL = os.getenv("JENKINS_URL_BASE", "http://localhost:8080")


# The hosted site cannot reach Jenkins, so it reads what Jenkins published.
REPORTS_URL = os.getenv("REPORTS_URL", (
    "https://raw.githubusercontent.com/prabueselvan/ai-test-triage-pipeline/reports/runs.json"
    if "PORT" in os.environ else ""))
_published = {"at": 0.0, "data": {}}


def published() -> dict:
    """{project: runs} from the reports branch, fetched at most once a minute."""
    if REPORTS_URL and time.time() - _published["at"] > 60:
        _published["at"] = time.time()
        try:
            with urlopen(REPORTS_URL, timeout=10) as response:
                _published["data"] = json.load(response)
        except (OSError, ValueError) as error:  # keep what we already have
            print(f"Could not read published reports: {error}")
    return _published["data"]


def load_runs(project: str) -> list[dict]:
    """A Jenkins job's builds that really ran tests, oldest first."""
    runs = []
    builds = (JENKINS_HOME / "jobs" / project / "builds").glob("*")
    for folder in sorted((p for p in builds if p.name.isdigit()), key=lambda p: int(p.name)):
        report = folder / "archive/playwright/triage-results.json"
        log = folder / "log"
        # A build that stopped early can hold a report left from the build before.
        if not report.exists() or (log.exists() and "Finished: FAILURE" in log.read_text(errors="replace")):
            continue
        runs.append({"build": int(folder.name), "rows": json.loads(report.read_text())})
    merged = {run["build"]: run for run in [*runs, *published().get(project, [])]}
    return [merged[number] for number in sorted(merged)]


def projects() -> list[str]:
    """Every Jenkins job that has at least one triage report."""
    local = {p.name for p in (JENKINS_HOME / "jobs").glob("*") if p.is_dir()}
    jobs = sorted(local | set(published()))
    return [name for name in jobs if load_runs(name)]


def summary(project: str) -> dict:
    """What the dashboard shows for one project."""
    builds = []
    for run in load_runs(project):
        status = [r["status"] for r in run["rows"]]
        url = f"{JENKINS_URL}/job/{quote(project)}/{run['build']}"
        builds.append({
            "build": run["build"],
            "tests": [{"name": r["name"], "status": r["status"]} for r in run["rows"]],
            **{s: status.count(s) for s in ("pass", "fail", "skip", "flaky")},
            "failures": [{"name": r["name"], "allowed": allowed_reason(r), **(r.get("analysis") or {})}
                         for r in run["rows"] if r["status"] in ("fail", "flaky")],
            "links": {"Build": f"{url}/",
                      "Triage report": f"{url}/artifact/playwright/triage-report.html",
                      "Test results": f"{url}/testReport/",
                      "Allure report": f"{url}/allure/"} if JENKINS_URL else {},
        })
    green = [b["build"] for b in builds if not b["fail"] and not b["flaky"]]
    return {"name": project, "baseline": green[-1] if green else None, "builds": builds}


def facts(runs: list[dict]) -> str:
    """Numbers and changes, computed by code."""
    lines, previous = [], {}
    for run in runs:
        status = {r["name"]: r["status"] for r in run["rows"]}
        count = {s: list(status.values()).count(s) for s in ("pass", "fail", "skip", "flaky")}
        lines.append(f"Build {run['build']}: {count['pass']} passed, {count['fail']} failed, "
                     f"{count['skip']} skipped, {count['flaky']} flaky.")
        lines += [f"  Failed in build {run['build']}: {n}" for n, s in status.items() if s in ("fail", "flaky")]
        lines += [f"  Newly failing since the build before: {n}"
                  for n, s in status.items() if s == "fail" and previous.get(n) == "pass"]
        lines += [f"  Fixed since the build before: {n}"
                  for n, s in status.items() if s == "pass" and previous.get(n) == "fail"]
        previous = status
    return "\n".join(lines)


def documents(project: str, runs: list[dict]) -> list[Document]:
    """One searchable piece per failure and per approved test case."""
    docs = []
    for run in runs:
        for row in run["rows"]:
            if row["status"] in ("fail", "flaky"):
                analysis = row.get("analysis") or {"note": row.get("note", "not analysed")}
                docs.append(Document(page_content=(
                    f"Project {project}, build {run['build']} failure\nTest: {row['name']}\n"
                    f"Last passed: {row.get('last_pass')}\nError: {row['error'][:1000]}\n"
                    f"AI triage: {json.dumps(analysis)}")))
    plan = JENKINS_HOME / "workspace" / project / "plan.md"
    if plan.exists():
        for block in plan.read_text().split("Test Case ID:")[1:]:
            docs.append(Document(
                page_content=f"Project {project}, approved test case {block.strip()}"))
    return docs


def ask(question: str, names: list[str]) -> str:
    known = projects()
    docs, numbers = [], []
    for name in (n for n in names if n in known):
        runs = load_runs(name)
        numbers.append(f"Project {name}:\n{facts(runs)}")
        docs += documents(name, runs)
    if not numbers:
        return "Select at least one project that has a report."
    found = []
    if docs:
        store = InMemoryVectorStore(OpenAIEmbeddings(
            model=config.EMBEDDING_MODEL_NAME, api_key=config.OPENAI_API_KEY))
        store.add_documents(docs)
        found = store.similarity_search(question, k=8)
    message = prompt.ASK_PROMPT.format(
        facts="\n\n".join(numbers),
        found="\n\n---\n\n".join(d.page_content for d in found) or "none",
        question=question,
    )
    return get_llm().invoke(message).content
