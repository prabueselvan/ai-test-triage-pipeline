"""Run a ticket from requirement to test cases to Playwright scripts.

Run from the project folder:
    python -m src.run_ticket            PARA-101, writes and runs Playwright scripts
    python -m src.run_ticket BANK-101   demo ticket, ends with test cases
"""

import sys
from pathlib import Path

from langgraph.types import Command

from src import prompt, tools
from src.graph import build_graph

PLAN_FILE = Path(__file__).resolve().parent.parent / "plan.md"


def load_ticket(key: str) -> dict:
    if key == "BANK-101":
        return {
            "domain": prompt.BANK_DOMAIN,
            "application": prompt.BANK_APPLICATION,
            "ticket": prompt.BANK_TICKET,
            "business_rules": prompt.BANK_BUSINESS_RULES,
            "automate": False,  # there is no real bank app to test
        }
    if key == "PARA-101":
        return {
            "domain": prompt.PARA_DOMAIN,
            "application": prompt.PARA_APPLICATION,
            "ticket": prompt.PARA_TICKET,
            "business_rules": "None beyond the ticket.",
            "automate": True,
        }
    sys.exit(f"Unknown ticket: {key}. Use PARA-101 or BANK-101.")


def main() -> None:
    key = sys.argv[1] if len(sys.argv) > 1 else "PARA-101"
    ticket = load_ticket(key)
    graph = build_graph()
    run = {"configurable": {"thread_id": key}, "recursion_limit": 100}

    print(ticket["ticket"])
    result = graph.invoke({**ticket, "ticket_key": key}, run)

    while "__interrupt__" in result:
        review = result["__interrupt__"][0].value
        name = review["checkpoint"].replace("_", " ")
        if review["unclear"]:
            print("\nI'm not sure what you meant. Please say what to change.")
        else:
            print(f"\n----- {name.upper()} -----\n{review['shown']}")

        reply = ""
        while not reply:
            reply = input(f"\n[{name}] Type 'approve', 'quit', or your comment: ").strip()
        if reply.lower() == "quit":
            print("Stopped without approval.")
            return
        result = graph.invoke(Command(resume=reply), run)

    PLAN_FILE.write_text(result["test_cases"] + "\n")
    print(f"\nTest cases approved and saved to {PLAN_FILE.name}")

    if result.get("script_files"):
        print("Playwright scripts written in the playwright folder:")
        for name in result["script_files"]:
            print(f"  {name}")
        # You decide whether AI-written code runs on your computer.
        if input("Run them now? (yes/no): ").strip().lower() == "yes":
            tools.run_scripts(key)


if __name__ == "__main__":
    main()
