"""Commit chosen files and push them, so that Jenkins picks them up."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git_env() -> dict:
    return {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # fail instead of waiting for a password


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          timeout=90, env=git_env())
    if done.returncode:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def push(paths: list[str], message: str) -> str:
    """Only the given files and folders are committed; other changes stay local."""
    if _git("branch", "--show-current") != "main":
        raise RuntimeError("The project is not on the main branch.")
    _git("add", "-A", "--", *paths)
    if _git("status", "--porcelain", "--", *paths):
        _git("commit", "-m", message, "--", *paths)
    # Push even with no new commit: an earlier push may have failed.
    _git("push", "origin", "main")
    return f"GitHub is up to date at commit {_git('rev-parse', '--short', 'HEAD')}."
