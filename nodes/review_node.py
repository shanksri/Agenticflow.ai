from __future__ import annotations

import asyncio
import time

from state import AgentState
from tools.browser_tools import close_browser_session

CAPTCHA_SELECTORS = (
    'iframe[src*="recaptcha"]',
    'iframe[src*="hcaptcha"]',
    'textarea[name="h-captcha-response"]',
)
CAPTCHA_RESPONSE_SELECTORS = (
    'textarea[name="h-captcha-response"]',
    'textarea[name="g-recaptcha-response"]',
)
SUBMIT_SELECTORS = (
    'button[type="submit"]',
    'input[type="submit"]',
    'button:has-text("Submit")',
    'button:has-text("Application")',
    'button:has-text("Apply")',
)
CAPTCHA_TIMEOUT_SECONDS = 120


async def review(state: AgentState) -> AgentState:
    browser_session = state["browser_session"]
    if browser_session is None:
        raise RuntimeError("Browser session is not available.")

    page = browser_session["page"]
    page_title = await page.title()
    current_url = page.url
    filled_count = count_results(state["fill_results"], "filled") + count_results(
        state["ai_answer_results"],
        "filled",
    )
    skipped_count = max(
        count_results(state["fill_results"], "skipped")
        - count_results(state["ai_answer_results"], "filled"),
        0,
    )
    resume_uploaded = "yes" if state["upload_status"].get("uploaded") else "no"

    print("Review summary:")
    print(f"Fields filled: {filled_count}")
    print(f"Fields skipped: {skipped_count}")
    print(f"Resume uploaded: {resume_uploaded}")
    print(f"Page title: {page_title}")
    print(f"Current url: {current_url}")

    if await detect_captcha(page):
        print("Captcha detected. Solve it in browser...")
        captcha_completed = await wait_for_captcha_completion(page)
        if not captcha_completed:
            await close_browser_session(browser_session)
            state["browser_session"] = None
            state["review_approved"] = False
            print("Captcha was not completed within 120 seconds. Browser closed safely.")
            return state

    answer = await asyncio.to_thread(input, "Approve final submit? (yes/no): ")
    approved = answer.strip().lower() in {"yes", "y"}
    state["review_approved"] = approved

    if not approved:
        await close_browser_session(browser_session)
        state["browser_session"] = None
        print("Submit not approved. Browser closed safely.")
        return state

    print("Submit approved. Continuing to submit node.")
    return state


def count_results(results: list[dict[str, str]], status: str) -> int:
    return sum(1 for result in results if result.get("status") == status)


async def detect_captcha(page) -> bool:
    for selector in CAPTCHA_SELECTORS:
        try:
            if await page.locator(selector).count() > 0:
                return True
        except Exception:
            continue

    return False


async def wait_for_captcha_completion(page) -> bool:
    deadline = time.monotonic() + CAPTCHA_TIMEOUT_SECONDS

    while time.monotonic() < deadline:
        if await captcha_response_has_value(page):
            print("Captcha completion detected.")
            return True

        if await any_submit_button_enabled(page):
            print("Captcha completion inferred from enabled submit button.")
            return True

        await asyncio.sleep(1)

    return False


async def captcha_response_has_value(page) -> bool:
    for selector in CAPTCHA_RESPONSE_SELECTORS:
        locator = page.locator(selector)
        try:
            count = await locator.count()
        except Exception:
            continue

        for index in range(count):
            item = locator.nth(index)
            try:
                value = await item.input_value()
            except Exception:
                try:
                    value = await item.evaluate("element => element.value || ''")
                except Exception:
                    value = ""

            if value.strip():
                return True

    return False


async def any_submit_button_enabled(page) -> bool:
    for selector in SUBMIT_SELECTORS:
        locator = page.locator(selector)
        try:
            count = await locator.count()
        except Exception:
            continue

        for index in range(count):
            item = locator.nth(index)
            try:
                if await item.is_visible() and await item.is_enabled():
                    return True
            except Exception:
                continue

    return False
