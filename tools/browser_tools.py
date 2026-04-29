from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from playwright.async_api import Page, async_playwright

from state import BrowserSession


EDGE_PATHS = (
    Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
    Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe"),
)
ROOT = Path(__file__).resolve().parents[1]
USER_DATA_DIR = ROOT / "files" / "browser_profile"
DEFAULT_SLOW_MO_MS = 200
DEFAULT_VIEWPORT = {"width": 1366, "height": 768}
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0"
)
FIELD_MOUSE_MOVE_STEPS_RANGE = (6, 14)
FIELD_APPROACH_WAIT_RANGE_MS = (150, 350)


async def open_chromium_page(url: str) -> BrowserSession:
    playwright = await async_playwright().start()
    edge_path = find_edge_executable()
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    if edge_path is not None:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            executable_path=str(edge_path),
            headless=False,
            slow_mo=DEFAULT_SLOW_MO_MS,
            viewport=DEFAULT_VIEWPORT,
            user_agent=DEFAULT_USER_AGENT,
        )
        print(
            f"Launched persistent browser context successfully: "
            f"Microsoft Edge ({edge_path}) using {USER_DATA_DIR}"
        )
    else:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            slow_mo=DEFAULT_SLOW_MO_MS,
            viewport=DEFAULT_VIEWPORT,
            user_agent=DEFAULT_USER_AGENT,
        )
        print(
            f"Launched persistent browser context successfully: "
            f"Playwright Chromium fallback using {USER_DATA_DIR}"
        )

    existing_pages = context.pages
    page = existing_pages[0] if existing_pages else await context.new_page()
    await page.goto(url, wait_until="domcontentloaded")

    return {
        "playwright": playwright,
        "browser": context,
        "page": page,
    }


def find_edge_executable() -> Path | None:
    for edge_path in EDGE_PATHS:
        if edge_path.exists():
            return edge_path

    return None


async def detect_form_fields(page: Page) -> list[dict[str, str]]:
    fields: list[dict[str, str]] = await page.locator("input, textarea, select").evaluate_all(
        """
        elements => elements.map((element, index) => {
            const id = element.getAttribute("id");
            const explicitLabel = id
                ? document.querySelector(`label[for="${CSS.escape(id)}"]`)
                : null;
            const wrappedLabel = element.closest("label");
            const ariaLabel = element.getAttribute("aria-label");
            const label = explicitLabel?.innerText
                || wrappedLabel?.innerText
                || ariaLabel
                || "";

            return {
                index: String(index),
                label: label.trim().replace(/\\s+/g, " "),
                name: element.getAttribute("name") || "",
                type: element.getAttribute("type") || element.tagName.toLowerCase(),
                placeholder: element.getAttribute("placeholder") || "",
                tag: element.tagName.toLowerCase(),
            };
        })
        """
    )

    return fields


def print_detected_fields(fields: list[dict[str, str]]) -> None:
    print("Detected fields:")

    if not fields:
        print("No input, textarea, or select fields found.")
        return

    for index, field in enumerate(fields, start=1):
        print(
            f"{index}. "
            f"label={field['label']!r}, "
            f"name={field['name']!r}, "
            f"type={field['type']!r}, "
            f"placeholder={field['placeholder']!r}"
        )


