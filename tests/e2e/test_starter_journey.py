"""Starter journeys (T-GS25, T-GS26; ADR-0106).

``test_check_in_undo_drawer_and_welcome`` walks the goals-starter handoff pages
(``--target=mockup``). The app journeys run on ``--target=app``: meet Levi, check in, reconcile
and hear the milestone, hide the starter; and a dormant Levi woken by a real entry.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys import _world
from tests.e2e.journeys._world import World
from tests.e2e.mockup_target import Journey
from tests.e2e.ui_actions import choose_account, choose_category, fill_stable
from tests.ui_map import accounts, entries, guide_entry, starter as ui_starter
from tests.ui_map.locator import to_playwright
from tests.ui_map.mockup_routes import GOALS_ROOT

pytestmark = pytest.mark.e2e


def _open(journey: Journey, route: str, page: str) -> None:
    """Open an app ``route``; the mockup serves the goals-starter ``pages/<page>`` instead."""
    if journey.target == "mockup":
        journey.page.goto(f"{journey.base_url}/{GOALS_ROOT.name}/pages/{page}")
    else:
        journey.goto(route)


def test_check_in_undo_drawer_and_welcome(journey: Journey) -> None:
    if journey.target == "app":
        pytest.skip("the handoff walk; the app journeys are test_app_* below")
    starter = journey.ui("starter")
    page = journey.page

    _open(journey, "/", "today/today.html")
    expect(to_playwright(page, starter.card_name)).to_be_visible()
    expect(to_playwright(page, starter.state_line("rising"))).to_be_visible()
    expect(to_playwright(page, starter.earlier_day)).to_be_visible()
    to_playwright(page, starter.check_in).click()
    # a status role takes no name from content, so match it by role and text in the browser
    expect(page.get_by_role("status").filter(has_text="✓ today's covered")).to_be_visible()
    if journey.target == "mockup":
        # today.html leads to the older today--covered (no undo); the undo state is its own page
        _open(journey, "/", "today/checkin-undo.html")
    expect(to_playwright(page, starter.undo)).to_be_visible()
    to_playwright(page, starter.undo).click()
    expect(to_playwright(page, starter.check_in)).to_be_visible()
    expect(to_playwright(page, starter.undo)).to_have_count(0)

    to_playwright(page, starter.badge).click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    expect(to_playwright(page, starter.achievements_list).first).to_be_visible()

    _open(journey, "/?welcome=1", "today/today--welcome.html")
    expect(to_playwright(page, starter.welcome_title)).to_be_visible()
    expect(to_playwright(page, starter.say_hi)).to_be_visible()
    expect(to_playwright(page, starter.hide_it)).to_be_visible()

    _open(journey, "/settings?tab=preferences", "settings/preferences.html")
    expect(to_playwright(page, starter.starter_option("shown"))).to_be_visible()
    expect(to_playwright(page, starter.starter_name)).to_have_value("Levi")


def today_iso() -> str:
    return _world.today().isoformat()


PREF_SQL = "SELECT value FROM user_preferences WHERE user_id = 1 AND key = ?"


@pytest.fixture
def world(request: pytest.FixtureRequest, journey: Journey) -> World:
    """The signed-in app page with DB helpers; the handoff run skips the app journeys."""
    if journey.target != "app":
        pytest.skip("the app journey")
    _base, db_path = request.getfixturevalue("live_server")
    return World(page=journey.page, base_url=journey.base_url, db_path=db_path)


def _forget_levi(world: World) -> None:
    """The suite's user has met Levi (conftest); this journey meets the one welcome (#781)."""
    world.write("DELETE FROM user_preferences WHERE user_id = 1 AND key = 'starter_welcomed'")
    world.write("DELETE FROM guide_state WHERE user_id = 1")


