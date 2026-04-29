from __future__ import annotations

import json
from pathlib import Path

from state import AgentState


ROOT = Path(__file__).resolve().parents[1]


async def load_profile(state: AgentState) -> AgentState:
    profile_path = ROOT / "profile.json"
    with profile_path.open("r", encoding="utf-8") as file:
        state["profile"] = json.load(file)
    return state
