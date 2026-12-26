"""E2E: the guide journeys (#355, ADR-0192, ADR-0106).

J1 and J2: a new user created on the setup page walks the 15 v2 steps with real saves (Levi shown,
then hidden at Meet Levi). J3: an existing user on demo data starts from Preferences. J4: pause,
reload, resume from the help menu, stop with confirm, while a second user's guide state never moves.

J1 and J2 run on the scratch server of ``test_setup_page`` (migrated, no users, setup token); J3 and
J4 run on a scratch copy of ``data/demo.sqlite`` (its user predates the guide, so no welcome).
"""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, expect

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import apply_migrations
from budget_planner.services import guide as guide_svc, preferences as preferences_svc
from tests.auth_support import TEST_PASSWORD, seed_login_user
from tests.e2e import db_probe
from tests.e2e.conftest import _wait_until_ready
from tests.e2e.forms import wait_for_htmx
from tests.e2e.test_setup_page import ADMIN_EMAIL, TOKEN
from tests.e2e.ui_actions import choose_account, choose_category, fill_stable, quiesce, save_entry
from tests.ui_map import (
    accounts,
    auth,
    entries,
    goals,
    guide,
    guide_entry,
    plan_budget,
    plan_year,
    rd_shell,
    settings,
    starter,
)
from tests.ui_map.locator import role, to_playwright

pytestmark = pytest.mark.e2e
pytest_plugins = ["tests.e2e.test_setup_page"]  # empty_server, setup_page fixtures

ROOT = Path(__file__).resolve().parents[2]
DONE_STEPS = "SELECT step FROM guide_steps WHERE status = 'done' ORDER BY step"
ALL_STEPS_ORDER = [
    "account",
    "accounts_tour",
    "categories",
    "entry",
    "transfer",
    "pay",
    "anchor",
    "bill",
    "planned",
    "rules",
    "budget",
    "one_month",
    "ripple",
    "goal",
    "today",
]
ALL_STEPS = sorted(ALL_STEPS_ORDER)
WALK_SKIPS = ("transfer", "anchor")  # J1 skips them: their cards are rebuilt by #778
# The header badge's state on each card in the J1 walk, from the starter rules (domain/starter,
# starter_tuning), all events on one day: welcome 10 + nothing overdue 8 = 18 (sleepy, < 25);
# the account adds its setup milestone 10 + accounts in sync 8 = 36 (bubbly); the first category
# +10 = 46; the first entry +10 = 56 (still bubbly, < 58 as the J1 run measured it:
# the entry's check-in is not in the total yet). The transfer is skipped (no events), so
# `transfer` and `pay` still show bubbly on their cards; the pay rule's milestone +10 lifts
# it past 58 (rising) from `anchor` on. Every later milestone only adds; overflowing (>= 89)
# needs a live goal event (a saving week or a goal reached), and the walk makes neither, so
# it stays rising to the end.
BADGE_STATE = {
    "account": "sleepy",
    "accounts_tour": "bubbly",
    "categories": "bubbly",
    "entry": "bubbly",
    "transfer": "bubbly",
    "pay": "bubbly",
    "anchor": "rising",
    "bill": "rising",
    "planned": "rising",
    "rules": "rising",
    "budget": "rising",
    "one_month": "rising",
    "ripple": "rising",
    "goal": "rising",
    "today": "rising",
}
FED = {  # step -> the milestone the fed line names (None: no fed line on that step)
    "account": "Jar on the counter",
    "categories": "Own flavour",
    "pay": "On repeat",
    "budget": "Budget set",
    "entry": "First entry",
    "planned": "Planned ahead",
    "goal": "Something to rise for",
}


