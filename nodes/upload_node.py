from __future__ import annotations

from pathlib import Path

from state import AgentState
from tools.browser_tools import print_upload_status, upload_resume_file


ROOT = Path(__file__).resolve().parents[1]


async def upload_resume(state: AgentState) -> AgentState:
    browser_session = state["browser_session"]
    if browser_session is None:
        raise RuntimeError("Browser session is not available.")

    resume_path = resolve_resume_path(state["profile"].get("resume_path", ""))
    upload_status = await upload_resume_file(browser_session["page"], resume_path)
    state["upload_status"] = upload_status
    print_upload_status(upload_status)
    return state


def resolve_resume_path(raw_path: object) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None

    resume_path = Path(raw_path).expanduser()
    print("Resolved resume path:", resume_path)
    print("File exists:", resume_path.exists())
    if resume_path.is_absolute():
        return resume_path

    return ROOT / resume_path
