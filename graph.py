from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from nodes.ai_answer_node import ai_answer
from nodes.browser_node import open_browser
from nodes.fill_node import fill_form
from nodes.form_node import scan_form
from nodes.profile_node import load_profile
from nodes.review_node import review
from nodes.submit_node import submit_form
from nodes.upload_node import upload_resume
from state import AgentState


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_profile", load_profile)
    graph.add_node("open_browser", open_browser)
    graph.add_node("scan_form", scan_form)
    graph.add_node("fill_form", fill_form)
    graph.add_node("ai_answer", ai_answer)
    graph.add_node("upload_resume", upload_resume)
    graph.add_node("review", review)
    graph.add_node("submit_form", submit_form)

    graph.add_edge(START, "load_profile")
    graph.add_edge("load_profile", "open_browser")
    graph.add_edge("open_browser", "scan_form")
    graph.add_edge("scan_form", "fill_form")
    graph.add_edge("fill_form", "ai_answer")
    graph.add_edge("ai_answer", "upload_resume")
    graph.add_edge("upload_resume", "review")
    graph.add_conditional_edges(
        "review",
        route_after_review,
        {
            "submit_form": "submit_form",
            "end": END,
        },
    )
    graph.add_edge("submit_form", END)

    return graph.compile()


def route_after_review(state: AgentState) -> str:
    if state["review_approved"]:
        return "submit_form"

    return "end"
