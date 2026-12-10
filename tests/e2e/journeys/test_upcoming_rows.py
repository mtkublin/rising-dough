"""Ledger > Upcoming rows: skip and undo a future occurrence, promote an overdue one (T-LU24)."""

from __future__ import annotations

from datetime import date

import pytest
from playwright.sync_api import expect

from budget_planner.web.view_models import day_month_upper
from tests.e2e.journeys._world import World, days_from_today
from tests.ui_map import entries, ledger, shell, today
from tests.ui_map.locator import Locator, by_id, role

pytestmark = pytest.mark.e2e

UPCOMING = "/ledger?view=upcoming&all=1"
hero_figure = by_id("ledger-figure")


def _occurrence(rule: int, day: str) -> Locator:
    return ledger.upcoming_row(f"r-{rule}-{day}")


def test_skip_a_future_occurrence_then_undo(world: World) -> None:
    day = days_from_today(3)
    rule = world.rule(world.account(), world.category("Rent"), "800.00", "skip-rule", start=day)
    world.goto(UPCOMING)
    row = _occurrence(rule, day)
    expect(world.find(row)).to_have_attribute("data-state", "to_come")
    world.find(role("button", "Row menu").inside(row)).click()
    world.find(role("menuitem", "skip this month", exact=True).inside(row)).click()

    expect(world.find(row)).to_have_attribute("data-state", "skipped")
    expect(world.find(row)).to_contain_text("skipped")
    assert (
        world.scalar(
            "SELECT COUNT(*) FROM recurring_rule_overrides WHERE rule_id = ? AND state = 'skipped'",
            (rule,),
        )
        == 1
    )

    world.find(role("button", "undo").inside(row)).click()
    expect(world.find(row)).to_have_attribute("data-state", "to_come")
    world.wait_rows(
        "SELECT 1 FROM recurring_rule_overrides WHERE rule_id = ? AND state = 'skipped'",
        (rule,),
        count=0,
    )


def test_promote_an_overdue_recurring_row(world: World) -> None:
    start = days_from_today(-3)
    rule = world.rule(
        world.account(), world.category("Rent"), "800.00", "overdue-rule", start=start
    )
    world.write(
        "UPDATE recurring_rules SET next_due = ? WHERE id = ?", (start, rule)
    )  # a past due date
    world.goto(UPCOMING)
    row = _occurrence(rule, start)
    expect(world.find(row)).to_have_attribute("data-state", "overdue")
    figure_before = world.find(hero_figure).inner_text()
    world.find(role("link", "promote").inside(row)).click()
    expect(world.find(ledger.slideover)).to_be_visible()
    world.find(entries.promote_submit).click()

    expect(world.find(ledger.slideover)).to_have_count(0)
    txn = world.wait_rows(
        "SELECT * FROM transactions WHERE promoted_from_recurring_rule_id = ?", (rule,)
    )[0]
    assert (txn["amount"], txn["promoted_from_recurring_date"]) == (80000, start)
    world.goto(UPCOMING)
    expect(world.find(row)).to_have_count(0)  # the overdue occurrence left the list
    assert world.find(hero_figure).inner_text() != figure_before


def test_saved_flash_is_scrolled_into_view_after_a_skip_on_a_scrolled_page(world: World) -> None:
    """T-MT25: a success flash renders at the page top; a scrolled page brings it into view."""
    day = days_from_today(3)
    rule = world.rule(world.account(), world.category("Rent"), "800.00", "flash-rule", start=day)
    world.goto("/today")
    row = today.upcoming_recurring(rule)
    world.find(role("button", "Row menu").inside(row)).click()
    # The page is far longer than the viewport, scrolled down; the click happens on the open menu.
    world.page.evaluate("document.body.style.minHeight = '4000px'")
    world.page.evaluate("window.scrollTo(0, 600)")
    world.page.evaluate(
        "document.querySelector('[data-js=\"row-menu\"]').scrollIntoView({block: 'center'})"
    )
    world.find(role("menuitem", "skip", exact=True).inside(row)).click()
    flash = world.find(shell.flash_region)
    expect(flash).to_contain_text(
        f"Skipped {day_month_upper(date.fromisoformat(day), padded=True)}"
    )
    # The scroll is smooth (T-MT41): the assertion retries until it has brought the flash on screen.
    expect(flash).to_be_in_viewport()
