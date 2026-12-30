"""Run a ticket's tests, compare each failure with its last pass, write a report.

    python -m src.triage PARA-101            run, analyse failures with the AI
    python -m src.triage PARA-101 --no-ai    run and save results, no LLM call

This only reads and reports. It never changes a test.
"""

import difflib
import html
import json
import re
import subprocess
import sys
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from src import config, prompt, tools
from src.nodes import get_llm


class Analysis(BaseModel):
    category: Literal["PRODUCT_BUG", "REQUIREMENT_CHANGE", "BROKEN_TEST",
                      "TEST_DATA", "ENVIRONMENT", "FLAKY", "UNSURE"]
    why_failed: str
    why_passed_before: str
    evidence: str
    next_step: str


def run_tests(ticket_key: str) -> dict:
    """Run Playwright and return its JSON report."""
    root = config.PLAYWRIGHT_DIR
    output = root / "test-results.json"
    output.unlink(missing_ok=True)
    junit = root / "test-results.xml"  # Jenkins shows this as "Test Result"
    junit.unlink(missing_ok=True)
    env = tools.safe_env()
    env["PLAYWRIGHT_JUNIT_OUTPUT_NAME"] = str(junit)
    env.update(PLAYWRIGHT_JSON_OUTPUT_NAME=str(output), PLAYWRIGHT_HTML_OPEN="never")
    subprocess.run(
        ["npx", "playwright", "test",
         "tests/generated" if ticket_key == "all" else f"tests/generated/{ticket_key}",
         "--project=chromium", "--headed", "--workers=1", "--reporter=list,html,json,junit,allure-playwright"],
        cwd=root, env=env, check=False)
    if not output.exists():
        raise SystemExit("Playwright did not run. See the messages above.")
    return json.loads(output.read_text())


def read_results(report: dict) -> list[dict]:
    """One row for each test: name, file, status, error, page at failure."""
    rows = []

    def walk(suite, titles):
        for spec in suite.get("specs", []):
            for test in spec["tests"]:
                last = test["results"][-1] if test["results"] else {}
                status = {"expected": "pass", "unexpected": "fail",
                          "skipped": "skip", "flaky": "flaky"}[test["status"]]
                snapshot = ""
                for item in last.get("attachments", []):
                    if item["name"] == "error-context" and item.get("path"):
                        with open(item["path"]) as f:
                            text = f.read()
                        # The heading over the page part differs, so keep all details
                        snapshot = text.partition("# Error details")[2].partition("# Test source")[0]
                rows.append({
                    "name": " > ".join(titles + [spec["title"]]),
                    "file": "tests/" + spec["file"],
                    "status": status,
                    # Without the terminal colour codes
                    "error": re.sub(r"\x1b\[[0-9;]*m", "",
                                    (last.get("error") or {}).get("message", ""))[:2000],
                    "snapshot": snapshot[:4000],
                })
        for child in suite.get("suites", []):
            walk(child, titles + [child["title"]])

    for file_suite in report.get("suites", []):
        walk(file_suite, [])
    return rows


def current_code(spec_file: str) -> dict[str, str]:
    """The test file and the page objects, as they are now."""
    root = config.PLAYWRIGHT_DIR
    paths = [root / spec_file, *sorted((root / "tests" / "pages").glob("*.js"))]
    return {str(p.relative_to(root)): p.read_text() for p in paths}


def current_page() -> str:
    """The real page's fields and headings, to see if the application changed."""
    try:
        return tools.read_pages(prompt.PARA_URL, prompt.PARA_PAGES)
    except OSError as error:  # site down or blocked
        print(f"Could not read the application pages: {error}")
        return ""


def diff(before: str, after: str) -> str:
    lines = difflib.unified_diff(before.splitlines(), after.splitlines(),
                                 "last pass", "now", lineterm="", n=2)
    return "\n".join(lines)[:6000] or "no change"


def analyse(row: dict, before: dict | None, code: dict, page: str, requirement: str) -> Analysis:
    if before is None:
        code_changes = page_changes = "no earlier passing run to compare with"
    else:
        code_changes = "\n".join(
            diff(before["code"].get(name, ""), text) for name, text in code.items()
            if before["code"].get(name, "") != text) or "no change"
        if before["page"] and page:
            page_changes = diff(before["page"], page)
        else:
            page_changes = "not available"
    message = prompt.ANALYSIS_PROMPT.format(
        requirement=requirement,
        test_case=row["name"],
        test_code=code[row["file"]],
        error=row["error"],
        snapshot=row["snapshot"] or "not available",
        last_pass=before["when"] if before else "never",
        code_changes=code_changes,
        page_changes=page_changes,
    )
    return get_llm().with_structured_output(Analysis).invoke(message)


