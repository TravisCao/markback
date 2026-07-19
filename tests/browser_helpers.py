import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, sync_playwright


CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
TEMPLATE = Path(__file__).parents[1] / "assets" / "template.html"


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        if CHROME.exists():
            browser = playwright.chromium.launch(headless=True, executable_path=str(CHROME))
        else:
            browser = playwright.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    page = browser.new_page(viewport={"width": 1200, "height": 800})
    yield page
    page.close()


def write_review_page(tmp_path: Path, body: str, annotations: list[dict]) -> Path:
    slug = "review"
    html = (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("{{SLUG}}", slug)
        .replace("{{TITLE}}", "Browser test")
        .replace("{{PORT}}", "")
        .replace("{{BODY}}", body)
    )
    doc = tmp_path / f"{slug}.html"
    doc.write_text(html, encoding="utf-8")
    sidecar = tmp_path / f"{slug}.annotations.js"
    sidecar.write_text(
        "window.__ANNOTATIONS__ = "
        + json.dumps(annotations)
        + ";\nwindow.__DOC_EDITS__ = null;\n",
        encoding="utf-8",
    )
    return doc


def annotation(original_text: str, quote: str) -> dict:
    start = original_text.index(quote)
    end = start + len(quote)
    return {
        "id": "a1",
        "anchor": {
            "exact": quote,
            "prefix": original_text[max(0, start - 32) : start],
            "suffix": original_text[end : end + 32],
        },
        "created": "2026-07-19 12:00:00",
        "resolved": False,
        "thread": [
            {
                "author": "reviewer",
                "time": "2026-07-19 12:00:00",
                "text": "Check this passage.",
            }
        ],
    }
