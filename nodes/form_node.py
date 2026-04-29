from __future__ import annotations

from state import AgentState
from tools.browser_tools import detect_form_fields, print_detected_fields


async def scan_form(state: AgentState) -> AgentState:
    browser_session = state["browser_session"]
    if browser_session is None:
        raise RuntimeError("Browser session is not available.")

    fields = await detect_form_fields(browser_session["page"])
    state["fields"] = fields
    print_detected_fields(fields)
    return state
