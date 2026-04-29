from __future__ import annotations

import json
import os
from typing import Any

from openai import AsyncOpenAI


DEFAULT_MODEL = "gpt-4o-mini"


async def generate_field_answer(
    field: dict[str, str],
    profile: dict[str, Any],
) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return ""

    client = AsyncOpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    response = await client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": (
                    "You generate short, professional job application form answers. "
                    "Use only the provided profile context. If the field asks for "
                    "salary and no configured value exists, answer negotiable. If it "
                    "asks for notice period and no configured value exists, answer "
                    "Available to discuss. If it asks about sponsorship, answer yes "
                    "or no from the profile, defaulting to no. Return only the answer."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "profile": profile,
                        "field": {
                            "label": field.get("label", ""),
                            "name": field.get("name", ""),
                            "placeholder": field.get("placeholder", ""),
                            "type": field.get("type", ""),
                        },
                    },
                    ensure_ascii=True,
                ),
            },
        ],
    )

    return response.output_text.strip()
