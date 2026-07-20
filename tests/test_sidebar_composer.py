from playwright.sync_api import Page

from browser_helpers import select_text, write_review_page


SELECTED = "selected passage"


def open_composer(page: Page) -> None:
    select_text(page, SELECTED)
    page.locator("#selbtn").click()


def test_composer_uses_sidebar_and_keeps_selection_visible(page: Page, tmp_path) -> None:
    doc = write_review_page(tmp_path)
    page.goto(doc.as_uri())

    open_composer(page)

    assert page.locator("#sidebar > #composer").is_visible()
    assert page.locator("mark.pending-selection").inner_text() == SELECTED
    assert page.evaluate(
        """() => {
          const composer = document.getElementById("composer").getBoundingClientRect();
          const pending = document.querySelector("mark.pending-selection").getBoundingClientRect();
          return composer.left >= pending.right;
        }"""
    )


def test_cancel_and_save_remove_pending_selection(page: Page, tmp_path) -> None:
    doc = write_review_page(tmp_path)
    page.goto(doc.as_uri())

    open_composer(page)
    page.locator("#composerCancel").click()
    assert page.locator("mark.pending-selection").count() == 0

    open_composer(page)
    page.locator("#composerText").fill("Please revise this.")
    page.locator("#composerSave").click()
    assert page.locator("mark.pending-selection").count() == 0
    assert page.locator("mark.ann").inner_text() == SELECTED


def test_composer_stacks_below_body_in_narrow_window(page: Page, tmp_path) -> None:
    page.set_viewport_size({"width": 899, "height": 800})
    doc = write_review_page(tmp_path)
    page.goto(doc.as_uri())

    open_composer(page)

    assert page.evaluate(
        """() => {
          const article = document.getElementById("doc").getBoundingClientRect();
          const composer = document.getElementById("composer").getBoundingClientRect();
          return getComputedStyle(document.getElementById("composer")).position === "static"
            && composer.top >= article.bottom;
        }"""
    )

    page.set_viewport_size({"width": 900, "height": 800})
    assert page.locator("#composer").evaluate(
        "element => getComputedStyle(element).position === 'absolute'"
    )


def test_revision_view_waits_for_pending_annotation(page: Page, tmp_path) -> None:
    current = (
        "<h1>Review title</h1>"
        "<p>The selected passage must remain visible while the reviewer writes.</p>"
    )
    doc = write_review_page(
        tmp_path,
        edits={"baseline": current.replace("remain", "stay"), "current": current},
    )
    page.goto(doc.as_uri())

    page.locator("#revBtn").click()  # switch from the default diff to the current document
    open_composer(page)
    page.locator("#composerText").fill("Draft comment")
    page.locator("#revBtn").click()

    assert page.locator("#composer").is_visible()
    assert page.locator("#composerText").input_value() == "Draft comment"
    assert page.locator("mark.pending-selection").inner_text() == SELECTED
    assert page.locator("#toast").inner_text() == "请先保存或取消当前标注"