def requirement_for(spec_file: str, default: str) -> str:
    """The approved test cases of the ticket this test belongs to."""
    ticket = spec_file.split("/")[-2]
    plan = config.PLAYWRIGHT_DIR.parent / "plans" / f"{ticket}.md"
    return plan.read_text() if plan.exists() else default


def write_report(ticket_key: str, rows: list[dict]) -> str:
    def cell(text):
        return "<td>" + html.escape(str(text)).replace("\n", "<br>") + "</td>"

    body = []
    for row in rows:
        a = row.get("analysis")
        columns = [row["name"], row["status"].upper(), row["last_pass"],
                   row["error"][:300], a.category if a else row.get("note", ""),
                   f"Now: {a.why_failed}\nBefore: {a.why_passed_before}" if a else "",
                   a.evidence if a else "", a.next_step if a else ""]
        body.append(f'<tr class="{row["status"]}">' + "".join(map(cell, columns)) + "</tr>")

    counts = {s: sum(r["status"] == s for r in rows) for s in ("pass", "fail", "skip", "flaky")}
    heads = ["Test", "Now", "Last passed", "Error", "AI analysis", "Why", "Evidence", "Next step"]
    path = config.PLAYWRIGHT_DIR / "triage-report.html"
    path.write_text(
        '<!doctype html><meta charset="utf-8"><title>Triage</title>'
        "<style>body{font:14px sans-serif;margin:24px}table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:6px;text-align:left;vertical-align:top}"
        ".fail{background:#fde8e8}.flaky{background:#fff4d6}</style>"
        f"<h1>{html.escape(ticket_key)}: {counts['pass']} passed, {counts['fail']} failed, "
        f"{counts['skip']} skipped, {counts['flaky']} flaky</h1>"
        "<p>The AI only suggests. A tester decides.</p>"
        '<table border="1" cellpadding="6"><tr>' + "".join(f"<th>{h}</th>" for h in heads) + "</tr>" + "".join(body) + "</table>")
    return str(path)


def main(ticket_key: str, use_ai: bool = True) -> None:
    history_file = config.PLAYWRIGHT_DIR / "run-history" / "history.json"
    history = {}  # also reads the older per-ticket files
    for old in sorted(history_file.parent.glob("*.json"), key=lambda f: f.stat().st_mtime):
        history.update(json.loads(old.read_text()))
    plan = config.PLAYWRIGHT_DIR.parent / "plan.md"
    requirement = plan.read_text() if plan.exists() else str(prompt.PARA_TICKET)

    rows = read_results(run_tests(ticket_key))
    page = current_page()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    for row in rows:
        key = f"{row['file']} :: {row['name']}"
        before = history.get(key)
        row["last_pass"] = before["when"] if before else "never"
        if row["status"] == "pass":
            history[key] = {"when": now, "code": current_code(row["file"]), "page": page}
        elif row["status"] in ("fail", "flaky"):
            # Kept so the AI notes can be added later without running again.
            row["code"] = current_code(row["file"])
            row["page"] = page
            if "security verification" in row["snapshot"]:
                row["note"] = "ENVIRONMENT: the site showed a bot check"
            elif not use_ai:
                row["note"] = "not analysed (--no-ai)"
            else:
                print(f"Analysing: {row['name']}")
                try:
                    row["analysis"] = analyse(row, before, row["code"], page,
                                              requirement_for(row["file"], requirement))
                    if row["analysis"].category == "UNSURE":  # always ask for a manual check
                        row["analysis"].next_step = (
                            "I don't know the root cause. Please try the steps yourself and "
                            "confirm the behaviour. " + row["analysis"].next_step)
                except Exception as error:  # keep the report if the AI call fails
                    print(f"AI analysis failed: {error}")
                    row["note"] = f"AI analysis failed: {type(error).__name__}"

    (config.PLAYWRIGHT_DIR / "triage-results.json").write_text(
        json.dumps(rows, indent=1, default=lambda a: a.model_dump()))

    history_file.parent.mkdir(exist_ok=True)
    history_file.write_text(json.dumps(history, indent=1))
    print(f"\nReport: {write_report(ticket_key, rows)}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--no-ai"]
    main(args[0] if args else "PARA-101", use_ai="--no-ai" not in sys.argv)
