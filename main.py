from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv

from graph import build_graph
from tools.browser_tools import close_browser_session


DEFAULT_URL = "https://jobs.lever.co/zimperium/5b35759a-d445-4fcb-b255-d719330af055/apply"


async def main() -> None:
    load_dotenv()

    graph = build_graph()
    initial_state = {
        "profile": {},
        "url": os.getenv("TARGET_URL", DEFAULT_URL),
        "browser_session": None,
        "fields": [],
        "fill_results": [],
        "ai_answer_results": [],
        "upload_status": {},
        "review_approved": False,
        "submit_attempted": False,
        "submit_status": {},
    }

    final_state = await graph.ainvoke(initial_state)

    print("Process complete. Browser will stay open. Press Enter to close...")
    input()
    await close_browser_session(final_state.get("browser_session"))


if __name__ == "__main__":
    asyncio.run(main())
