from __future__ import annotations

import asyncio
import random
import time
from pathlib import Path

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from state import AgentState


ROOT = Path(__file__).resolve().parents[1]
FILES_DIR = ROOT / "files"
SCREENSHOT_PATH = FILES_DIR / "submit_result.png"
BEFORE_FINAL_CLICK_SCREENSHOT_PATH = FILES_DIR / "submit_before_final_click.png"
AFTER_FINAL_CLICK_SCREENSHOT_PATH = FILES_DIR / "submit_after_final_click.png"
SUBMIT_SELECTORS = (
    'button[type="submit"]',
    'input[type="submit"]',
    'button:has-text("Submit")',
    'button:has-text("Application")',
    'button:has-text("Apply")',
)
SUCCESS_MESSAGES = (
    "Thank you",
    "Application submitted",
)
PRE_SUBMIT_PAUSE_RANGE_MS = (400, 900)
MOUSE_MOVE_STEPS_RANGE = (8, 16)
PRE_SUBMIT_MOUSE_POINTS = (
    (140, 120),
    (320, 180),
    (540, 260),
)


async def submit_form(state: AgentState) -> AgentState:
    FILES_DIR.mkdir(parents=True, exist_ok=True)

    if not state["review_approved"]:
        state["submit_status"] = {
            "submitted": False,
            "reason": "User approval was not granted",
            "screenshot": "",
        }
        print("Failed: user approval was not granted.")
        return state

    browser_session = state["browser_session"]
    if browser_session is None:
        state["submit_status"] = {
            "submitted": False,
            "reason": "Browser session is not available",
            "screenshot": "",
        }
        print("Failed: browser session is not available.")
        return state

    state["submit_attempted"] = True
    page = browser_session["page"]

    selector = await find_submit_selector(page)

    if selector is None:
        await page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)
        state["submit_status"] = {
            "submitted": False,
            "reason": "No submit button found",
            "screenshot": str(SCREENSHOT_PATH),
            "before_final_click_screenshot": "",
            "after_final_click_screenshot": "",
        }
        print("Failed: no submit button found.")
        print(f"Screenshot saved: {SCREENSHOT_PATH}")
        return state

    try:
        await perform_pre_submit_motion(page, selector)
        await page.screenshot(path=str(BEFORE_FINAL_CLICK_SCREENSHOT_PATH), full_page=True)
        print(f"Screenshot saved before final click: {BEFORE_FINAL_CLICK_SCREENSHOT_PATH}")

        submit_url = page.url
        await click_submit_button(page, selector)
        print("Clicked submit button.")

        success, reason = await wait_for_submit_result(page, submit_url)
        await page.screenshot(path=str(AFTER_FINAL_CLICK_SCREENSHOT_PATH), full_page=True)
        await page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)

        state["submit_status"] = {
            "submitted": success,
            "reason": reason,
            "selector": selector,
            "screenshot": str(SCREENSHOT_PATH),
            "before_final_click_screenshot": str(BEFORE_FINAL_CLICK_SCREENSHOT_PATH),
            "after_final_click_screenshot": str(AFTER_FINAL_CLICK_SCREENSHOT_PATH),
        }

        if success:
            print(f"Submitted successfully: {reason}")
        else:
            print(f"Failed: {reason}")

        print(f"Screenshot saved after final click: {AFTER_FINAL_CLICK_SCREENSHOT_PATH}")
        print(f"Screenshot saved: {SCREENSHOT_PATH}")
        await pause_for_inspection()
        return state
    except Exception as exc:
        await page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)
        state["submit_status"] = {
            "submitted": False,
            "reason": str(exc),
            "selector": selector,
            "screenshot": str(SCREENSHOT_PATH),
            "before_final_click_screenshot": "",
            "after_final_click_screenshot": "",
        }
        print(f"Failed: {exc}")
        print(f"Screenshot saved: {SCREENSHOT_PATH}")
        await pause_for_inspection()
        return state


async def find_submit_selector(page):
    for selector in SUBMIT_SELECTORS:
        locator = page.locator(selector)
        count = await locator.count()

        for i in range(count):
            item = locator.nth(i)

            try:
                if await item.is_visible() and await item.is_enabled():
                    text = (await item.inner_text()).strip()
                    print(f"Candidate button: {text or '[no text]'} | selector={selector}")
                    return selector
            except Exception:
                continue

    return None


async def click_submit_button(page, selector: str) -> None:
    locator = page.locator(selector)
    count = await locator.count()

    for index in range(count):
        item = locator.nth(index)
        if await item.is_visible() and await item.is_enabled():
            await item.scroll_into_view_if_needed()
            await item.click()
            return

    raise RuntimeError("No visible and enabled submit button found")


async def perform_pre_submit_motion(page, selector: str) -> None:
    locator = page.locator(selector)
    count = await locator.count()

    for index in range(count):
        item = locator.nth(index)
        if not await item.is_visible() or not await item.is_enabled():
            continue

        for x, y in PRE_SUBMIT_MOUSE_POINTS:
            await page.mouse.move(
                x + random.randint(-35, 35),
                y + random.randint(-20, 20),
                steps=random.randint(*MOUSE_MOVE_STEPS_RANGE),
            )
            await page.wait_for_timeout(random.randint(120, 280))

        box = await item.bounding_box()
        if box is not None:
            await page.mouse.move(
                box["x"] + min(box["width"] / 2, 120),
                box["y"] + min(box["height"] / 2, 30),
                steps=random.randint(*MOUSE_MOVE_STEPS_RANGE),
            )

        await item.hover()
        await page.wait_for_timeout(random.randint(*PRE_SUBMIT_PAUSE_RANGE_MS))
        await item.scroll_into_view_if_needed()
        await page.wait_for_timeout(random.randint(*PRE_SUBMIT_PAUSE_RANGE_MS))
        return


async def wait_for_submit_result(
    page,
    initial_url: str,
    timeout_seconds: float = 10,
) -> tuple[bool, str]:
    deadline = time.monotonic() + timeout_seconds

    while time.monotonic() < deadline:
        if page.url != initial_url:
            return True, "URL changed after submit"

        for message in SUCCESS_MESSAGES:
            if await has_visible_text(page, message):
                return True, f"Success message found: {message}"

        try:
            await page.wait_for_load_state("domcontentloaded", timeout=500)
        except PlaywrightTimeoutError:
            pass
        await asyncio.sleep(0.25)

    if page.url != initial_url:
        return True, "URL changed after submit"

    return False, "No navigation or success message detected"


async def has_visible_text(page, text: str) -> bool:
    try:
        return await page.get_by_text(text).first.is_visible(timeout=250)
    except PlaywrightTimeoutError:
        return False
    except Exception:
        return False


async def pause_for_inspection() -> None:
    print("Browser left open for inspection. Press Enter to continue...")
    await asyncio.to_thread(input)
