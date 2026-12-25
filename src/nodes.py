"""The steps of the graph. Each one reads the state and returns what changed."""

from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import interrupt
from pydantic import BaseModel

from src import config, prompt, tools
from src.states import QAState


def get_llm():
    return ChatOpenAI(
        model=config.LLM_MODEL_NAME,
        temperature=config.TEMPERATURE,
        api_key=config.OPENAI_API_KEY,
    )


class Decision(BaseModel):
    """How the decision agent reads the tester's reply."""

    decision: Literal["APPROVE", "REVISE", "ASK"]
    go_back_to: Literal["requirement", "test_cases", "none"]
    changes: str


def _ask(state: QAState, template: str, **values) -> str:
    chat = ChatPromptTemplate.from_messages(
        [("system", prompt.SYSTEM_PROMPT), ("human", template)]
    )
    values.update(domain=state["domain"], application=state["application"])
    return (chat | get_llm()).invoke(values).content


def _revise(state: QAState, checkpoint: str, draft: str, comments: list[str]) -> str:
    # The revision prompt is followed by the source the draft must still match.
    source = "requirement" if checkpoint == "test_cases" else "ticket"
    return _ask(
        state,
        prompt.REVISION_PROMPT + "\nSource " + source + ":\n{source}",
        checkpoint=checkpoint,
        draft=draft,
        changes="\n".join(comments),
        business_rules=state["business_rules"],
        source=state[source],
    )


def draft_requirement(state: QAState) -> dict:
    # "requirement_comments" = what YOU (the tester) typed. It is a list.
    # Empty list [] the first time, because you have not commented yet.
    comments = state.get("requirement_comments", [])

    # "requirement" = the draft the AI (LLM) wrote. It is text.
    # No draft yet -> else: write a new one from the ticket.
    # Draft exists -> if: change the old draft using your comments.
    if state.get("requirement"):
        requirement = _revise(state, "requirement", state["requirement"], comments)
    else:
        requirement = _ask(
            state,
            prompt.DRAFT_REQUIREMENT_PROMPT,
            ticket=state["ticket"],
            business_rules=state["business_rules"],
            tester_comments="none",
        )
    # Save 3 things in the state:
    #   requirement -> the new draft
    #   test_cases  -> "" (empty). Old test cases were written for the old
    #                  requirement, so remove them. They get written again.
    #   checkpoint  -> where the flow is now: you are reviewing the requirement.
    #                  Approve here -> next step is writing test cases.
    return {"requirement": requirement, "test_cases": "", "checkpoint": "requirement"}


def write_test_cases(state: QAState) -> dict:
    # "test_case_comments" = what YOU (the tester) typed about the test cases.
    # It is a list. Empty list [] until you comment.
    comments = state.get("test_case_comments", [])

    # "test_cases" = the test cases the AI (LLM) wrote. It is text.
    # None yet -> else: write new ones from the approved requirement.
    # Already there -> if: change the old ones using your comments.
    if state.get("test_cases"):
        cases = _revise(state, "test_cases", state["test_cases"], comments)
    else:
        cases = _ask(
            state,
            prompt.TEST_CASE_PROMPT,
            requirement=state["requirement"],
            business_rules=state["business_rules"],
            tester_comments="\n".join(comments) or "none",
        )
    # Save 2 things in the state:
    #   test_cases -> the test cases the AI wrote
    #   checkpoint -> where the flow is now: you are reviewing the test cases.
    #                 Approve here -> write the Playwright scripts.
    return {"test_cases": cases, "checkpoint": "test_cases"}


class TestFile(BaseModel):
    filename: str
    code: str


class TestFiles(BaseModel):
    files: list[TestFile]


def write_scripts(state: QAState) -> dict:
    """Turn the approved test cases into Playwright files."""
    chat = ChatPromptTemplate.from_messages(
        [("human", prompt.AUTOMATION_PROMPT + prompt.PLAYWRIGHT_RULES)]
    )
    llm = get_llm().with_structured_output(TestFiles)
    result = (chat | llm).invoke(
        {
            "test_cases": state["test_cases"],
            "app_details": state["ticket"],
            "pages": tools.read_pages(prompt.PARA_URL, prompt.PARA_PAGES),
            "page_objects": tools.read_page_objects(),
        }
    )
    files = {f.filename: f.code for f in result.files}
    return {"script_files": tools.save_scripts(state["ticket_key"], files)}


def human_review(state: QAState) -> dict:
    """Pause the graph until the tester replies."""
    # This step is only for taking input from the TESTER (a human).
    # checkpoint = what you are reviewing now: "requirement" or "test_cases".
    checkpoint = state["checkpoint"]

    # interrupt() stops the graph here and waits for you.
    # The 3 values inside go OUT, to be shown to you (run_ticket.py prints them).
    # What you type ("approve" or a comment) comes back IN, into "reply".
    reply = interrupt(
        {
            "checkpoint": checkpoint,
            "shown": state[checkpoint],  # the draft or the test cases
            # True if last time the AI could not understand your answer (ASK).
            "unclear": state.get("decision") == "ASK",
        }
    )

    # Save your input in the state. decision_agent reads it next.
    # This step does not decide approve or change.
    return {"reply": reply}


def decision_agent(state: QAState) -> dict:
    """Read the tester's reply. It never approves anything by itself."""
    reply = state["reply"].strip()
    if reply.lower() == "approve":
        return {"decision": "APPROVE"}

    checkpoint = state["checkpoint"]
    chat = ChatPromptTemplate.from_messages([("human", prompt.DECISION_PROMPT)])
    llm = get_llm().with_structured_output(Decision)
    result = (chat | llm).invoke(
        {"checkpoint": checkpoint, "shown": state[checkpoint], "reply": reply}
    )

    update = {"decision": result.decision}
    if result.decision == "REVISE":
        # A test case comment may show that the requirement itself is wrong.
        target = "requirement" if result.go_back_to == "requirement" else checkpoint
        key = "requirement_comments" if target == "requirement" else "test_case_comments"
        update["checkpoint"] = target
        update[key] = state.get(key, []) + [reply]
    return update
