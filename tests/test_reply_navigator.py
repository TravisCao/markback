from playwright.sync_api import Page

from browser_helpers import annotation, write_review_page


def fresh_reply(original_text: str, quote: str, annotation_id: str = "a1") -> dict:
    item = annotation(original_text, quote)
    item["id"] = annotation_id
    item["thread"].append(
        {
            "author": "agent",
            "time": "2026-07-20 12:00:00",
            "text": "Updated in this round.",
            "newInRound": True,
        }
    )
    return item


def test_mixed_round_combines_revisions_and_replies_in_document_order(
    page: Page, tmp_path
) -> None:
    baseline = (
        "<p>The old opening.</p>"
        "<p>The anchored middle passage.</p>"
        "<p>The old ending.</p>"
    )
    current = (
        "<p>The revised opening.</p>"
        "<p>The anchored middle passage.</p>"
        "<p>The revised ending.</p>"
    )
    doc = write_review_page(
        tmp_path,
        annotations=[fresh_reply(current, "anchored middle")],
        edits={"baseline": baseline, "current": current},
    )

    page.goto(doc.as_uri())

    assert page.locator("#revisionCount").inner_text() == "1 / 3"
    page.locator("#revisionNext").click()
    assert page.locator("#revisionCount").inner_text() == "2 / 3"
    assert page.locator('mark.ann.current-update[data-id="a1"]').count() == 1
    assert page.locator('.card.current-update[data-id="a1"]').count() == 1


def test_unchanged_cards_are_folded_and_can_be_expanded(page: Page, tmp_path) -> None:
    body = (
        "<p>The older anchored passage.</p>"
        "<p>The newly answered passage.</p>"
    )
    older = annotation(body, "older anchored")
    fresh = fresh_reply(body, "newly answered", "a2")
    doc = write_review_page(tmp_path, body=body, annotations=[older, fresh])

    page.goto(doc.as_uri())

    older_card = page.locator('.card[data-id="a1"]')
    fresh_card = page.locator('.card[data-id="a2"]')
    assert page.locator("#revisionCount").inner_text() == "1 / 1"
    assert older_card.evaluate("element => element.classList.contains('collapsed')")
    assert older_card.locator(".quoteline").inner_text() == "“older anchored”"
    assert older_card.locator(".count").inner_text() == "1 条"
    assert older_card.locator('[data-fold="a1"]').get_attribute("title") == "展开"
    assert not fresh_card.evaluate("element => element.classList.contains('collapsed')")

    older_card.locator('[data-fold="a1"]').click()

    assert not older_card.evaluate("element => element.classList.contains('collapsed')")
    assert older_card.locator(".msg").is_visible()
    assert older_card.locator(".msg").inner_text().find("Check this passage.") >= 0


def test_reply_only_round_focuses_one_card_with_multiple_new_replies(
    page: Page, tmp_path
) -> None:
    body = "<p>The reply-only anchored passage.</p>"
    item = fresh_reply(body, "reply-only anchored")
    item["thread"].extend(
        [
            {
                "author": "agent",
                "time": "2026-07-20 12:01:00",
                "text": "One more update from this round.",
                "newInRound": True,
            },
            {
                "author": "reviewer",
                "time": "2026-07-20 12:02:00",
                "text": "A follow-up after those updates.",
            },
        ]
    )
    doc = write_review_page(tmp_path, body=body, annotations=[item])

    page.goto(doc.as_uri())

    assert page.locator("#revisionNavigator").is_visible()
    assert page.locator("#revisionCount").inner_text() == "1 / 1"
    assert page.locator('mark.ann.current-update[data-id="a1"]').count() == 1
    assert page.locator('.card.current-update[data-id="a1"]').count() == 1
    assert page.locator('.card[data-id="a1"] .msg').count() == 4


def test_reply_navigation_highlights_every_fragment_of_a_split_anchor(
    page: Page, tmp_path
) -> None:
    body = "<p>The <em>cross-node</em> anchor remains intact.</p>"
    item = fresh_reply("The cross-node anchor remains intact.", "The cross-node anchor")
    doc = write_review_page(tmp_path, body=body, annotations=[item])

    page.goto(doc.as_uri())

    fragments = page.locator('mark.ann[data-id="a1"]')
    assert fragments.count() == 3
    assert page.locator('mark.ann.current-update[data-id="a1"]').count() == 3


def test_reply_navigation_orders_anchors_then_detached_replies(
    page: Page, tmp_path
) -> None:
    body = "<p>The first anchor appears before the second anchor.</p>"
    detached = fresh_reply(
        "Unique detached prefix no longer exists unique detached suffix",
        "no longer exists",
        "a3",
    )
    second = fresh_reply(body, "second anchor", "a2")
    first = fresh_reply(body, "first anchor", "a1")
    doc = write_review_page(
        tmp_path,
        body=body,
        annotations=[detached, second, first],
    )

    page.goto(doc.as_uri())

    assert page.locator("#revisionCount").inner_text() == "1 / 3"
    assert page.locator("mark.ann.current-update").inner_text() == "first anchor"
    assert page.locator('.orphan.new[data-id="a3"]').evaluate(
        "element => getComputedStyle(element).borderLeftColor === 'rgb(124, 92, 255)'"
    )

    page.locator("#revisionNext").click()
    assert page.locator("mark.ann.current-update").inner_text() == "second anchor"

    page.locator("#revisionNext").click()
    assert page.locator("#revisionCount").inner_text() == "3 / 3"
    detached_card = page.locator('.orphan.current-update[data-id="a3"]')
    assert detached_card.count() == 1
    assert detached_card.locator(".detachedbadge").inner_text() == "已脱离原文"