# --- fixtures for J3 and J4: the demo copy as the suite's server --------------------------------
def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture
def live_server(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    """Overrides the suite's server: a copy of the demo DB (an existing user) plus a second user."""
    db_path = tmp_path / "demo-copy.sqlite"
    shutil.copy(ROOT / "data" / "demo.sqlite", db_path)
    db_url = f"sqlite:///{db_path.as_posix()}"
    conn = get_connection(Settings(_env_file=None, database_url=db_url))
    try:
        apply_migrations(conn)  # 0024 gives the existing user a guide row, welcome seen
        seed_login_user(conn)
        seed_login_user(conn, user_id=2, email="second.user@example.test")
        preferences_svc.acknowledge_welcome(conn, 1)
        # migration 0024 seeds guide rows only for users that existed at migrate time: give user 2
        # a real run (two steps done, on the third) through the service the app uses
        guide_svc.start(
            conn,
            2,
            datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
            done_steps=("account", "accounts_tour"),
        )
    finally:
        conn.close()
    port = _free_port()
    env = os.environ.copy()
    env.update(
        BUDGET_DATABASE_URL=db_url,
        BUDGET_BIND_HOST="127.0.0.1",
        BUDGET_BIND_PORT=str(port),
        PYTHONUNBUFFERED="1",
        BUDGET_ENV="dev",
        BUDGET_COOKIE_SECRET="e2e-dev-cookie-secret-not-a-real-secret",  # noqa: S106  # pragma: allowlist secret
    )
    cmd = [sys.executable, "-m", "uvicorn", "budget_planner.web.app:app", "--host", "127.0.0.1"]
    cmd += ["--port", str(port), "--log-level", "warning"]
    proc = subprocess.Popen(  # noqa: S603  # fixed argv, no shell
        cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_until_ready(f"{base_url}/health", proc)
        yield base_url, db_path
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


# --- J1 / J2 helpers ----------------------------------------------------------------------------
def _on_step(page: Page, step: str, top: str, *, levi: bool) -> None:
    """The card is on ``step`` and its top line starts with ``top`` (``4 of 15``)."""
    card = to_playwright(page, guide.card)
    expect(card).to_have_attribute("data-guide-step", step)
    expect(to_playwright(page, guide.card_top_line)).to_have_attribute(
        "aria-label", re.compile(rf"^Guide, {re.escape(top)} ")
    )
    if levi:
        # the header jar is read from the starter, never set by the guide (#349 AC3)
        expect(to_playwright(page, starter.badge)).to_have_attribute(
            "aria-label", f"Levi is {BADGE_STATE[step]}. Open starter"
        )
    _card_is_sound(page)


PEEK_TOGGLE = role("button", re.compile(r"^Show (the step|all points)$")).inside(guide.card)


def _expand_peek(page: Page) -> None:
    """On a phone the collapsed peek hides the card's buttons: open it, as a user does (#787)."""
    size = page.viewport_size
    if size is None or size["width"] >= 768:
        return  # the toggle is a phone control
    toggle = to_playwright(page, PEEK_TOGGLE)
    try:  # the peek is drawn a frame after the swap; a step with no points has none
        toggle.wait_for(state="visible", timeout=3000)
    except PlaywrightTimeoutError:
        return
    if toggle.get_attribute("aria-expanded") == "false":
        toggle.click()  # its name turns to `Show one point`: the caller waits on its own button


def _next(page: Page, step: str) -> None:
    """Press `next` on a done card and wait for the card to leave ``step``."""
    _expand_peek(page)
    to_playwright(page, guide.next_action()).click()
    expect(to_playwright(page, guide.card)).not_to_have_attribute("data-guide-step", step)


def _done_card(page: Page, step: str, *, levi: bool) -> None:
    """The step ticked: fed line when Levi is shown, never a milestone toast (#798)."""
    fed = to_playwright(page, guide.fed_line)
    if levi and step in FED:
        expect(fed).to_contain_text(f"{FED[step]}")
        expect(fed).to_contain_text("Levi is fed")
    else:
        expect(fed).to_have_count(0)
    expect(to_playwright(page, starter.toast_milestones)).to_have_count(0)
    if not levi:
        _no_dough_word(page)


def _no_dough_word(page: Page) -> None:
    text = to_playwright(page, guide.card).inner_text().lower()
    assert "dough" not in text


def _goto(page: Page, base_url: str, route: str, step: str) -> None:
    """Arrive on ``step`` by the forward move that opened it: its page, no ``page.goto`` (#787)."""
    expect(page).to_have_url(re.compile(rf"^{re.escape(base_url + route)}$"))
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", step)
    wait_for_htmx(page)
    page.wait_for_load_state("networkidle")


def _rects_clear(page: Page) -> bool:
    """The active point's hole does not meet the card (the peek, collapsed, on a phone)."""
    n = page.evaluate(
        "() => Number(document.querySelector('[data-guide-slot][aria-current=\"true\"]')"
        "?.dataset.guideSlot ?? 0)"
    )
    if not n:
        return True  # a step with no numbered points draws no hole
    hole = to_playwright(page, guide.pin(n)).first.bounding_box()
    card = to_playwright(page, guide.card).bounding_box()
    if hole is None or card is None:
        return False
    return bool(
        hole["x"] + hole["width"] <= card["x"]
        or card["x"] + card["width"] <= hole["x"]
        or hole["y"] + hole["height"] <= card["y"]
        or card["y"] + card["height"] <= hole["y"]
    )


def _card_is_sound(page: Page) -> None:
    """No `take me back` on the card; the active pin's ring is clear of the card."""
    expect(to_playwright(page, guide.card)).not_to_contain_text(re.compile("take me back", re.I))
    for _ in range(40):  # the card and the page scroll settle: a bounded wait, not a sleep-and-hope
        if _rects_clear(page):
            return
        page.wait_for_timeout(200)
    assert _rects_clear(page), "the active pin's ring meets the guide card"


def _pick_category(page: Page, category: str) -> None:
    """A recent radio when the dialog offers one (it is then already the pick), else the search."""
    recent = to_playwright(page, entries.category_radio(category))
    if recent.count():
        # the visible chip label (get_by_label resolves to the hidden native radio)
        # (the first text match is the label, its chip span follows)
        chip = to_playwright(page, entries.category_group).get_by_text(category, exact=True).first
        expect(chip).to_be_visible()
        chip.click()  # the chip label the user clicks
        quiesce(page)  # the hero follows the category; settle before the radio is read
        expect(recent).to_be_checked()
        return
    choose_category(page, category)


def _entry(page: Page, tab: str, category: str, amount: str, note: str) -> None:
    size = page.viewport_size
    phone = size is not None and size["width"] < 768  # the header link is desktop-only
    to_playwright(page, rd_shell.tabbar_new_entry if phone else rd_shell.new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    if tab != "happened":
        tab_link = to_playwright(page, getattr(entries, f"tab_{tab}"))
        tab_link.click()
        expect(tab_link).to_have_attribute("aria-current", "page")
        quiesce(page)  # the tab swap re-renders the dialog; settle before the picker is used
    _pick_category(page, category)
    choose_account(page, "mBank Checking")
    fill_stable(to_playwright(page, entries.hero_amount), amount)
    fill_stable(to_playwright(page, entries.field_note.inside(entries.dialog)), note)
    save_entry(page, tab)
    expect(to_playwright(page, entries.dialog)).to_have_count(0)


def _new_category(page: Page, name: str, *, income: bool) -> None:
    to_playwright(page, settings.new_category).click()
    expect(to_playwright(page, settings.category_form)).to_be_visible()
    to_playwright(page, settings.form_name).fill(name)
    if income:
        # the visible segmented label (get_by_label resolves to the hidden native radio)
        to_playwright(page, settings.category_form).get_by_text("\u2191 income", exact=True).click()
        expect(to_playwright(page, settings.form_income)).to_be_checked()
    to_playwright(page, settings.create_category).click()
    expect(to_playwright(page, settings.category_form)).to_have_count(0)


def _skip(page: Page, base_url: str, route: str, step: str, top: str, *, levi: bool) -> None:
    """A step whose own card is rebuilt later (#778): the walk skips it from its page."""
    _goto(page, base_url, route, step)
    _on_step(page, step, top, levi=levi)
    _expand_peek(page)
    to_playwright(page, guide.card_action("skip")).click()
    expect(to_playwright(page, guide.card)).not_to_have_attribute("data-guide-step", step)


def _walk(page: Page, base_url: str, db_path: Path, *, levi: bool) -> None:
    """The 15 v2 steps with the canvas scenario data, from the welcome to the summary."""
    # the viewport is the caller's (J1 runs at 1440 and 375, #787)
    # the one welcome (#781); start opens step 1's page
    to_playwright(page, guide.welcome).wait_for(state="visible")
    to_playwright(page, guide_entry.start_button).click()
    page.wait_for_url(re.compile(r"/accounts"))
    wait_for_htmx(page)

    _goto(page, base_url, "/accounts", "account")  # 1 account
    _on_step(page, "account", "1 of 15", levi=levi)
    to_playwright(page, accounts.new_account_cta).click()
    expect(to_playwright(page, accounts.new_dialog)).to_be_visible()
    to_playwright(page, accounts.form_name).fill("mBank Checking")
    to_playwright(page, accounts.form_currency).fill("PLN")
    to_playwright(page, accounts.form_opening_balance).fill("4200.00")
    to_playwright(page, accounts.create_account).click()
    expect(to_playwright(page, accounts.new_dialog)).to_have_count(0)
    _done_card(page, "account", levi=levi)
    assert db_probe.rows(db_path, "SELECT name, opening_balance FROM accounts") == [
        ("mBank Checking", 420000)
    ]
    _next(page, "account")
    _on_step(page, "accounts_tour", "2 of 15", levi=levi)  # 2 accounts tour
    _next(page, "accounts_tour")

    _goto(page, base_url, "/settings?tab=categories", "categories")  # 3 categories
    _on_step(page, "categories", "3 of 15", levi=levi)
    _new_category(page, "Groceries", income=False)
    _new_category(page, "Salary", income=True)  # v2 ticks with one of each direction
    _done_card(page, "categories", levi=levi)
    _new_category(page, "Rent", income=False)  # the third one may raise a milestone toast
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM categories WHERE is_system = 0") == 3
    _next(page, "categories")

    _goto(page, base_url, "/ledger", "entry")  # 4 entry
    _on_step(page, "entry", "4 of 15", levi=levi)
    _entry(page, "happened", "Groceries", "86.40", "Biedronka")
    _done_card(page, "entry", levi=levi)
    _next(page, "entry")

    _skip(page, base_url, "/ledger", "transfer", "5 of 15", levi=levi)  # 5 transfer
    _walk_coming(page, base_url, db_path, levi=levi)


def _walk_coming(page: Page, base_url: str, db_path: Path, *, levi: bool) -> None:
    """Chapter 4, what's coming: steps 6 to 9."""
    _goto(page, base_url, "/ledger?view=upcoming", "pay")  # 6 pay
    _on_step(page, "pay", "6 of 15", levi=levi)
    _entry(page, "repeats", "Salary", "8500.00", "Salary")
    _done_card(page, "pay", levi=levi)
    _next(page, "pay")

    _skip(page, base_url, "/ledger?view=upcoming", "anchor", "7 of 15", levi=levi)  # 7 anchor

    _goto(page, base_url, "/ledger?view=upcoming", "bill")  # 8 bill
    _on_step(page, "bill", "8 of 15", levi=levi)
    _entry(page, "repeats", "Rent", "2400.00", "Rent")
    _done_card(page, "bill", levi=levi)
    _next(page, "bill")

    _goto(page, base_url, "/ledger?view=upcoming", "planned")  # 9 planned
    _on_step(page, "planned", "9 of 15", levi=levi)
    _entry(page, "planned", "Groceries", "180.00", "Birthday dinner")
    _done_card(page, "planned", levi=levi)
    _next(page, "planned")

    _walk_plan(page, base_url, db_path, levi=levi)


def _walk_plan(page: Page, base_url: str, db_path: Path, *, levi: bool) -> None:
    """Chapter 5, plan the period: steps 10 to 13."""
    _goto(page, base_url, "/plan/rules", "rules")  # 10 rules tour
    _on_step(page, "rules", "10 of 15", levi=levi)
    _next(page, "rules")

    _goto(page, base_url, "/plan?tab=budget", "budget")  # 11 budget
    _on_step(page, "budget", "11 of 15", levi=levi)
    to_playwright(page, plan_budget.set_budget_button("Groceries")).click()  # the list is open
    dialog = plan_year.set_dialog("Groceries")
    expect(to_playwright(page, dialog)).to_be_visible()
    to_playwright(page, plan_year.amount(dialog)).fill("1200.00")
    with page.expect_response(
        lambda r: "/budget/rules/" in r.url and r.request.method == "POST"
    ) as resp:
        to_playwright(page, plan_year.save(dialog)).click()
    assert resp.value.ok
    _expand_peek(page)  # the closed peek hides the fed line (guide.css)
    expect(to_playwright(page, guide.fed_line if levi else guide.card)).to_be_visible()
    _done_card(page, "budget", levi=levi)
    _next(page, "budget")

    _goto(page, base_url, "/plan?tab=budget", "one_month")  # 12 one month tour
    _on_step(page, "one_month", "12 of 15", levi=levi)
    _next(page, "one_month")

    _goto(page, base_url, "/plan?tab=forecast", "ripple")  # 13 ripple: opening the forecast ticks
    _on_step(page, "ripple", "13 of 15", levi=levi)
    _expand_peek(page)  # a phone's collapsed peek hides the buttons
    expect(to_playwright(page, guide.next_action())).to_be_visible()
    _done_card(page, "ripple", levi=levi)  # no fed line on a step without one
    _next(page, "ripple")

    _walk_last(page, base_url, db_path, levi=levi)


def _walk_last(page: Page, base_url: str, db_path: Path, *, levi: bool) -> None:
    """Chapter 6, goals and your day: steps 14 and 15, then the end state."""
    _goto(page, base_url, "/plan?tab=goals", "goal")  # 14 goal
    _on_step(page, "goal", "14 of 15", levi=levi)
    to_playwright(page, goals.new_goal).click()
    expect(to_playwright(page, goals.new_dialog)).to_be_visible()
    to_playwright(page, goals.name).fill("Emergency fund")
    to_playwright(page, goals.target).fill("5000.00")
    to_playwright(page, goals.create_goal).click()
    expect(to_playwright(page, goals.new_dialog)).to_be_hidden()
    _done_card(page, "goal", levi=levi)
    _next(page, "goal")

    _goto(page, base_url, "/today", "today")  # 15 today, then the summary
    _on_step(page, "today", "15 of 15", levi=levi)
    _expand_peek(page)
    to_playwright(page, guide.card_action("finish")).click()
    expect(
        to_playwright(page, role("heading", "You're set up.").inside(guide.card))
    ).to_be_visible()
    expect(to_playwright(page, guide.fed_line)).to_have_count(0)  # the summary has no fed line
    expect(to_playwright(page, starter.toast_milestones)).to_have_count(0)
    if not levi:
        _no_dough_word(page)

    assert db_probe.rows(
        db_path,
        "SELECT g.status FROM guide_state g JOIN users u ON u.id = g.user_id WHERE u.is_admin = 1",
    ) == [("finished",)]
    assert db_probe.rows(db_path, DONE_STEPS) == [(k,) for k in ALL_STEPS if k not in WALK_SKIPS]
    assert db_probe.rows(
        db_path, "SELECT step FROM guide_steps WHERE status = 'skipped' ORDER BY step"
    ) == [("anchor",), ("transfer",)]
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM accounts") == 1
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM categories WHERE is_system = 0") == 3
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM recurring_rules") == 2
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM transactions") == 1
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM planned_transactions") == 1
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM goals") == 1


def _create_admin(page: Page, base_url: str) -> None:
    browser = page.context.browser
    if browser is not None and browser.browser_type.name == "webkit":
        # Same cause as test_setup_page's WebKit xfail (conftest BROWSER_XFAILS): the setup
        # server runs outside env=dev, its Secure __Host- CSRF cookie is not stored over plain
        # http, so the setup POST never reaches /today.
        pytest.xfail("webkit: Secure __Host- CSRF cookie is not stored by WebKit over plain http")
    page.goto(f"{base_url}/setup?token={TOKEN}")
    to_playwright(page, auth.setup_heading).wait_for(state="visible")
    to_playwright(page, auth.setup_name).fill("First Admin")
    to_playwright(page, auth.setup_email).fill(ADMIN_EMAIL)
    to_playwright(page, auth.setup_password).fill(TEST_PASSWORD)
    to_playwright(page, auth.setup_confirm).fill(TEST_PASSWORD)
    to_playwright(page, auth.setup_create).click()
    page.wait_for_url(f"{base_url}/today")


def _db_path(empty_server_url: str, tmp_path: Path) -> Path:
    return tmp_path / "setup.sqlite"


@pytest.mark.parametrize("width", [1440, 375], ids=["desktop-1440", "phone-375"])
def test_j1_new_user_with_levi_walks_the_fifteen_steps(
    empty_server: str, setup_page: Page, tmp_path: Path, width: int
) -> None:
    page = setup_page
    page.set_viewport_size({"width": width, "height": 900 if width > 600 else 800})
    _create_admin(page, empty_server)
    _walk(page, empty_server, _db_path(empty_server, tmp_path), levi=True)


def test_j2_new_user_with_levi_hidden_sees_no_fed_line_or_dough_word(
    empty_server: str, setup_page: Page, tmp_path: Path
) -> None:
    page = setup_page
    _create_admin(page, empty_server)
    to_playwright(page, guide_entry.welcome_hide).click()  # the one welcome: hide Levi
    to_playwright(page, guide_entry.welcome_title).wait_for(state="visible")  # plain variant
    _walk(page, empty_server, _db_path(empty_server, tmp_path), levi=False)


# --- J3 / J4 --------------------------------------------------------------------------------------
def _second_user(db_path: Path) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    return (
        db_probe.rows(db_path, "SELECT * FROM guide_state WHERE user_id = 2"),
        db_probe.rows(db_path, "SELECT * FROM guide_steps WHERE user_id = 2"),
    )


def test_j3_existing_user_has_no_welcome_and_starts_on_the_first_open_step(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    page.wait_for_load_state("networkidle")
    expect(to_playwright(page, guide.welcome)).to_have_count(0)
    expect(to_playwright(page, guide.notice)).to_have_count(0)
    assert (
        db_probe.scalar(
            db_path, "SELECT welcome_seen_at IS NOT NULL FROM guide_state WHERE user_id = 1"
        )
        == 1
    )

    page.goto(f"{base_url}/settings?tab=prefs")
    wait_for_htmx(page)
    to_playwright(page, settings.guide_start).click()
    expect(to_playwright(page, guide.card)).to_be_visible()
    done = [
        r[0]
        for r in db_probe.rows(
            db_path,
            "SELECT step FROM guide_steps WHERE user_id = 1 AND status = 'done' ORDER BY step",
        )
    ]
    assert "account" in done
    assert "categories" in done
    assert "make_it_yours" not in done
    first_open = next(k for k in ALL_STEPS_ORDER if k not in done)
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", first_open)
    assert db_probe.scalar(db_path, "SELECT current_step FROM guide_state WHERE user_id = 1") == (
        first_open
    )
    # start over followed the 303 to the step's page; the preferences card ticks the done steps
    page.goto(f"{base_url}/settings?tab=prefs")
    expect(to_playwright(page, settings.guide_section)).to_contain_text(
        f"{len(done)} of {len(ALL_STEPS)} steps done"
    )


def test_j4_pause_reload_resume_stop_leaves_a_second_user_alone(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    before = _second_user(db_path)
    assert db_probe.rows(
        db_path, "SELECT status, current_step, scope FROM guide_state WHERE user_id = 2"
    ) == [("in_progress", "categories", "all")]
    assert db_probe.rows(
        db_path, "SELECT step, status FROM guide_steps WHERE user_id = 2 ORDER BY step"
    ) == [("account", "done"), ("accounts_tour", "done")]
    assert before[0] != [] and before[1] != []
    assert page.request.post(f"{base_url}/guide/start", form={"scope": "all"}).ok
    opened = str(db_probe.scalar(db_path, "SELECT current_step FROM guide_state WHERE user_id = 1"))
    assert opened == "accounts_tour"  # v2: the demo user's account ticks step 1
    for _ in range(3):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    step = str(db_probe.scalar(db_path, "SELECT current_step FROM guide_state WHERE user_id = 1"))
    assert step == ALL_STEPS_ORDER[4]  # three skips from step 2: step 5, transfer
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", step)
    expect(to_playwright(page, guide.card_top_line)).to_have_attribute(
        "aria-label", re.compile(r"^Guide, 5 of 15 ")
    )

    to_playwright(page, guide.card_action("pause")).click()
    expect(to_playwright(page, guide.card)).to_have_count(0)
    assert db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1") == "paused"
    page.reload()
    wait_for_htmx(page)
    expect(to_playwright(page, guide.card)).to_have_count(0)
    expect(to_playwright(page, guide.notice)).to_be_visible()
    assert _second_user(db_path) == before

    to_playwright(page, rd_shell.help_button).click()
    resume = to_playwright(page, rd_shell.help_menu_resume_guide)
    expect(resume).to_have_text("resume the guide \u00b7 step 5 of 15")
    resume.click()
    expect(to_playwright(page, guide.card)).to_have_attribute("data-guide-step", step)
    assert (
        db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1")
        == "in_progress"
    )
    assert _second_user(db_path) == before

    to_playwright(page, guide.card_action("pause")).click()
    expect(to_playwright(page, guide.card)).to_have_count(0)
    page.goto(f"{base_url}/today")  # the paused notice sits on Today
    wait_for_htmx(page)
    to_playwright(page, guide_entry.notice_stop).click()
    expect(to_playwright(page, guide_entry.stop_title)).to_be_visible()
    to_playwright(page, guide_entry.keep_it).click()
    expect(to_playwright(page, guide_entry.stop_dialog)).to_be_hidden()
    page.reload()
    wait_for_htmx(page)
    assert db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1") == "paused"
    to_playwright(page, guide_entry.notice_stop).click()
    to_playwright(page, guide_entry.stop_it).click()
    # the stop is an htmx post that redirects to Today: wait for both before the DB read (#787)
    expect(to_playwright(page, guide_entry.stop_dialog)).to_be_hidden()
    expect(page).to_have_url(re.compile(r"/today$"))
    page.wait_for_load_state("networkidle")
    expect(to_playwright(page, guide.card)).to_have_count(0)
    assert (
        db_probe.scalar(db_path, "SELECT status FROM guide_state WHERE user_id = 1") == "dismissed"
    )
    assert _second_user(db_path) == before
