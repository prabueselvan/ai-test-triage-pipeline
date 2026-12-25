"""What is carried from one step of the graph to the next."""

from typing import TypedDict


class QAState(TypedDict, total=False):
    # Input
    domain: str
    application: str
    ticket: str
    business_rules: str
    # Work done by the AI
    requirement: str
    test_cases: str
    ticket_key: str
    automate: bool  # write Playwright scripts after approval
    script_files: list[str]
    # Tester review
    checkpoint: str  # "requirement" or "test_cases"
    reply: str
    decision: str  # "APPROVE", "REVISE" or "ASK"
    requirement_comments: list[str]
    test_case_comments: list[str]