async def fill_form_fields(
    page: Page,
    mappings: list[dict[str, str]],
    *,
    typing_delay_range: tuple[int, int] = (60, 75),
    field_wait_range: tuple[int, int] = (250, 500),
) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    fields = page.locator("input, textarea, select")

    for mapping in mappings:
        field = mapping["field"]
        field_index = int(mapping["index"])
        profile_key = mapping["profile_key"]
        value = mapping["value"]

        if not profile_key or not value:
            results.append(
                {
                    "status": "skipped",
                    "field": field,
                    "profile_key": profile_key,
                    "value": value,
                    "reason": mapping["reason"],
                }
            )
            continue

        locator = fields.nth(field_index)
        field_info = await locator.evaluate(
            """
            element => ({
                tag: element.tagName.toLowerCase(),
                type: element.getAttribute("type") || element.tagName.toLowerCase()
            })
            """
        )
        tag = field_info["tag"]
        field_type = field_info["type"].lower()

        if field_type in {"button", "file", "hidden", "image", "reset", "submit"}:
            results.append(
                {
                    "status": "skipped",
                    "field": field,
                    "profile_key": profile_key,
                    "value": value,
                    "reason": f"Unsupported field type: {field_type}",
                }
            )
            continue

        try:
            if tag == "select":
                selected_option = await select_dropdown_value(page, locator, value)
                if not selected_option:
                    results.append(
                        {
                            "status": "skipped",
                            "field": field,
                            "profile_key": profile_key,
                            "value": value,
                            "reason": "No matching select option found",
                        }
                    )
                    continue
                fill_reason = f"Interaction: real select_option; Selected option: {selected_option}"
            elif field_type in {"checkbox", "radio"}:
                clicked = await toggle_choice_like_human(page, locator, value)
                if not clicked:
                    results.append(
                        {
                            "status": "skipped",
                            "field": field,
                            "profile_key": profile_key,
                            "value": value,
                            "reason": f"Could not set {field_type} with real click",
                        }
                    )
                    continue
                fill_reason = f"Interaction: real click {field_type}"
            else:
                await type_like_human(page, locator, value, typing_delay_range)
                fill_reason = "Interaction: click, Ctrl+A, Backspace, type, Tab"

            results.append(
                {
                    "status": "filled",
                    "field": field,
                    "profile_key": profile_key,
                    "value": value,
                    "reason": fill_reason,
                }
            )
            await page.wait_for_timeout(random_between(*field_wait_range))
        except Exception as exc:
            results.append(
                {
                    "status": "skipped",
                    "field": field,
                    "profile_key": profile_key,
                    "value": value,
                    "reason": str(exc),
                }
            )

    return results


async def upload_resume_file(page: Page, resume_path: Path | None) -> dict[str, Any]:
    file_inputs = page.locator('input[type="file"]')
    input_count = await file_inputs.count()

    if input_count == 0:
        return {
            "uploaded": False,
            "count": 0,
            "path": str(resume_path) if resume_path else "",
            "reason": "No file input fields found",
        }

    if resume_path is None:
        return {
            "uploaded": False,
            "count": input_count,
            "path": "",
            "reason": "profile.resume_path is empty or missing",
        }

    if not resume_path.exists():
        return {
            "uploaded": False,
            "count": input_count,
            "path": str(resume_path),
            "reason": "Resume file does not exist",
        }

    uploaded_count = 0
    for index in range(input_count):
        await file_inputs.nth(index).set_input_files(str(resume_path))
        uploaded_count += 1

    return {
        "uploaded": uploaded_count > 0,
        "count": uploaded_count,
        "path": str(resume_path),
        "reason": "",
    }


async def fill_generated_answers(
    page: Page,
    answers: list[dict[str, str]],
    *,
    typing_delay_range: tuple[int, int] = (60, 75),
    field_wait_range: tuple[int, int] = (250, 500),
) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    fields = page.locator("input, textarea, select")

    for answer in answers:
        field_index = int(answer["index"])
        field = answer["field"]
        value = answer["value"].strip()

        if not value:
            results.append(
                {
                    "status": "skipped",
                    "field": field,
                    "value": "",
                    "reason": "AI did not return an answer",
                }
            )
            continue

        locator = fields.nth(field_index)
        try:
            await type_like_human(page, locator, value, typing_delay_range)
            results.append(
                {
                    "status": "filled",
                    "field": field,
                    "value": value,
                    "reason": "Interaction: click, Ctrl+A, Backspace, type, Tab",
                }
            )
            await page.wait_for_timeout(random_between(*field_wait_range))
        except Exception as exc:
            results.append(
                {
                    "status": "skipped",
                    "field": field,
                    "value": value,
                    "reason": str(exc),
                }
            )

    return results


async def type_like_human(
    page: Page,
    locator: Any,
    value: str,
    typing_delay_range: tuple[int, int],
) -> None:
    box = await locator.bounding_box()
    if box is not None:
        await page.mouse.move(
            max(0, box["x"] - random_between(20, 80)),
            max(0, box["y"] - random_between(10, 40)),
            steps=random_between(*FIELD_MOUSE_MOVE_STEPS_RANGE),
        )
    await locator.scroll_into_view_if_needed()
    await page.wait_for_timeout(random_between(*FIELD_APPROACH_WAIT_RANGE_MS))
    await locator.hover()
    await page.wait_for_timeout(random_between(*FIELD_APPROACH_WAIT_RANGE_MS))
    await locator.click()
    await locator.press("Control+A")
    await page.wait_for_timeout(random_between(60, 140))
    await locator.press("Backspace")
    await page.wait_for_timeout(random_between(60, 140))
    await locator.type(value, delay=random_between(*typing_delay_range))
    await page.wait_for_timeout(random_between(80, 180))
    await locator.press("Tab")