def test_app_welcome_check_in_reconcile_and_hide(world: World) -> None:
    starter = ui_starter
    page = world.page
    _forget_levi(world)
    assert world.page.request.post(
        f"{world.base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    ).ok
    # a real ledger entry (not today: that would cover today) keeps Levi awake once he launches
    assert world.page.request.post(
        f"{world.base_url}/categories", form={"name": "Food", "direction": "expense"}
    ).ok
    assert world.page.request.post(
        f"{world.base_url}/transactions",
        form={
            "operation_date": (_world.today() - timedelta(days=3)).isoformat(),
            "category_id": str(world.scalar("SELECT id FROM categories WHERE name = 'Food'")),
            "account_id": str(world.scalar("SELECT id FROM accounts WHERE name = 'Checking'")),
            "amount": "30.00",
            "description": "bun",
        },
    ).ok

    # welcome: later stores both markers and closes the one dialog (the page refreshes)
    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
    to_playwright(page, guide_entry.later_button).click()
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_have_count(0)
    assert world.scalar(PREF_SQL, ("starter_welcomed",)) == "true"

    # the badge launched Levi (it leaves dormant); the card's control refetch raced the
    # launch, so reload Today to read the launched state
    page.wait_for_function(
        "document.querySelector('#starter-badge [data-state]').dataset.state !== 'dormant'"
    )
    world.goto("/today")
    to_playwright(page, starter.check_in).click()
    # a status role takes no name from content, so match it by role and text in the browser
    expect(page.get_by_role("status").filter(has_text="✓ today's covered")).to_be_visible()
    # data-fed rides the badge art, which has no role or name: read the attribute in the browser
    page.wait_for_function("document.querySelector('#starter-badge [data-fed]') !== null")
    checkin_days = world.rows("SELECT day FROM starter_checkins WHERE deleted_at IS NULL")
    assert [r["day"] for r in checkin_days] == [today_iso()]

    # reconcile the account: first reconciliation announces its milestone once, with a link
    account = world.scalar("SELECT id FROM accounts WHERE name = 'Checking'")
    world.goto("/accounts")
    to_playwright(page, accounts.reconcile_button(account)).click()
    to_playwright(page, accounts.reconcile_actual).fill("70.00")
    to_playwright(page, accounts.reconcile_record).click()
    toast = page.get_by_role("status").filter(
        has_text="Balanced. First reconciliation, Levi's fed."
    )
    expect(toast).to_be_visible()
    to_playwright(page, starter.toast_milestones).click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    announced = world.rows(
        "SELECT announced_at, retro FROM starter_milestones"
        " WHERE milestone = 'first_reconciliation' AND deleted_at IS NULL"
    )
    assert len(announced) == 1
    assert announced[0]["announced_at"] is not None
    assert announced[0]["retro"] == 0
    to_playwright(page, starter.drawer_close).click()
    page.keyboard.press("Escape")  # no dialog may stay modal over the Settings step
    expect(to_playwright(page, starter.drawer)).not_to_be_visible()

    # hide the starter in Preferences: stored, and the badge is gone
    world.goto("/settings?tab=prefs")
    expect(to_playwright(page, starter.badge)).to_be_visible()
    expect(to_playwright(page, starter.starter_form)).to_be_visible()
    with page.expect_response(lambda r: r.url.endswith("/starter/badge")):
        to_playwright(page, starter.starter_option("hidden")).check(force=True)
    world.wait_rows(
        "SELECT value FROM user_preferences WHERE user_id = 1 AND key = 'show_starter'"
        " AND value = 'false'"
    )
    world.goto("/today")
    expect(to_playwright(page, starter.badge)).to_have_count(0)
    expect(to_playwright(page, starter.card_name)).to_have_count(0)


def test_app_dormant_levi_wakes_on_a_real_entry(world: World) -> None:
    starter = ui_starter
    page = world.page
    assert world.page.request.post(
        f"{world.base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "100.00"},
    ).ok
    assert world.page.request.post(
        f"{world.base_url}/categories", form={"name": "Food", "direction": "expense"}
    ).ok

    world.goto("/today")
    expect(to_playwright(page, starter.state_line("dormant"))).to_be_visible()
    expect(to_playwright(page, starter.check_in)).to_have_count(0)
    to_playwright(page, starter.log_something).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    choose_category(page, "Food")
    choose_account(page, "Checking")
    fill_stable(to_playwright(page, entries.hero_amount), "12.34")
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), "bun")
    with page.expect_response(
        lambda r: r.url.endswith("/transactions") and r.request.method == "POST"
    ) as resp:
        to_playwright(page, entries.save).click()
    assert resp.value.ok, resp.value.text()
    assert world.scalar("SELECT amount FROM transactions WHERE description = 'bun'") == 1234

    world.goto("/today")
    expect(to_playwright(page, starter.state_line("dormant"))).to_have_count(0)
    page.wait_for_function(
        "document.querySelector('#starter-badge [data-state]').dataset.state !== 'dormant'"
    )


