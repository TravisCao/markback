import pytest
from playwright.sync_api import Page

from browser_helpers import annotation, write_review_page


ORIGINAL = "Alpha context before original quote context after omega."


@pytest.mark.parametrize(
    ("body_text", "expected_mark", "modified"),
    [
        ("Alpha context before original revised quote context after omega.", "original revised quote", True),
        ("Alpha context before original   quote context after omega.", "original   quote", False),
        ("Changed context before original quote context after omega.", "original quote", False),
    ],
)
def test_annotation_stays_beside_edited_text(
    page: Page, tmp_path, body_text: str, expected_mark: str, modified: bool
) -> None:
    doc = write_review_page(
        tmp_path,
        f"<p>{body_text}</p>",
        [annotation(ORIGINAL, "original quote")],
    )

    page.goto(doc.as_uri())

    assert page.locator('.card[data-id="a1"]').count() == 1
    assert page.locator('#orphans [data-drop="a1"]').count() == 0
    mark = page.locator('mark.ann[data-id="a1"]')
    if modified:
        assert mark.evaluate("element => element.classList.contains('anchor-pin')")
    else:
        assert mark.text_content() == expected_mark
    assert page.locator('.card[data-id="a1"] .modifiedbadge').count() == int(modified)


def test_annotation_orphans_when_all_context_is_deleted(page: Page, tmp_path) -> None:
    doc = write_review_page(
        tmp_path,
        "<p>A replacement paragraph with no surviving context.</p>",
        [annotation(ORIGINAL, "original quote")],
    )

    page.goto(doc.as_uri())

    assert page.locator('.card[data-id="a1"]').count() == 0
    assert page.locator('#orphans [data-drop="a1"]').count() == 1


@pytest.mark.parametrize(
    "body_text",
    [
        "Alpha context before replacement text with no original suffix.",
        "A different opening followed by context after omega.",
    ],
)
def test_one_surviving_context_keeps_annotation_in_sidebar(
    page: Page, tmp_path, body_text: str
) -> None:
    doc = write_review_page(
        tmp_path,
        f"<p>{body_text}</p>",
        [annotation(ORIGINAL, "original quote")],
    )

    page.goto(doc.as_uri())

    assert page.locator('.card[data-id="a1"] .modifiedbadge').count() == 1
    assert page.locator('mark.ann.anchor-pin[data-id="a1"]').count() == 1
    assert page.locator('#orphans [data-drop="a1"]').count() == 0
