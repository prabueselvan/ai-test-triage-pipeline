"""Fix a failed test from the dashboard: request, approve, AI writes the fix, pull request.

Only two causes can be fixed here: a locator that is not found, and bad test data.
Everything else, and every "no", goes back to the requirement. Nothing is merged here.
"""

import base64
import difflib
import json
import os
import re
import threading
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src import config, prompt, rag, tools
from src.nodes import TestFiles, get_llm
from src.rules import allowed_reason

REPO = os.getenv("GITHUB_REPO", "prabueselvan/ai-test-triage-pipeline")
TOKEN = os.getenv("GITHUB_TOKEN", "")
REASONS = {"locator": "Locator not found", "test_data": "Test data issue"}

# Kept in memory until there is a database: a restart clears the list.
requests: dict[str, dict] = {}
lock = threading.Lock()


def coverage(rows: list[dict]) -> dict:
    """Approved test cases with no script, and scripts that no test case asks for."""
    root = config.PLAYWRIGHT_DIR
    plans = [root.parent / "plan.md", *sorted((root.parent / "plans").glob("*.md"))]
    planned = {i for p in plans if p.exists()
               for i in re.findall(r"Test Case ID:\s*([\w-]+)", p.read_text())}
    scripted = {p.name.split(".")[0] for p in (root / "tests" / "generated").glob("*/*.spec.js")}
    ran = {r["file"].rsplit("/", 1)[-1].split(".")[0] for r in rows}
    return {"unscripted": sorted(planned - scripted), "outside": sorted(ran - planned)}


def listed() -> list[dict]:
    """What the page shows, newest first."""
    keys = ["id", "project", "build", "name", "reason", "status", "note", "diff", "url"]
    return [{k: r.get(k, "") for k in keys} for r in reversed(list(requests.values()))]


def ask_for_fix(project: str, build: int, name: str, reason: str) -> None:
    run = next((r for r in rag.load_runs(project) if r["build"] == build), None)
    row = next((r for r in run["rows"] if r["name"] == name), None) if run else None
    if not row or reason not in REASONS or allowed_reason(row) != reason:
        raise ValueError("This failure cannot be fixed directly. Update the requirement instead.")
    with lock:
        if any(r["name"] == name and r["status"] in ("waiting", "writing", "raised")
               for r in requests.values()):
            raise ValueError("There is already a request for this test.")
        key = uuid.uuid4().hex
        requests[key] = {"id": key, "project": project, "build": build, "name": name,
                         "reason": REASONS[reason], "status": "waiting", "row": row}


def decide(key: str, approve: bool) -> None:
    with lock:
        item = requests.get(key)
        if not item or item["status"] != "waiting":
            raise ValueError("This request is no longer waiting.")
        item["status"] = "writing" if approve else "denied"
    if not approve:
        item["note"] = "Denied. Go back to the requirement."
        return
    try:
        changed, old = write_fix(item["row"])
        item["diff"] = "\n".join(
            line for n, code in changed.items()
            for line in difflib.unified_diff(old[n][0].splitlines(), code.splitlines(), n, n, lineterm=""))
        if not TOKEN:
            item["status"] = "written"
            item["note"] = "No pull request: GITHUB_TOKEN is not set on this server."
            return
        item["url"] = pull_request(item, changed, old)
        item["status"] = "raised"
        item["note"] = "Pull request raised. Read it and merge it on GitHub."
    except Exception as error:  # show it on the request
        print(f"Fix failed: {error}")
        item["status"], item["note"] = "failed", str(error)[:300]


def api(method: str, path: str, body: dict | None = None) -> dict:
    request = Request(f"https://api.github.com/repos/{REPO}/{path}", method=method,
                      data=json.dumps(body).encode() if body else None,
                      headers={"Authorization": f"Bearer {TOKEN}",
                               "Accept": "application/vnd.github+json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"GitHub refused {method} {path.split('?')[0]}: {error.code}") from error


def read_file(name: str) -> tuple[str, str]:
    """(text, sha) from GitHub's main, or from this folder when there is no token."""
    if not TOKEN:
        return (config.PLAYWRIGHT_DIR / name).read_text(), ""
    found = api("GET", f"contents/playwright/{name}?ref=main")
    return base64.b64decode(found["content"]).decode(), found["sha"]


def expectations(code: str) -> list[str]:
    return sorted(" ".join(line.split()) for line in re.findall(r"\bexpect\s*\(.*?;", code, re.S))


def write_fix(row: dict) -> tuple[dict, dict]:
    """The files the AI changed, and all the files as they were."""
    root = config.PLAYWRIGHT_DIR
    specs = {str(p.relative_to(root)): p for p in (root / "tests" / "generated").glob("*/*.spec.js")}
    if row["file"] not in specs:
        raise ValueError("The test file is no longer in the project.")
    names = [row["file"], *(str(p.relative_to(root)) for p in sorted((root / "tests" / "pages").glob("*.js")))]
    old = {n: read_file(n) for n in names}

    ticket = specs[row["file"]].parent.name
    plan = next((p for p in (root.parent / "plans" / f"{ticket}.md", root.parent / "plan.md")
                 if p.exists()), None)
    try:  # the published results hold no page snapshot, so read the real page
        page = tools.read_pages(prompt.PARA_URL, prompt.PARA_PAGES)
    except OSError:
        page = "not available"
    message = prompt.FIX_PROMPT.format(
        requirement=plan.read_text() if plan else "not available",
        error=row["error"], snapshot=row.get("snapshot") or page,
        analysis=json.dumps(row.get("analysis")),
        files="\n\n".join(f"----- {n} -----\n{text}" for n, (text, _) in old.items()))
    result = get_llm().with_structured_output(TestFiles).invoke(message)

    changed = {}
    for item in result.files:
        if item.filename not in old:
            raise ValueError(f"The AI tried to write another file: {item.filename}")
        code, before = item.code.rstrip() + "\n", old[item.filename][0]
        if code == before:
            continue
        # A locator or data fix never changes what the test expects, or switches it off.
        switched_off = r"\btest(?:\.describe)?\.(?:skip|fixme|only)\b"
        if (expectations(code) != expectations(before)
                or len(re.findall(switched_off, code)) > len(re.findall(switched_off, before))
                or tools._methods(before) - tools._methods(code)):
            raise ValueError("The AI's change alters the checks, so it was rejected. Update the requirement.")
        changed[item.filename] = code
    if not changed:
        raise ValueError("The AI found no safe fix. Update the requirement or check it by hand.")
    return changed, old


def pull_request(item: dict, changed: dict, old: dict) -> str:
    branch = f"ai-fix/{item['id'][:10]}"
    title = f"AI fix ({item['reason'].lower()}): {item['name'][:60]}"
    start = api("GET", "git/ref/heads/main")["object"]["sha"]
    api("POST", "git/refs", {"ref": f"refs/heads/{branch}", "sha": start})
    for n, code in changed.items():
        api("PUT", f"contents/playwright/{n}", {
            "message": title, "branch": branch, "sha": old[n][1],
            "content": base64.b64encode(code.encode()).decode()})
    body = f"Requested from the dashboard for build #{item['build']}, then approved. Please read before merging."
    return api("POST", "pulls", {"title": title, "head": branch, "base": "main", "body": body})["html_url"]
