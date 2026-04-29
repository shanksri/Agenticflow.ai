from __future__ import annotations

from typing import Any, TypedDict

from playwright.async_api import Browser, Page, Playwright


class BrowserSession(TypedDict):
    playwright: Playwright
    browser: Browser
    page: Page


class AgentState(TypedDict):
    profile: dict[str, Any]
    url: str
    browser_session: BrowserSession | None
    fields: list[dict[str, str]]
    fill_results: list[dict[str, str]]
    ai_answer_results: list[dict[str, str]]
    upload_status: dict[str, Any]
    review_approved: bool
    submit_attempted: bool
    submit_status: dict[str, Any]
