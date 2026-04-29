from __future__ import annotations

from state import AgentState
from tools.browser_tools import open_chromium_page


async def open_browser(state: AgentState) -> AgentState:
    state["browser_session"] = await open_chromium_page(state["url"])
    page = state["browser_session"]["page"]
    await page.goto(state["url"], timeout=60000)
    return state