def test_app_welcome_opens_on_the_hello_row_at_1024_and_375(world: World) -> None:
    page = world.page
    _forget_levi(world)
    for width, height in ((1024, 768), (375, 667)):
        page.set_viewport_size({"width": width, "height": height})
        world.goto("/today")
        expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
        # the dialog scrolls its own body: it must open at the top, on the hello row
        tops = page.evaluate(
            "() => [...document.querySelectorAll('#guide-welcome, #guide-welcome *')]"
            ".filter(e => e.scrollTop > 0).length"
        )
        assert tops == 0, width


def test_app_welcome_title_and_badge_fit_the_phone_dialog(world: World) -> None:
    page = world.page
    _forget_levi(world)
    page.set_viewport_size({"width": 375, "height": 667})
    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
    top, height, badge = page.evaluate(
        "() => [document.querySelector('#guide-welcome-title').getBoundingClientRect().top"
        " - document.querySelector('#guide-welcome').getBoundingClientRect().top,"
        " document.querySelector('#guide-welcome').clientHeight,"
        " document.querySelector('#guide-welcome .rd-starter--badge')"
        ".getBoundingClientRect().width]"
    )
    assert 0 <= top < height
    assert badge <= 56


def test_app_welcome_bad_name_keeps_the_value_and_focuses_the_field(world: World) -> None:
    page = world.page
    _forget_levi(world)
    for width, height in ((1024, 768), (375, 667)):
        page.set_viewport_size({"width": width, "height": height})
        world.goto("/today")
        expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
        page.evaluate(
            "document.getElementById('welcome-starter-name').removeAttribute('maxlength')"
        )
        page.fill("#welcome-starter-name", "x" * 25)
        to_playwright(page, guide_entry.start_button).click()
        expect(to_playwright(page, guide_entry.welcome_name_error)).to_be_visible()
        assert page.evaluate("document.activeElement.id") == "welcome-starter-name", width
        inside = page.evaluate(
            "() => { const d = document.getElementById('guide-welcome').getBoundingClientRect();"
            " const e = document.getElementById('welcome-starter-name-error')"
            ".getBoundingClientRect();"
            " return [d.top, d.bottom, e.top, e.bottom]; }"
        )
        assert inside[0] <= inside[2] + 0.5 and inside[3] <= inside[1] + 0.5, (width, inside)
        assert world.rows(PREF_SQL, ("starter_welcomed",)) == [], width


def test_app_welcome_closed_with_esc_acts_as_later_and_never_opens_over_a_guide(
    world: World,
) -> None:
    page = world.page
    _forget_levi(world)

    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
    page.keyboard.press("Escape")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_have_count(0)
    page.wait_for_function(
        "async () => (await (await fetch('/today')).text()).indexOf('guide-welcome-loader') < 0"
    )
    assert world.scalar(PREF_SQL, ("starter_welcomed",)) == "true"
    seen = "SELECT welcome_seen_at IS NOT NULL FROM guide_state WHERE user_id = 1"
    assert world.scalar(seen) == 1

    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_have_count(0)

    # a running guide: the markers are unset again, yet the welcome is not offered
    _forget_levi(world)
    assert page.request.post(f"{world.base_url}/guide/start", form={"scope": "all"}).ok
    assert world.scalar("SELECT status FROM guide_state WHERE user_id = 1") == "in_progress"
    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_have_count(0)


def test_app_hide_it_leaves_no_console_error(world: World) -> None:
    page = world.page
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    _forget_levi(world)

    world.goto("/today")
    expect(to_playwright(page, guide_entry.welcome_dialog)).to_be_visible()
    to_playwright(page, guide_entry.welcome_hide).click()
    # the page refreshes and the welcome returns without the starter lines
    expect(to_playwright(page, guide_entry.welcome_title)).to_be_visible()
    expect(to_playwright(page, guide_entry.welcome_hide)).to_have_count(0)
    page.wait_for_timeout(500)

    assert world.rows(PREF_SQL, ("starter_welcomed",)) == []
    assert world.scalar(PREF_SQL, ("show_starter",)) == "false"
    assert errors == []
