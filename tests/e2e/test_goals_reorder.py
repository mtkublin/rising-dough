"""E2E: reorder goals by keyboard (T-GS27, docs/design/goals-starter/ Reordering goals).

Focus the ≡ handle, Space lifts, Up/Down move, Space drops (one POST /goals/order); Escape puts the
rows back and posts nothing. A polite live region says "Vacation, position 1 of 4".
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.ui_map import goals
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

NAMES = ("Emergency fund", "Holiday", "Laptop", "Vacation")


def _seed(base_url: str, page: Page) -> None:
    for name in NAMES:
        assert page.request.post(
            f"{base_url}/goals",
            form={
                "kind": "envelope",
                "name": name,
                "target_amount": "1000.00",
                "currency": "PLN",
                "deadline": "",
                "color": "",
                "note": "",
            },
        ).ok


def _stored_order(db_path: Path) -> list[str]:
    found = db_probe.rows(
        db_path, "SELECT name FROM goals WHERE deleted_at IS NULL ORDER BY sort_order, id"
    )
    return [str(r[0]) for r in found]


def _shown_order(page: Page) -> list[str]:
    texts = to_playwright(page, goals.rows).all_inner_texts()
    return [next(name for name in NAMES if name in text) for text in texts]


def _open(base_url: str, page: Page) -> list[str]:
    posts: list[str] = []
    page.on(
        "request",
        lambda r: (
            posts.append(r.url) if r.method == "POST" and r.url.endswith("/goals/order") else None
        ),
    )
    page.goto(f"{base_url}/plan?tab=goals")
    page.wait_for_function("typeof window.htmx === 'object'")
    expect(to_playwright(page, goals.goal_list)).to_be_visible()
    return posts


def test_keyboard_reorder_posts_once_and_persists(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    _seed(base_url, page)
    assert _stored_order(db_path) == list(NAMES)
    posts = _open(base_url, page)
    live = to_playwright(page, goals.reorder_live)

    to_playwright(page, goals.reorder_handle("Vacation")).focus()
    page.keyboard.press("Space")
    expect(live).to_have_text("Vacation, position 4 of 4")
    for position in (3, 2, 1):
        page.keyboard.press("ArrowUp")
        expect(live).to_have_text(f"Vacation, position {position} of 4")
    assert posts == []
    page.keyboard.press("Space")

    expected = ["Vacation", "Emergency fund", "Holiday", "Laptop"]
    for _ in range(50):
        if _stored_order(db_path) == expected:
            break
        page.wait_for_timeout(100)
    assert _stored_order(db_path) == expected
    assert len(posts) == 1

    # focus returns to the dropped goal's handle after the #main reload
    expect(to_playwright(page, goals.reorder_handle("Vacation"))).to_be_focused()

    page.reload()
    assert _shown_order(page) == expected
    assert len(posts) == 1


def test_escape_restores_the_order_and_posts_nothing(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    _seed(base_url, page)
    posts = _open(base_url, page)
    live = to_playwright(page, goals.reorder_live)

    to_playwright(page, goals.reorder_handle("Vacation")).focus()
    page.keyboard.press("Space")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("ArrowUp")
    expect(live).to_have_text("Vacation, position 2 of 4")
    assert _shown_order(page)[1] == "Vacation"
    page.keyboard.press("Escape")

    assert _shown_order(page) == list(NAMES)
    expect(live).to_have_text("Vacation, position 4 of 4")
    page.wait_for_timeout(500)
    assert posts == []
    assert _stored_order(db_path) == list(NAMES)
