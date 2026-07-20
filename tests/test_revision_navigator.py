from playwright.sync_api import Page

from browser_helpers import write_review_page


def revision_round() -> dict[str, str]:
    spacer = "".join(f"<p>Unchanged context {index}.</p>" for index in range(18))
    baseline = (
        "<h1>Review title</h1>"
        + spacer
        + "<p>The old first passage has one conclusion.</p>"
        + "<p>Stable middle passage.</p>"
        + "<p>The old final passage.</p>"
    )
    current = (
        "<h1>Review title</h1>"
        + spacer
        + "<p>The revised first passage now has a stronger conclusion.</p>"
        + "<p>Stable middle passage.</p>"
        + "<p>The revised final passage.</p>"
    )
    return {"baseline": baseline, "current": current}


def test_latest_revision_round_opens_at_first_semantic_location(
    page: Page, tmp_path
) -> None:
    doc = write_review_page(tmp_path, edits=revision_round())

    page.goto(doc.as_uri())

    navigator = page.locator("#revisionNavigator")
    locations = page.locator(".revision-location")
    assert navigator.is_visible()
    assert page.locator("#revisionCount").inner_text() == "1 / 2"
    assert locations.count() == 2
    assert locations.first.locator("ins.rev, del.rev").count() > 1
    assert locations.first.evaluate(
        "element => element.classList.contains('current-revision')"
    )
    assert locations.first.evaluate(
        "element => { const box = element.getBoundingClientRect(); return box.top >= 0 && box.top < innerHeight; }"
    )


def test_revision_navigation_follows_document_order_and_stops_at_boundaries(
    page: Page, tmp_path
) -> None:
    doc = write_review_page(tmp_path, edits=revision_round())
    page.goto(doc.as_uri())

    previous = page.locator("#revisionPrevious")
    next_ = page.locator("#revisionNext")
    assert previous.is_disabled()
    assert not next_.is_disabled()

    next_.click()

    assert page.locator("#revisionCount").inner_text() == "2 / 2"
    assert "revised final passage" in page.locator(
        ".revision-location.current-revision"
    ).inner_text()
    assert next_.is_disabled()
    assert not previous.is_disabled()

    previous.click()
    assert page.locator("#revisionCount").inner_text() == "1 / 2"


def test_reviewer_can_toggle_clean_current_document_and_return_to_diff(
    page: Page, tmp_path
) -> None:
    doc = write_review_page(tmp_path, edits=revision_round())
    page.goto(doc.as_uri())

    page.locator("#revBtn").click()

    assert not page.locator("#revisionNavigator").is_visible()
    assert page.locator("ins.rev, del.rev").count() == 0
    assert "old first passage" not in page.locator("#doc").inner_text()
    assert "revised first passage" in page.locator("#doc").inner_text()

    page.locator("#revBtn").click()
    assert page.locator("#revisionNavigator").is_visible()
    assert page.locator("#revisionCount").inner_text() == "1 / 2"
    assert page.locator("ins.rev, del.rev").count() > 0


def test_changed_list_items_are_independent_revision_locations(page: Page, tmp_path) -> None:
    edits = {
        "baseline": "<ul><li>Old alpha.</li><li>Old beta.</li></ul>",
        "current": "<ul><li>New alpha.</li><li>New beta.</li></ul>",
    }
    doc = write_review_page(tmp_path, edits=edits)

    page.goto(doc.as_uri())

    assert page.locator("li.revision-location").count() == 2
    assert page.locator("#revisionCount").inner_text() == "1 / 2"


def test_structured_list_item_keeps_paragraphs_and_nested_list(page: Page, tmp_path) -> None:
    edits = {
        "baseline": (
            "<ul><li><p>Old summary.</p><ul>"
            "<li>Stable detail.</li><li>Old changed detail.</li>"
            "</ul></li></ul>"
        ),
        "current": (
            "<ul><li><p>New summary.</p><ul>"
            "<li>Stable detail.</li><li>New changed detail.</li>"
            "</ul></li></ul>"
        ),
    }
    doc = write_review_page(tmp_path, edits=edits)

    page.goto(doc.as_uri())

    locations = page.locator("li.revision-location")
    assert locations.count() == 2
    assert page.locator("#revisionCount").inner_text() == "1 / 2"
    assert locations.first.locator(":scope > p > ins.rev").count() == 1
    stable_item = page.locator("li:not(.revision-location)", has_text="Stable detail.")
    assert stable_item.count() == 1
    assert stable_item.locator("ins.rev, del.rev").count() == 0
    assert locations.nth(1).locator("ins.rev").inner_text() == "New"


def test_editing_enters_clean_document_from_default_diff(page: Page, tmp_path) -> None:
    doc = write_review_page(tmp_path, edits=revision_round())
    page.goto(doc.as_uri())

    page.locator("#editBtn").click()

    assert page.locator("#doc").get_attribute("contenteditable") == "true"
    assert not page.locator("#revisionNavigator").is_visible()
    assert page.locator("ins.rev, del.rev").count() == 0
    assert "old first passage" not in page.locator("#doc").inner_text()

    page.locator("#doc p").last.evaluate(
        "element => element.textContent = 'Reviewer-edited final passage.'"
    )
    page.locator("#editBtn").click()

    assert page.locator("#doc").get_attribute("contenteditable") == "false"
    assert "Reviewer-edited final passage." in page.locator("#doc").inner_text()
    assert page.locator("#revBtn").is_visible()


def test_page_without_latest_revision_uses_normal_document_view(page: Page, tmp_path) -> None:
    doc = write_review_page(tmp_path)

    page.goto(doc.as_uri())

    assert not page.locator("#revisionNavigator").is_visible()
    assert not page.locator("#revBtn").is_visible()
    assert page.locator(".revision-location").count() == 0
