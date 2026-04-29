from __future__ import annotations

from state import AgentState
from tools.browser_tools import fill_form_fields, print_fill_results
from tools.mapping_tools import build_field_mappings

AUTO_FILL_FIELDS = [
    "name",
    "email",
    "phone",
]
DISABLE_AUTOFILL = True
TYPING_DELAY_RANGE_MS = (50, 100)
FIELD_WAIT_RANGE_MS = (200, 800)


async def fill_form(state: AgentState) -> AgentState:
    browser_session = state["browser_session"]
    if browser_session is None:
        raise RuntimeError("Browser session is not available.")

    mappings = build_field_mappings(state["fields"], state["profile"])
    if DISABLE_AUTOFILL:
        state["fill_results"] = [
            {
                "status": "manual",
                "field": mapping["field"],
                "profile_key": mapping["profile_key"],
                "value": mapping["value"],
                "reason": "Autofill disabled for manual entry",
            }
            for mapping in mappings
        ]
        print("Autofill disabled. Please fill manually.")
        return state

    autofill_mappings = [
        mapping for mapping in mappings if mapping["profile_key"] in AUTO_FILL_FIELDS
    ]
    manual_mappings = [
        mapping for mapping in mappings if mapping["profile_key"] not in AUTO_FILL_FIELDS
    ]

    autofill_results = await fill_form_fields(
        browser_session["page"],
        autofill_mappings,
        typing_delay_range=TYPING_DELAY_RANGE_MS,
        field_wait_range=FIELD_WAIT_RANGE_MS,
    )
    manual_results = [
        {
            "status": "manual",
            "field": mapping["field"],
            "profile_key": mapping["profile_key"],
            "value": mapping["value"],
            "reason": "Skipped for manual entry",
        }
        for mapping in manual_mappings
    ]

    fill_results = autofill_results + manual_results
    state["fill_results"] = fill_results
    print_autofill_debug_summary(autofill_results, manual_results)
    print_fill_results(autofill_results)
    return state


def print_autofill_debug_summary(
    autofill_results: list[dict[str, str]],
    manual_results: list[dict[str, str]],
) -> None:
    print("Autofilled fields:")
    if not autofill_results:
        print("- none")
    else:
        for result in autofill_results:
            print(f"- {result['field']} ({result['profile_key']})")

    print("Skipped for manual fill:")
    if not manual_results:
        print("- none")
    else:
        for result in manual_results:
            label = result["field"]
            profile_key = result["profile_key"] or "unmapped"
            print(f"- {label} ({profile_key})")
