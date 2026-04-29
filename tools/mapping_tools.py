from __future__ import annotations

from typing import Any


FIELD_RULES = (
    ("company", ("current company", "current employer", "employer", "company")),
    ("name", ("name", "full name")),
    ("email", ("email",)),
    ("phone", ("phone", "mobile")),
    ("linkedin", ("linkedin",)),
    ("github", ("github",)),
    ("experience", ("experience",)),
    ("skills", ("skills",)),
    ("location", ("location", "city", "office", "which location are you applying for")),
)


def build_field_mappings(
    fields: list[dict[str, str]],
    profile: dict[str, Any],
) -> list[dict[str, str]]:
    return [map_field_to_profile(field, profile) for field in fields]


def map_field_to_profile(
    field: dict[str, str],
    profile: dict[str, Any],
) -> dict[str, str]:
    profile_key = match_profile_key(field)
    value = stringify_profile_value(profile.get(profile_key)) if profile_key else ""
    field_name = describe_field(field)

    if not profile_key:
        reason = "No matching profile field"
    elif not value:
        reason = f"profile.{profile_key} is empty or missing"
    else:
        reason = ""

    return {
        "index": field["index"],
        "field": field_name,
        "profile_key": profile_key,
        "value": value,
        "reason": reason,
    }


def match_profile_key(field: dict[str, str]) -> str:
    haystack_parts = [
        field.get("label", ""),
        field.get("name", ""),
        field.get("type", ""),
        field.get("placeholder", ""),
    ]
    haystack = normalize(" ".join(haystack_parts))

    for profile_key, tokens in FIELD_RULES:
        if any(token in haystack for token in tokens):
            return profile_key

    if looks_like_location_field(haystack):
        return "location"

    return ""


def looks_like_location_field(haystack: str) -> bool:
    location_markers = (
        "location",
        "city",
        "office",
        "which location",
        "applying for",
    )
    return any(marker in haystack for marker in location_markers)


def stringify_profile_value(value: Any) -> str:
    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, list):
        return ", ".join(str(item).strip() for item in value if str(item).strip())

    return str(value).strip()


def describe_field(field: dict[str, str]) -> str:
    label = field.get("label", "")
    name = field.get("name", "")
    placeholder = field.get("placeholder", "")

    return label or name or placeholder or f"{field.get('type', 'field')} #{field.get('index', '?')}"


def normalize(value: str) -> str:
    return " ".join(value.lower().replace("_", " ").replace("-", " ").split())
