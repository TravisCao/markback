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


DEFAULT_BODY = (
    "<h1>Review title</h1>"
    "<p>The selected passage must remain visible while the reviewer writes.</p>"
)


def write_review_page(
    tmp_path: Path,
    body: str = DEFAULT_BODY,
    annotations: list[dict] | None = None,
    edits: dict | None = None,
    slug: str = "review",
    port: int | str = "",
    document_identity: str = "",
) -> Path:
    html = (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("{{SLUG}}", slug)
        .replace("{{TITLE}}", "Browser test")
        .replace("{{PORT}}", str(port))
        .replace("{{DOCUMENT_IDENTITY}}", document_identity)
        .replace("{{BODY}}", body)
    )
    doc = tmp_path / f"{slug}.html"
    doc.write_text(html, encoding="utf-8")
    sidecar = tmp_path / f"{slug}.annotations.js"
    sidecar.write_text(
        "window.__ANNOTATIONS__ = "
        + json.dumps(annotations or [])
        + ";\nwindow.__DOC_EDITS__ = "
        + json.dumps(edits)
        + ";\n",
        encoding="utf-8",
    )
    return doc


def select_text(page: Page, text: str) -> None:
    page.evaluate(
        """selectedText => {
          const root = document.getElementById("doc");
          const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          let node;
          while ((node = walker.nextNode())) {
            const start = node.data.indexOf(selectedText);
            if (start === -1) continue;
            const range = document.createRange();
            range.setStart(node, start);
            range.setEnd(node, start + selectedText.length);
            const selection = getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
            node.parentElement.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
            return;
          }
          throw new Error("selection text not found");
        }""",
        text,
    )
    page.locator("#selbtn").wait_for(state="visible")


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
