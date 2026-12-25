"""E2E: the guide card on every page (#338, ADR-0192).

The ``page`` fixture serves every HTML response with the prod CSP (Caddyfile.tpl) and fails the
test on any CSP violation, so "0 violations on /today with the card shown" is the fixture plus a
card on screen.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe, server_clock
from tests.e2e.ui_actions import open_new_entry
from tests.ui_map import rd_shell
from tests.ui_map.locator import by_id, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
PAUSE = role("button", "pause").inside(CARD)
CANCELLED = "Closed without saving."  # the account step's own line (v2, #775)
FIRST_STEP = "account"  # v2 step 1
PILL = role("button", re.compile(r"^Resume the guide"))


def _start(base_url: str, page: Page) -> None:
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok


def _status(db_path: Path) -> str:
    return str(db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1"))


def test_no_card_before_the_guide_runs(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    page.goto(f"{base_url}/today")
    expect(to_playwright(page, CARD)).to_have_count(0)


def test_card_on_today_under_the_prod_csp(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    _start(base_url, page)
    page.goto(f"{base_url}/today")
    aside = to_playwright(page, ASIDE)
    expect(aside).to_be_visible()
    expect(aside).to_have_attribute("data-guide-step", FIRST_STEP)
    expect(aside).to_have_attribute("aria-live", "polite")
    expect(aside).to_contain_text("take me back")


def test_card_follows_to_other_pages_and_survives_a_reload(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, _ = live_server
    _start(base_url, page)
    for route in ("/accounts", "/ledger"):
        page.goto(f"{base_url}{route}")
        expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", FIRST_STEP)
    page.reload()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", FIRST_STEP)


def test_pause_hides_the_card_and_stores_the_pause(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _start(base_url, page)
    page.goto(f"{base_url}/today")
    to_playwright(page, PAUSE).click()
    expect(to_playwright(page, CARD)).to_have_count(0)
    assert _status(db_path) == "paused"
    page.reload()
    expect(to_playwright(page, CARD)).to_have_count(0)


@pytest.mark.parametrize("size", [(1440, 900), (375, 800)], ids=["desktop", "phone"])
def test_pause_leaves_a_pill_that_resumes_the_step(
    page: Page, live_server: tuple[str, Path], size: tuple[int, int]
) -> None:
    base_url, db_path = live_server
    page.set_viewport_size({"width": size[0], "height": size[1]})
    _start(base_url, page)
    for _ in range(2):  # account, accounts_tour: on to the categories step
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/settings?tab=categories")
    to_playwright(page, PAUSE).click()
    pill = to_playwright(page, PILL)
    expect(pill).to_be_in_viewport()
    expect(pill).to_have_text("guide \N{MIDDLE DOT} 3/15")
    assert _status(db_path) == "paused"
    pill.click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    assert _status(db_path) == "in_progress"


def test_ring_marks_the_named_control(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    _start(base_url, page)
    for _ in range(5):  # account, accounts_tour, categories, entry, transfer: on to the pay step
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/ledger?view=upcoming")
    ring = "document.querySelector('[data-guide-card]').dataset.guideRing"
    assert page.evaluate(ring) == "new-entry"
    # the ring is on the real, drawn control the card names: the header [ new entry ]
    expect(to_playwright(page, rd_shell.new_entry)).to_have_class(
        re.compile(r"\brd-guide-target\b.*\brd-guide-ring\b")
    )


def test_dialog_moves_the_card_and_a_cancel_says_nothing_was_saved(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _start(base_url, page)
    page.goto(f"{base_url}/settings?tab=prefs")
    page.wait_for_function("document.querySelector('[data-guide-card]') && window.htmx")
    note = page.get_by_text(CANCELLED)
    expect(note).to_be_hidden()
    page.wait_for_load_state("networkidle")
    open_new_entry(page)
    page.wait_for_function("document.body.dataset.guideDialog === 'open'")
    page.keyboard.press("Escape")
    page.wait_for_function("document.body.dataset.guideDialog === undefined")
    expect(note).to_be_visible()
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM transactions") == 0


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (375, 800)])
def test_card_never_covers_the_last_row_at_full_scroll(
    page: Page, live_server: tuple[str, Path], width: int, height: int
) -> None:
    base_url, db_path = live_server
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "500.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Groceries", "direction": "expense"}
    ).ok
    account_id = str(db_probe.account_id(db_path, "Checking"))
    category_id = str(db_probe.category_id(db_path, "Groceries"))
    for n in range(12):
        assert page.request.post(
            f"{base_url}/transactions",
            form={
                "operation_date": server_clock.today().isoformat(),
                "category_id": category_id,
                "account_id": account_id,
                "amount": "1.00",
                "description": f"row-{n}",
            },
        ).ok
    _start(base_url, page)
    for _ in range(1):  # the seeded account ticks step 1: accounts_tour, on to categories
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}/ledger")
    expect(to_playwright(page, ASIDE)).to_be_visible()
    menu = to_playwright(page, role("button", "Row menu", exact=True)).last
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(300)
    assert menu.evaluate(
        """el => {
          const r = el.getBoundingClientRect();
          const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return top === el || el.contains(top);
        }"""
    )
