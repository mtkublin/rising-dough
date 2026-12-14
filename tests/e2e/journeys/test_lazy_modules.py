# Guard docstrings are prose; long lines are intentional.
# ruff: noqa: E501
"""E2E: modules that load on first use really load then, and work (T-MT86, requirements 10.2).

``lazy.js`` keeps ``feedback.js``, ``combobox.js`` and ``formula.js`` out of first paint and fetches them
when the browser is idle after ``load`` (on first use is the fallback). Each test records the script
requests: the module is not requested before the ``load`` event, is present after first use, and the
control it owns works.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.journeys._world import World
from tests.e2e.ui_actions import choose_account, choose_category, open_new_entry, wait_lazy_ready
from tests.ui_map import entries, feedback, rd_shell

pytestmark = pytest.mark.e2e

LEDGER = "/ledger?view=actual&date_from=2000-01-01&date_to=2099-12-31"


def _loaded(world: World) -> tuple[list[str], list[str]]:
    """The script files fetched so far, and a snapshot of them taken when the ``load`` event fires."""
    seen: list[str] = []
    at_load: list[str] = []
    world.page.on("requestfinished", lambda r: seen.append(r.url.split("?")[0].rsplit("/", 1)[-1]))
    world.page.on("load", lambda _: at_load.extend(seen))
    return seen, at_load


def test_feedback_modules_load_when_the_dialog_first_opens(world: World) -> None:
    world.account("Checking")
    seen, at_load = _loaded(world)
    world.goto(LEDGER)
    assert "lazy.js" in at_load
    assert "feedback.js" not in at_load
    assert "feedback-snapshot.js" not in at_load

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
    seen, at_load = _loaded(world)
    world.goto(LEDGER)
    open_new_entry(world.page)
    choose_category(world.page, "Groceries")
    assert "combobox.js" not in at_load
    assert "combobox.js" in seen


_WATCH_BUSY = """(fieldset) => {
  window.busySeen = false;
  new MutationObserver((rows) => {
    // oldValue 'true' also catches a set and clear that land in one task
    if (fieldset.getAttribute('aria-busy') === 'true' || rows.some((r) => r.oldValue === 'true'))
      window.busySeen = true;
  }).observe(fieldset, { attributes: true, attributeOldValue: true, attributeFilter: ['aria-busy'] });
}"""  # observes the picker fieldset (it carries aria-busy), nothing else


def test_first_tap_before_the_combobox_module_arrives_is_replayed(world: World) -> None:
    world.account("Checking")
    world.category("Groceries", "expense")

    parked: list[Route] = []
    released: list[bool] = []

    def late(route: Route) -> None:
        # parked until the test has tapped: a fixed delay raced the slow CI dialog open (tip run 49172912973)
        if released:
            route.continue_()
        else:
            parked.append(route)

    world.page.route("**/rd/js/combobox.js*", late)
    world.page.goto(
        f"{world.base_url}{LEDGER}"
    )  # not world.goto: networkidle would wait for the parked module
    world.page.wait_for_function("() => typeof window.htmx !== 'undefined'")
    open_new_entry(world.page)
    world.find(entries.category_group).evaluate(_WATCH_BUSY)
    world.find(entries.category_search).click()  # the module is still parked: this tap is held
    expect(world.find(entries.category_group)).to_have_attribute("aria-busy", "true")
    for _ in range(100):  # the idle prefetch (or this tap) requested the module
        if parked:
            break
        world.page.wait_for_timeout(100)
    released.append(True)
    for route in parked:
        route.continue_()
    expect(world.find(entries.category_query)).to_be_visible(
        timeout=15_000
    )  # ... and replayed once
    expect(world.find(entries.category_query)).to_be_focused()
    expect(world.find(entries.category_group)).not_to_have_attribute("aria-busy", "true")
    assert world.page.evaluate("() => window.busySeen") is True  # busy while the tap was held
    wait_lazy_ready(world.page, "combobox")


def test_formula_loads_with_the_formula_amount_and_adds_a_component(world: World) -> None:
    world.account("Checking")
    world.category("Savings", "expense")
    seen, at_load = _loaded(world)
    world.goto(LEDGER)
    open_new_entry(world.page)
    world.find(entries.tab_repeats).click()
    choose_category(world.page, "Savings")
    choose_account(world.page, "Checking")
    world.find(entries.amount_formula).check(force=True)
    wait_lazy_ready(world.page, "formula")
    world.find(entries.formula_add_component).click()
    expect(world.find(entries.formula_percent)).to_have_count(2)
    assert "formula.js" not in at_load
    assert "formula.js" in seen


def test_feedback_dialog_survives_a_failed_module_load(world: World) -> None:
    world.account("Checking")
    attempts: list[str] = []

    def abort(route: Route) -> None:
        attempts.append(route.request.url)
        route.abort()

    world.page.route("**/rd/js/feedback.js*", abort)
    world.goto(LEDGER)
    for _ in range(100):  # the idle prefetch is the first attempt, and it fails
        if attempts:
            break
        world.page.wait_for_timeout(100)
    assert len(attempts) == 1
    world.page.evaluate("document.getElementById('feedback').showModal()")
    world.page.wait_for_timeout(500)
    assert len(attempts) == 2  # opening retries the module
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
    assert len(attempts) == 3
