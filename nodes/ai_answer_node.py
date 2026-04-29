from __future__ import annotations

import os

from state import AgentState
from tools.browser_tools import fill_generated_answers, print_ai_answer_results
from tools.llm_tools import generate_field_answer
from tools.mapping_tools import build_field_mappings, describe_field


TEXT_FIELD_TYPES = {"text", "email", "tel", "url", "search", "number", "textarea"}


async def ai_answer(state: AgentState) -> AgentState:
    browser_session = state["browser_session"]
    if browser_session is None:
        raise RuntimeError("Browser session is not available.")

    candidates = get_ai_answer_candidates(state)

    if not os.getenv("OPENAI_API_KEY", "").strip():
        results = [
            {
                "status": "skipped",
                "field": describe_field(field),
                "value": "",
                "reason": "OPENAI_API_KEY is not set",
            }
            for field in candidates
        ]
        state["ai_answer_results"] = results
        print_ai_answer_results(results, count_still_skipped(state, results))
        return state

    answers: list[dict[str, str]] = []
    prefill_results: list[dict[str, str]] = []
    for field in candidates:
        try:
            value = await generate_field_answer(field, state["profile"])
        except Exception as exc:
            prefill_results.append(
                {
                    "status": "skipped",
                    "field": describe_field(field),
                    "value": "",
                    "reason": f"OpenAI request failed: {exc}",
                }
            )
            continue

        answers.append(
            {
                "index": field["index"],
                "field": describe_field(field),
                "value": value,
            }
        )

    generated_results = await fill_generated_answers(browser_session["page"], answers)
    results = prefill_results + generated_results
    state["ai_answer_results"] = results
    print_ai_answer_results(results, count_still_skipped(state, results))
    return state


def get_ai_answer_candidates(state: AgentState) -> list[dict[str, str]]:
    mappings = build_field_mappings(state["fields"], state["profile"])
    ruleless_indexes = {
        mapping["index"]
        for mapping in mappings
        if mapping["reason"] == "No matching profile field"
    }

    return [
        field
        for field in state["fields"]
        if field["index"] in ruleless_indexes and is_text_like_field(field)
    ]


def is_text_like_field(field: dict[str, str]) -> bool:
    tag = field.get("tag", "")
    field_type = field.get("type", "").lower()

    if tag == "textarea":
        return True

    if tag != "input":
        return False

    return field_type in TEXT_FIELD_TYPES


def count_still_skipped(state: AgentState, ai_results: list[dict[str, str]]) -> int:
    rule_skipped = sum(
        1 for result in state["fill_results"] if result["status"] == "skipped"
    )
    ai_filled = sum(1 for result in ai_results if result["status"] == "filled")
    return max(rule_skipped - ai_filled, 0)
