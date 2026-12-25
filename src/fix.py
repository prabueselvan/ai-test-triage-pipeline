"""Ask the AI to repair a broken test. A tester reads the change before it is applied."""

import difflib
import json
import re
import uuid

from src import config, prompt, publish, rag, tools
from src.nodes import TestFiles, get_llm

# The application is at fault or unknown for the others, so their tests stay as they are.
FIXABLE = {"BROKEN_TEST", "TEST_DATA", "REQUIREMENT_CHANGE"}

proposals: dict[str, dict] = {}


def _checks(code: str) -> tuple[int, int]:
    """(assertions, switched-off tests): a fix must not weaken a test."""
    return (len(re.findall(r"\bexpect\s*\(", code)),
            len(re.findall(r"\btest(?:\.describe)?\.(?:skip|fixme|only)\b", code)))


def propose(project: str, build: int, name: str) -> dict:
    run = next((r for r in rag.load_runs(project) if r["build"] == build), None)
    row = next((r for r in run["rows"] if r["name"] == name), None) if run else None
    if not row or (row.get("analysis") or {}).get("category") not in FIXABLE:
        raise ValueError("Only broken tests, test data and requirement changes can be fixed.")

    # The files as they are now on this computer, not as they were in that build.
    root = config.PLAYWRIGHT_DIR
    paths = [root / row["file"], *sorted((root / "tests" / "pages").glob("*.js"))]
    files = {str(p.relative_to(root)): p.read_text() for p in paths}
    ticket = paths[0].parent.name
    plan = next((p for p in (root.parent / "plans" / f"{ticket}.md", root.parent / "plan.md")
                 if p.exists()), None)

    message = prompt.FIX_PROMPT.format(
        requirement=plan.read_text() if plan else "not available",
        error=row["error"], snapshot=row.get("snapshot") or "not available",
        analysis=json.dumps(row["analysis"]),
        files="\n\n".join(f"----- {n} -----\n{c}" for n, c in files.items()))
    result = get_llm().with_structured_output(TestFiles).invoke(message)

    changed = {}
    for item in result.files:
        if item.filename not in files:
            raise ValueError(f"The AI tried to write another file: {item.filename}")
        code = item.code.rstrip() + "\n"
        old = files[item.filename]
        if code == old:
            continue
        (asserts, off), (new_asserts, new_off) = _checks(old), _checks(code)
        lost = tools._methods(old) - tools._methods(code)
        if new_asserts < asserts or new_off > off or lost:
            raise ValueError("The AI's change removes or switches off checks, so it was rejected.")
        changed[item.filename] = code
    if not changed:
        raise ValueError("I don't know a safe fix. Please try the steps yourself and confirm the behaviour.")

    diff = "\n".join(
        line for n, code in changed.items()
        for line in difflib.unified_diff(files[n].splitlines(), code.splitlines(), n, n, lineterm=""))
    key = uuid.uuid4().hex
    proposals[key] = {"old": {n: files[n] for n in changed}, "new": changed, "name": name}
    return {"id": key, "diff": diff}


def apply(key: str) -> str:
    """Write the change the tester saw, then commit and push only those files."""
    proposal = proposals.pop(key, None)
    if not proposal:
        raise ValueError("This proposal has expired. Ask for a new fix.")
    root = config.PLAYWRIGHT_DIR
    if any((root / n).read_text() != old for n, old in proposal["old"].items()):
        raise ValueError("The files changed since the fix was proposed. Ask again.")
    for n, code in proposal["new"].items():
        (root / n).write_text(code)
    return publish.push([f"playwright/{n}" for n in proposal["new"]],
                        f"Fix test after AI triage: {proposal['name'][:60]}")
