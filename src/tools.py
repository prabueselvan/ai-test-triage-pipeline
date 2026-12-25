"""Reading the application's pages, and saving and running Playwright tests."""

import os
import re
import subprocess
import urllib.request

from src import config


def read_pages(base_url: str, pages: list[str]) -> str:
    """The forms, fields and headings of the real pages, so selectors are not guessed."""
    result = []
    for page in pages:
        with urllib.request.urlopen(base_url + page, timeout=30) as response:
            html = response.read().decode("utf-8", errors="replace")
        tags = re.findall(r"<(?:form|input|select|button)\b[^>]*>|<h1[^>]*>[^<]*</h1>", html)
        text = re.sub(r";jsessionid=\w+", "", "\n".join(tags))
        result.append(f"----- {page} -----\n{text}")
    return "\n\n".join(result)


def read_page_objects() -> str:
    """The page objects written so far, so the AI reuses them."""
    files = sorted((config.PLAYWRIGHT_DIR / "tests" / "pages").glob("*.js"))
    return "\n\n".join(f"----- pages/{f.name} -----\n{f.read_text()}" for f in files) or "none"


def _methods(code: str) -> set[str]:
    names = re.findall(r"^\s*(?:async\s+)?(\w+)\s*\([^)]*\)\s*\{", code, re.M)
    return set(names) - {"if", "for", "while", "switch", "catch"}


def save_scripts(ticket_key: str, files: dict[str, str]) -> list[str]:
    """Write page objects to tests/pages/ and tests to tests/generated/<ticket>/."""
    tests = config.PLAYWRIGHT_DIR / "tests"
    folder = tests / "generated" / ticket_key
    pages, specs = {}, {}
    # The file names come from the model. It sometimes adds folders such as
    # "tests/", so keep only the file name and choose the folder here.
    for name, code in files.items():
        base = name.rsplit("/", 1)[-1]
        if re.fullmatch(r"[A-Za-z0-9_-]+\.spec\.js", base):
            # The model sometimes writes the wrong import path, so set it here.
            specs[folder / base] = re.sub(
                r"""(from\s+['"])[./]*pages/""", r"\g<1>../../pages/", code
            )
        elif re.fullmatch(r"[A-Za-z0-9_]+\.js", base) and "pages/" in name:
            pages[tests / "pages" / base] = code
        else:
            raise ValueError(f"Unexpected file name from the model: {name}")
    if not specs:
        raise ValueError("The model returned no tests.")

    # Older tests may use a page object, so it must not lose any method.
    for path, code in pages.items():
        lost = _methods(path.read_text()) - _methods(code) if path.exists() else set()
        if lost:
            raise ValueError(f"{path.name} would lose these methods: {sorted(lost)}")

    folder.mkdir(parents=True, exist_ok=True)
    (tests / "pages").mkdir(exist_ok=True)
    for old in folder.glob("*.spec.js"):  # from an earlier run of this ticket
        old.unlink()

    saved = []
    for path, code in {**pages, **specs}.items():
        path.write_text(code.rstrip() + "\n")
        saved.append(str(path.relative_to(config.PLAYWRIGHT_DIR)))
    return saved


def safe_env() -> dict[str, str]:
    """The tests are written by the AI, so they do not get your API keys."""
    return {k: v for k, v in os.environ.items()
            if not k.startswith(("OPENAI", "LANGSMITH"))}


def run_scripts(ticket_key: str) -> None:
    """Run the generated tests in a visible browser."""
    root = config.PLAYWRIGHT_DIR
    command = ["npx", "playwright", "test", f"tests/generated/{ticket_key}",
               "--project=chromium", "--headed"]
    if not (root / "node_modules" / "@playwright").is_dir():
        print("Playwright is not installed yet. Run these once:")
        print(f'  cd "{root}"')
        print("  npm ci && npx playwright install chromium")
        print("Then run: " + " ".join(command))
        return
    subprocess.run(command, cwd=root, env=safe_env(), check=False)
