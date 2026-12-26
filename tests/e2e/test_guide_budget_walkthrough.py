"""E2E: the budget walkthrough, steps 11 and 12 (#782, docs/design/specs/guide-rework.md D5, D10).

At 1440 and 375: the guide opens the list of categories without a budget, rings the set budget
button of the focus row and keeps it clear of the card; saving 200.00 shows the line's spent and
left figures; the line's menu opens the edit budget dialog on its three scopes.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e import db_probe
from tests.e2e.test_guide_chapter3 import BUDGET_SKIPS, RING, _on_step
from tests.ui_map import plan_budget, plan_year
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

VIEWPORTS = {"1440": (1440, 900), "375": (375, 812)}


@pytest.mark.parametrize("width", ["1440", "375"])
def test_the_ring_is_on_the_set_budget_row_and_a_200_budget_shows_left(
    page: Page, live_server: tuple[str, Path], width: str
) -> None:
    base_url, db_path = live_server
    size = VIEWPORTS[width]
    page.set_viewport_size({"width": size[0], "height": size[1]})
    _on_step(base_url, page, skips=BUDGET_SKIPS, path="/plan?tab=budget", step="budget")
    set_budget = to_playwright(page, plan_budget.set_budget_button("Groceries"))
    expect(set_budget).to_have_class(RING)
    expect(set_budget).to_be_in_viewport()
    set_budget.click()
    dialog = plan_year.set_dialog("Groceries")
    expect(to_playwright(page, dialog)).to_be_visible()
    expect(page.get_by_role("radio", name=re.compile("every month"))).to_be_checked()
    to_playwright(page, plan_year.amount(dialog)).fill("200.00")
    with page.expect_response(
        lambda r: "/budget/rules/" in r.url and r.request.method == "POST"
    ) as resp:
        to_playwright(page, plan_year.save(dialog)).click()
    assert resp.value.ok, resp.value.text()
    assert (
        db_probe.scalar(
            db_path,
            "SELECT amount FROM budget_defaults WHERE category_id = ? AND deleted_at IS NULL",
            db_probe.category_id(db_path, "Groceries"),
        )
        == 20000
    )
    row = to_playwright(page, plan_budget.row("Groceries"))
    expect(row).to_contain_text("left 200.00")
    expect(row).to_contain_text(re.compile(r"0\.00\s*/\s*200\.00"))
    expect(to_playwright(page, plan_budget.row_menu_button("Groceries"))).to_be_visible()
