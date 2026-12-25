"""Jenkins runs this after a build, so the hosted dashboard can show it.

The results go to their own "reports" branch of the same repository. Render
deploys only main and Jenkins watches only main, so nothing redeploys or loops.
The repository is public: only the fields below are published, never code or pages.

    python -m src.publish_report QA-pilot
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from src import publish, rag

FIELDS = ["name", "file", "status", "last_pass", "error", "note", "analysis"]
BRANCH = "reports"


def clean(value):
    """Remove folders on this computer and anything that looks like a key."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if not isinstance(value, str):
        return value
    value = re.sub(r"(?:/Users|/home|/private|/var)/[^\s'\":)]+/", "", value)
    return re.sub(r"(?:sk|lsv2)[-_][A-Za-z0-9_-]{16,}", "[hidden]", value)


def public_runs(project: str) -> dict:
    runs = [{"build": run["build"],
             "rows": [{k: clean(row[k]) for k in FIELDS if k in row} for row in run["rows"]]}
            for run in rag.load_runs(project)[-30:]]
    return {project: runs}


def git(folder: str, *args: str, check: bool = True) -> bool:
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True,
                          timeout=90, env=publish.git_env())
    if check and done.returncode:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip()[-300:]}")
    return done.returncode == 0


def main(project: str, origin: str) -> None:
    data = public_runs(project)
    with tempfile.TemporaryDirectory() as folder:
        git(folder, "init", "-q")
        git(folder, "remote", "add", "origin", origin)
        if git(folder, "fetch", "-q", "--depth=1", "origin", BRANCH, check=False):
            git(folder, "checkout", "-q", "-B", BRANCH, "FETCH_HEAD")
        else:
            git(folder, "checkout", "-q", "--orphan", BRANCH)
        file = Path(folder) / "runs.json"
        if file.exists():  # keep the other projects
            data = {**json.loads(file.read_text()), **data}
        file.write_text(json.dumps(data, indent=1))
        git(folder, "add", "runs.json")
        if not git(folder, "diff", "--cached", "--quiet", check=False):
            git(folder, "-c", "user.name=Jenkins", "-c", "user.email=jenkins@localhost",
                "commit", "-qm", f"Report for {project}")
            git(folder, "push", "-q", "origin", BRANCH)
    print(f"Published {len(data[project])} builds of {project}.")


if __name__ == "__main__":
    remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=publish.ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    main(sys.argv[1], remote)
