"""Connects the steps into one flow."""

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph

from src import edges, nodes
from src.states import QAState


def build_graph():
    graph = StateGraph(QAState)
    graph.add_node("draft_requirement", nodes.draft_requirement)
    graph.add_node("write_test_cases", nodes.write_test_cases)
    graph.add_node("human_review", nodes.human_review)
    graph.add_node("decision_agent", nodes.decision_agent)
    graph.add_node("write_scripts", nodes.write_scripts)

    graph.add_edge(START, "draft_requirement")
    graph.add_edge("draft_requirement", "human_review")
    graph.add_edge("write_test_cases", "human_review")
    graph.add_edge("human_review", "decision_agent")
    graph.add_conditional_edges(
        "decision_agent",
        edges.after_decision,
        [
            "draft_requirement",
            "write_test_cases",
            "human_review",
            "write_scripts",
            "__end__",
        ],
    )
    graph.add_edge("write_scripts", "__end__")
    # The checkpointer remembers the state while the graph waits for the tester.
    return graph.compile(checkpointer=InMemorySaver())
