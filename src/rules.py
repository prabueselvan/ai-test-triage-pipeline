"""Which failures may be fixed from the dashboard."""


def allowed_reason(row: dict) -> str:
    """The one reason this failure may be fixed for, or "" (requirement)."""
    category = (row.get("analysis") or {}).get("category")
    error = row.get("error", "")
    if category == "TEST_DATA":
        return "test_data"
    # "resolved to" means the element was found, so the locator is fine.
    if category == "BROKEN_TEST" and "waiting for" in error and "resolved to" not in error:
        return "locator"
    return ""
