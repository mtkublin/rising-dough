# Guard docstrings are prose; long lines are intentional.
# ruff: noqa: E501
"""E2E: modules that load on first use really load then, and work (T-MT86, requirements 10.2).

``lazy.js`` brings in ``feedback.js`` when the dialog opens, ``combobox.js`` when a category picker is
on the page and ``formula.js`` when a formula amount is. Each test records the script requests: the
module is absent at first paint, present after first use, and the control it owns works.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.journeys._world import World
from tests.e2e.ui_actions import choose_account, choose_category, open_new_entry
from tests.ui_map import entries, feedback, rd_shell

pytestmark = pytest.mark.e2e

LEDGER = "/ledger?view=actual&date_from=2000-01-01&date_to=2099-12-31"


def _loaded(world: World) -> list[str]:
    seen: list[str] = []
    world.page.on("requestfinished", lambda r: seen.append(r.url.split("?")[0].rsplit("/", 1)[-1]))
    return seen


def test_feedback_modules_load_when_the_dialog_first_opens(world: World) -> None:
    world.account("Checking")
    seen = _loaded(world)
    world.goto(LEDGER)
    assert "lazy.js" in seen
    assert "feedback.js" not in seen
    assert "feedback-snapshot.js" not in seen

    world.find(rd_shell.help_button).click()
    world.find(rd_shell.help_menu_feedback).click()

    expect(world.find(feedback.dialog)).to_be_visible()
    expect(world.find(feedback.title)).to_be_focused()  # feedback.js wired the open
    world.find(feedback.send).click()  # its validation answers, nothing is posted
    expect(world.find(feedback.title_error)).to_be_visible()
    assert "feedback.js" in seen


def test_combobox_loads_with_the_category_picker_and_picks(world: World) -> None:
    world.account("Checking")
    world.category("Groceries", "expense")
    seen = _loaded(world)
    world.goto(LEDGER)
    open_new_entry(world.page)
    choose_category(world.page, "Groceries")
    assert "combobox.js" in seen
    assert "formula.js" not in seen  # the formula is on the repeats tab only


def test_formula_loads_with_the_formula_amount_and_adds_a_component(world: World) -> None:
    world.account("Checking")
    world.category("Savings", "expense")
    seen = _loaded(world)
    world.goto(LEDGER)
    open_new_entry(world.page)
    world.find(entries.tab_repeats).click()
    choose_category(world.page, "Savings")
    choose_account(world.page, "Checking")
    world.find(entries.amount_formula).check(force=True)
    world.find(entries.formula_add_component).click()
    expect(world.find(entries.formula_percent)).to_have_count(2)
    assert "formula.js" in seen


def test_feedback_dialog_survives_a_failed_module_load(world: World) -> None:
    world.account("Checking")
    attempts: list[str] = []

    def abort(route: Route) -> None:
        attempts.append(route.request.url)
        route.abort()

    world.page.route("**/rd/js/feedback.js*", abort)
    world.goto(LEDGER)
    world.page.evaluate("document.getElementById('feedback').showModal()")
    world.page.wait_for_timeout(500)
    assert len(attempts) == 1
    # nothing blocks the form's native post (it has a real action), so the dialog is not dead
    prevented = world.page.evaluate(
        """() => {
            const form = document.querySelector('#feedback form');
            const event = new Event('submit', {cancelable: true});
            form.dispatchEvent(event);
            return event.defaultPrevented;
        }"""
    )
    assert prevented is False
    # the next open tries the module again
    world.page.evaluate("document.getElementById('feedback').close()")
    world.page.evaluate("document.getElementById('feedback').showModal()")
    world.page.wait_for_timeout(500)
    assert len(attempts) == 2
