from __future__ import annotations

from collections.abc import Iterable


def format_profile_goals(goals: Iterable[str]) -> str:
    clean_goals = [goal.strip() for goal in goals if goal and goal.strip()]

    if not clean_goals:
        return "no goals configured yet."

    if len(clean_goals) == 1:
        return clean_goals[0]

    return ", ".join(clean_goals[:-1]) + f", and {clean_goals[-1]}"