def print_upload_status(upload_status: dict[str, Any]) -> None:
    if upload_status.get("uploaded"):
        print(
            f"Resume uploaded to {upload_status['count']} file input(s): "
            f"{upload_status['path']}"
        )
        return

    print(f"Resume upload skipped: {upload_status.get('reason', 'Unknown reason')}")


def print_ai_answer_results(results: list[dict[str, str]], still_skipped: int) -> None:
    answered = sum(1 for result in results if result["status"] == "filled")
    print(f"AI answered {answered} fields")
    print(f"Still skipped {still_skipped} fields")

    for result in results:
        if result["status"] == "filled":
            print(f"AI filled {result['field']!r} with {result['value']!r}")
            continue

        print(f"AI skipped {result['field']!r}: {result['reason']}")


async def select_dropdown_value(page: Page, locator: Any, value: str) -> str:
    options: list[dict[str, str]] = await locator.evaluate(
        """
        element => Array.from(element.options).map(option => ({
            label: option.textContent.trim(),
            value: option.value,
            disabled: option.disabled
        }))
        """
    )
    normalized_value = normalize(value)
    usable_options = [
        option for option in options
        if not option["disabled"] and not is_placeholder_option(option["label"])
    ]

    for option in usable_options:
        label = normalize(option["label"])
        option_value = normalize(option["value"])
        if normalized_value in {label, option_value}:
            await locator.select_option(value=option["value"])
            await blur_after_selection(page, locator)
            return option["label"]

    for option in usable_options:
        label = normalize(option["label"])
        option_value = normalize(option["value"])
        if normalized_value in label or normalized_value in option_value:
            await locator.select_option(value=option["value"])
            await blur_after_selection(page, locator)
            return option["label"]

    best_option = choose_best_partial_option(usable_options, normalized_value)
    if best_option:
        await locator.select_option(value=best_option["value"])
        await blur_after_selection(page, locator)
        return best_option["label"]

    return ""


async def blur_after_selection(page: Page, locator: Any) -> None:
    await page.wait_for_timeout(random_between(80, 180))
    try:
        await locator.press("Tab")
    except Exception:
        await click_neutral_space(page)


async def toggle_choice_like_human(page: Page, locator: Any, value: str) -> bool:
    target_state = normalize(value) in {"true", "yes", "1", "checked", "on"}
    current_state = await locator.is_checked()

    if current_state == target_state:
        await locator.press("Tab")
        return True

    await locator.scroll_into_view_if_needed()
    await page.wait_for_timeout(random_between(*FIELD_APPROACH_WAIT_RANGE_MS))
    await locator.click()
    await page.wait_for_timeout(random_between(80, 180))
    await locator.press("Tab")
    return await locator.is_checked() == target_state


async def click_neutral_space(page: Page) -> None:
    await page.mouse.click(20, 20)


def choose_best_partial_option(
    options: list[dict[str, Any]],
    normalized_value: str,
) -> dict[str, Any] | None:
    best_option: dict[str, Any] | None = None
    best_score = -1

    for option in options:
        label = normalize(option["label"])
        option_value = normalize(option["value"])
        score = partial_match_score(normalized_value, label, option_value)
        if score > best_score:
            best_score = score
            best_option = option

    return best_option if best_score > 0 else None


def partial_match_score(target: str, label: str, option_value: str) -> int:
    target_tokens = [token for token in target.split() if token]
    if not target_tokens:
        return 0

    label_score = sum(1 for token in target_tokens if token in label)
    value_score = sum(1 for token in target_tokens if token in option_value)
    return max(label_score, value_score)


def is_placeholder_option(label: str) -> bool:
    normalized_label = normalize(label)
    return normalized_label in {"select...", "choose...", "--", "select", "choose"}


def print_fill_results(results: list[dict[str, str]]) -> None:
    print("Autofill results:")

    if not results:
        print("No fields were available to fill.")
        return

    for result in results:
        if result["status"] == "filled":
            message = (
                f"Filled {result['field']!r} "
                f"from profile.{result['profile_key']} with {result['value']!r}"
            )
            if result["reason"]:
                message += f" ({result['reason']})"
            print(message)
            continue

        print(
            f"Skipped {result['field']!r}: {result['reason']} "
            f"(profile key: {result['profile_key'] or 'none'})"
        )


def normalize(value: str) -> str:
    return " ".join(value.lower().split())


def random_between(minimum: int, maximum: int) -> int:
    return random.randint(minimum, maximum)


async def close_browser_session(session: BrowserSession | dict[str, Any] | None) -> None:
    if not session:
        return

    await session["browser"].close()
    await session["playwright"].stop()
