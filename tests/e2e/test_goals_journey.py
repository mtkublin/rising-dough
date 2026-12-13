"""Goals journey: create a goal, then allocate money to it (T-GS06b; ADR-0106).

``--target=mockup`` runs it against the goals handoff pages (``pages/goals/list.html``,
``new.html``, ``allocate.html``). ``--target=app`` runs the same journey on the live app and
``test_envelope_lifecycle`` (T-GS23) walks create, allocate, release and archive end to end.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, Response, expect

from tests.e2e import db_probe
from tests.e2e.mockup_target import Journey
from tests.ui_map.locator import Locator, to_playwright

pytestmark = pytest.mark.e2e


def test_create_and_allocate(journey: Journey) -> None:
    if journey.target == "app":
        pytest.skip("the sample goals are the handoff's; the app run is test_envelope_lifecycle")
    goals = journey.ui("goals")
    page = journey.page

    journey.goto("/plan?tab=goals")
    expect(to_playwright(page, goals.goal_list)).to_be_visible()
    expect(to_playwright(page, goals.new_goal)).to_be_visible()
    expect(to_playwright(page, goals.reorder_handle("Vacation"))).to_be_visible()

    journey.goto("/goals/new")
    expect(to_playwright(page, goals.new_dialog)).to_be_visible()
    to_playwright(page, goals.name).fill("Bike")
    to_playwright(page, goals.target).fill("2000.00")
    expect(to_playwright(page, goals.name)).to_have_value("Bike")

    journey.goto("/goals/12/allocate")
    expect(to_playwright(page, goals.allocate_dialog)).to_be_visible()
    to_playwright(page, goals.amount).fill("500.00")
    expect(to_playwright(page, goals.amount)).to_have_value("500.00")


def _post_ok(journey: Journey, path: str, form: dict[str, str]) -> None:
    resp = journey.page.request.post(f"{journey.base_url}{path}", form=form)
    assert resp.ok, f"{path}: {resp.status}"


_UNIT_SETTLED = (
    "() => document.querySelector('#allocation-unit')?.textContent.includes('PLN') === true "
    "&& !document.querySelector('.htmx-request')"
)


_HTMX_IDLE = "() => !document.querySelector('.htmx-request')"


def _is_preview(response: Response) -> bool:
    """The live result-line fetch: a GET of the allocate or release dialog URL with an amount."""
    return response.request.method == "GET" and "amount=" in response.url


def _watch_oob_errors(page: Page) -> None:
    """Record every htmx:oobErrorNoTarget on the pages the journey opens (T-MT92)."""
    page.add_init_script(
        "window.__oobErrors = [];"
        "document.addEventListener('htmx:oobErrorNoTarget', "
        "e => window.__oobErrors.push(e.detail.content?.id ?? 'unknown'));"
    )


def _assert_no_oob_error(page: Page) -> None:
    """No htmx out-of-band swap found its target missing on this page (T-MT92)."""
    assert page.evaluate("window.__oobErrors") == []


def _move(
    journey: Journey,
    opener: Locator,
    fields: tuple[Locator, Locator, Locator, Locator],
    *,
    account: str,
    amount: str,
) -> None:
    """Open an allocate or release dialog, fill (dialog, account, amount, submit), save."""
    dialog, account_field, amount_field, submit = fields
    page = journey.page
    to_playwright(page, opener).click()
    expect(to_playwright(page, dialog)).to_be_visible()
    # The account change and the debounced amount input each fetch the live result line, whose
    # response swaps #allocation-unit out of band. Submit only after both responses are applied,
    # else a late one lands after the dialog is gone (htmx:oobErrorNoTarget; WebKit flake, T-MT71).
    with page.expect_response(_is_preview):
        to_playwright(page, account_field).select_option(account)
    page.wait_for_function(_UNIT_SETTLED)
    with page.expect_response(_is_preview):
        to_playwright(page, amount_field).fill(amount)
    page.wait_for_function(_UNIT_SETTLED)
    page.wait_for_function(_HTMX_IDLE)
    to_playwright(page, submit).click()
    expect(to_playwright(page, dialog)).to_be_hidden()
    page.wait_for_function(_HTMX_IDLE)
    _assert_no_oob_error(page)


def test_envelope_lifecycle(journey: Journey, request: pytest.FixtureRequest) -> None:
    """Create a 500.00 envelope, allocate 500.00, release 100.00, archive frees the last 400.00."""
    if journey.target != "app":
        pytest.skip("the handoff stub has fixed sample goals; the lifecycle runs on --target=app")
    _base, db_path = request.getfixturevalue("live_server")
    goals = journey.ui("goals")
    page = journey.page
    _watch_oob_errors(page)
    _post_ok(
        journey,
        "/accounts",
        {"name": "Checking", "currency": "PLN", "opening_balance": "1000.00"},
    )
    account = str(db_probe.account_id(db_path, "Checking"))

    # create through the dialog
    journey.goto("/plan?tab=goals")
    page.wait_for_function("typeof window.htmx === 'object'")
    to_playwright(page, goals.new_goal).click()
    expect(to_playwright(page, goals.new_dialog)).to_be_visible()
    to_playwright(page, goals.name).fill("Bike")
    to_playwright(page, goals.target).fill("500.00")
    to_playwright(page, goals.create_goal).click()
    expect(to_playwright(page, goals.new_dialog)).to_be_hidden()
    expect(to_playwright(page, goals.goal_link("Bike"))).to_be_visible()
    goal = db_probe.rows(db_path, "SELECT id, target_amount, kind FROM goals WHERE name = 'Bike'")
    assert [(r[1], r[2]) for r in goal] == [(50000, "envelope")]
    goal_id = int(goal[0][0])

    # allocate 500.00 from the PLN account: progress shows 500.00 and the loaf is on the shelf
    to_playwright(page, goals.goal_link("Bike")).click()
    page.wait_for_url(f"**/goals/{goal_id}")
    page.wait_for_function("typeof window.htmx === 'object'")
    expect(to_playwright(page, goals.progress_bar)).to_have_attribute(
        "aria-label", "0 percent saved"
    )
    allocate_fields = (
        goals.allocate_dialog,
        goals.from_account,
        goals.amount,
        goals.allocate_submit,
    )
    _move(journey, goals.allocate, allocate_fields, account=account, amount="500.00")
    expect(to_playwright(page, goals.held_in)).to_contain_text("Checking")
    expect(to_playwright(page, goals.held_in)).to_contain_text("500.00")
    expect(to_playwright(page, goals.progress_bar)).to_have_attribute(
        "aria-label", "100 percent saved, target reached"
    )
    assert _allocation_amounts(db_path, goal_id) == [50000]

    journey.goto("/plan?tab=goals")
    expect(to_playwright(page, goals.shelf)).to_be_visible()
    expect(to_playwright(page, goals.loaf("Bike"))).to_be_visible()

    # release 100.00
    journey.goto(f"/goals/{goal_id}")
    page.wait_for_function("typeof window.htmx === 'object'")
    release_fields = (
        goals.release_dialog,
        goals.back_to_account,
        goals.release_amount,
        goals.release_submit,
    )
    _move(journey, goals.release, release_fields, account=account, amount="100.00")
    expect(to_playwright(page, goals.held_in)).to_contain_text("400.00")
    expect(to_playwright(page, goals.progress_bar)).to_have_attribute(
        "aria-label", "80 percent saved"
    )
    assert _allocation_amounts(db_path, goal_id) == [50000, -10000]

    # archive releases the remaining 400.00 back to the account
    to_playwright(page, goals.archive).click()
    expect(to_playwright(page, goals.archive_dialog)).to_be_visible()
    to_playwright(page, goals.archive_confirm).click()
    expect(to_playwright(page, goals.archive_dialog)).to_be_hidden()
    assert _allocation_amounts(db_path, goal_id) == [50000, -10000, -40000]
    archived = db_probe.scalar(db_path, "SELECT archived_at FROM goals WHERE id = ?", goal_id)
    assert archived is not None

    # the loaf stays on the shelf after the archive
    journey.goto("/plan?tab=goals")
    expect(to_playwright(page, goals.loaf("Bike"))).to_be_visible()


def _allocation_amounts(db_path: Path, goal_id: int) -> list[int]:
    found = db_probe.rows(
        db_path,
        "SELECT amount FROM goal_allocations WHERE goal_id = ? AND deleted_at IS NULL ORDER BY id",
        goal_id,
    )
    return [int(r[0]) for r in found]
