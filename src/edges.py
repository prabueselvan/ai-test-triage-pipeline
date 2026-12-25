"""Where the flow goes after the decision agent."""

from langgraph.graph import END

from src.states import QAState


def after_decision(state: QAState) -> str:
    if state["decision"] == "ASK":
        return "human_review"
    if state["decision"] == "REVISE":
        if state["checkpoint"] == "requirement":
            return "draft_requirement"
        return "write_test_cases"
    # APPROVE
    if state["checkpoint"] == "requirement":
        return "write_test_cases"
    # Test cases approved: write scripts if this application has a framework.
    if state.get("automate"):
        return "write_scripts"
    return END
