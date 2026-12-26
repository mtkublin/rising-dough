"""E2E: the guide card on every page (#338, ADR-0192).

The ``page`` fixture serves every HTML response with the prod CSP (Caddyfile.tpl) and fails the
test on any CSP violation, so "0 violations on /today with the card shown" is the fixture plus a
card on screen.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from budget_planner.web.guide_copy import STEP_COPY
from tests.e2e import db_probe, server_clock
from tests.e2e.ui_actions import fill_stable, open_new_entry, quiesce, save_entry
from tests.ui_map import entries, guide as guide_ui, rd_shell
from tests.ui_map.locator import by_id, focus_inside, role, to_playwright

pytestmark = pytest.mark.e2e

CARD = by_id("guide-card")
ASIDE = role("complementary", "Guide").inside(CARD)
PAUSE = role("button", "pause").inside(CARD)
CANCELLED = "Closed without saving."  # the step's own line (v2, #775)
FIRST_STEP = "account"  # v2 step 1
PILL = role("button", re.compile(r"^Resume the guide"))
PHONE_MAX = 768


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
    expect(aside).not_to_have_attribute("aria-live", "polite")  # the card is not live (#763)
    expect(aside).to_contain_text("continue: Accounts")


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
    expect(to_playwright(page, guide_ui.pill_text)).to_have_text(
        "guide \N{MIDDLE DOT} 3 of 15 \N{MIDDLE DOT} resume"
    )
    expect(pill).to_be_focused()  # pause moves focus to the pill (spec D10)
    if size[0] < PHONE_MAX:  # the pill rides above the tab bar, never on a tab
        tabbar = to_playwright(page, rd_shell.nav_phone).bounding_box()
        box = pill.bounding_box()
        assert tabbar is not None and box is not None
        assert box["y"] + box["height"] <= tabbar["y"]
    assert _status(db_path) == "paused"
    page.reload()  # a plain page load while paused never takes focus
    expect(to_playwright(page, PILL)).not_to_be_focused()
    pill = to_playwright(page, PILL)
    pill.click()
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    title = to_playwright(page, by_id("guide-card-title"))
    # the phone peek hides the title: focus is then on the card's toggle, still inside the card
    expect(focus_inside(page, ASIDE)).to_have_count(1)
    if size[0] >= PHONE_MAX:
        expect(title).to_be_focused()
    # pause again, then resume from Today: the card follows and its title takes focus
    to_playwright(page, PAUSE).click()
    expect(to_playwright(page, PILL)).to_be_visible()  # the POST landed (WebKit aborts it on goto)
    assert _status(db_path) == "paused"
    page.goto(f"{base_url}/today")
    to_playwright(page, PILL).click()
    page.wait_for_url(re.compile(r"/settings\?tab=categories"))
    expect(focus_inside(page, ASIDE)).to_have_count(1)
    if size[0] >= PHONE_MAX:
        expect(title).to_be_focused()
    assert _status(db_path) == "in_progress"


@pytest.mark.parametrize("size", [(1440, 900), (375, 800)], ids=["desktop", "phone"])
@pytest.mark.parametrize("key", ["click", "Enter"])
def test_resume_on_the_steps_own_page_always_focuses_the_card(
    page: Page, live_server: tuple[str, Path], size: tuple[int, int], key: str
) -> None:
    """#777: the focus does not depend on which card swap lands first (5 rounds, never <body>)."""
    base_url, _ = live_server
    page.set_viewport_size({"width": size[0], "height": size[1]})
    _start(base_url, page)
    for _ in range(2):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/settings?tab=categories")
    title = to_playwright(page, by_id("guide-card-title"))
    for _ in range(5):
        to_playwright(page, PAUSE).click()
        pill = to_playwright(page, PILL)
        expect(pill).to_be_focused()
        if key == "click":
            pill.click()
        else:
            page.keyboard.press("Enter")
        expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
        expect(focus_inside(page, ASIDE)).to_have_count(1)
        if size[0] >= PHONE_MAX:
            expect(title).to_be_focused()


def test_next_follows_the_user_to_the_next_page_and_resume_goes_back_to_the_step(
    page: Page, live_server: tuple[str, Path]
) -> None:
    base_url, db_path = live_server
    _start(base_url, page)
    assert page.request.post(f"{base_url}/guide/skip").ok  # account: on to the accounts tour
    page.goto(f"{base_url}/accounts")
    expect(to_playwright(page, guide_ui.where)).to_have_text("now on Accounts")
    to_playwright(page, guide_ui.card_action("next: Categories")).click()
    page.wait_for_url(re.compile(r"/settings\?tab=categories"))
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    expect(to_playwright(page, guide_ui.where)).to_have_text("now on Categories")
    # wander off: the card offers `continue`, never `take me back`
    page.goto(f"{base_url}/today")
    expect(to_playwright(page, guide_ui.card_link("continue: Categories"))).to_be_visible()
    # pause, then resume from the pill on another page: the card follows to the step's page
    to_playwright(page, PAUSE).click()
    to_playwright(page, PILL).click()
    page.wait_for_url(re.compile(r"/settings\?tab=categories"))
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "categories")
    assert _status(db_path) == "in_progress"


def test_ring_marks_the_named_control(page: Page, live_server: tuple[str, Path]) -> None:
    base_url, _ = live_server
    _start(base_url, page)
    # the pay step without an income category is the prerequisite card: seed one first
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Salary", "direction": "income"}
    ).ok
    for _ in range(5):  # account, accounts_tour, categories, entry, transfer: on to the pay step
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.goto(f"{base_url}/ledger?view=upcoming")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "pay")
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


SETTLED = (
    "Promise.all(document.querySelector('dialog[open]').getAnimations().map((a) => a.finished))"
)

# the box of the card and of the dialog, and what answers at the card's centre
# (a backdrop or a dim on top would)
DIALOG_GEOMETRY = """
() => {
  const aside = document.querySelector('.rd-guide-card');
  const card = aside.getBoundingClientRect();
  const dialog = document.querySelector('dialog[open]');
  const field = dialog.querySelector('input:not([type=hidden])').getBoundingClientRect();
  const hit = document.elementFromPoint(card.left + card.width / 2, card.top + card.height / 2);
  const meets = (a, b) =>
    a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
  return {
    cardOnTop: Boolean(hit?.closest('.rd-guide-card')),
    overDialog: meets(card, dialog.getBoundingClientRect()),
    overField: meets(card, field),
    opacity: getComputedStyle(aside).opacity,
    ringed: document.querySelector('.rd-guide-ring')?.dataset.guideTarget ?? null,
  };
}
"""


@pytest.mark.parametrize(
    ("width", "height", "beside"), [(1440, 900, True), (1024, 800, False), (375, 800, False)]
)
def test_the_step_card_stays_usable_while_its_dialog_is_open(
    page: Page, live_server: tuple[str, Path], width: int, height: int, beside: bool
) -> None:
    base_url, _ = live_server
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Salary", "direction": "income"}
    ).ok
    _start(base_url, page)
    for _ in range(4):  # on to the pay step: its dialog rings `repeats`
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}/ledger?view=upcoming")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "pay")
    page.wait_for_load_state("networkidle")
    if width < PHONE_MAX:  # the phone has the tab bar's + in place of the header link
        to_playwright(page, rd_shell.tabbar_new_entry).click()
        expect(to_playwright(page, entries.dialog)).to_be_visible()
    else:
        open_new_entry(page)
    page.wait_for_function("document.body.dataset.guideDialog === 'open'")
    page.evaluate(SETTLED)  # the phone sheet slides in: measure it at rest
    expect(to_playwright(page, ASIDE)).to_be_visible()
    geometry = page.evaluate(DIALOG_GEOMETRY)
    assert geometry["cardOnTop"] is True  # the card answers at its centre: no backdrop over it
    assert geometry["opacity"] == "1"
    assert geometry["overField"] is False
    assert geometry["ringed"] == "kind-repeats"  # the dialog's asked-for tab is still ringed
    if beside:
        assert geometry["overDialog"] is False
    to_playwright(page, PAUSE).focus()  # focusable while the dialog is open
    assert page.evaluate("document.activeElement?.hasAttribute('data-guide-pause')") is True
    page.keyboard.press("Escape")  # the card goes back to the page, with the cancelled line
    page.wait_for_function("document.body.dataset.guideDialog === undefined")
    expect(to_playwright(page, ASIDE)).to_be_visible()
    assert page.evaluate(
        "document.getElementById('guide-root').contains(document.querySelector('[data-guide-card]'))"
    )
    expect(page.get_by_text(CANCELLED)).to_be_visible()


# an element answers at its own centre (nothing, a card or a backdrop, sits over it)
HITS = """el => {
  const r = el.getBoundingClientRect();
  const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return top === el || el.contains(top);
}"""


def _toggle_the_peek(page: Page, aside: Locator, step: str, width: int) -> None:
    """The adopted peek opens by pointer and keyboard through its ⌃ button (#780)."""
    # keyboard users reach the peek's ⌃ button: Enter opens it, Enter again closes it
    toggle = to_playwright(page, role("button", "Show the step", exact=True).inside(ASIDE))
    if (
        width == 375
    ):  # a real pointer click on the button opens the peek and does not pause the guide
        spot = toggle.bounding_box()
        assert spot is not None
        page.mouse.click(spot["x"] + spot["width"] / 2, spot["y"] + spot["height"] / 2)
        expect(aside).to_have_attribute("data-guide-peek", "open")
        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(
            to_playwright(page, role("button", "pause", exact=True).inside(ASIDE))
        ).to_be_visible()
        assert aside.evaluate("el => el.closest('dialog') !== null") is True
        page.keyboard.press("Enter")  # the button keeps focus: Enter closes it again
        expect(aside).to_have_attribute("data-guide-peek", "closed")
    toggle.focus()
    expect(toggle).to_be_focused()
    title = to_playwright(page, role("heading", STEP_COPY[step].title, exact=True).inside(ASIDE))
    expect(title).to_be_hidden()
    page.keyboard.press("Enter")
    expect(aside).to_have_attribute("data-guide-peek", "open")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(title).to_be_visible()
    page.keyboard.press("Enter")
    expect(aside).to_have_attribute("data-guide-peek", "closed")
    expect(toggle).to_have_attribute("aria-expanded", "false")


@pytest.mark.parametrize(("width", "height"), [(1024, 800), (375, 800)])
@pytest.mark.parametrize(
    ("step", "skips", "path"), [("entry", 2, "/ledger"), ("pay", 4, "/ledger?view=upcoming")]
)
def test_the_adopted_card_never_covers_the_dialogs_controls_below_1200(
    page: Page,
    live_server: tuple[str, Path],
    *,
    width: int,
    height: int,
    step: str,
    skips: int,
    path: str,
) -> None:
    """#780: below 1200 px the card is a one-row peek with the step's line; controls stay clear."""
    base_url, _ = live_server
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Salary", "direction": "income"}
    ).ok
    _start(base_url, page)
    for _ in range(skips):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}{path}")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", step)
    page.wait_for_load_state("networkidle")
    if width < PHONE_MAX:
        to_playwright(page, rd_shell.tabbar_new_entry).click()
        expect(to_playwright(page, entries.dialog)).to_be_visible()
    else:
        open_new_entry(page)
    page.wait_for_function("document.body.dataset.guideDialog === 'open'")
    page.evaluate(SETTLED)  # the phone sheet slides in: measure it at rest
    aside = to_playwright(page, ASIDE)
    expect(aside).to_have_attribute("data-guide-peek", "closed")
    tour = to_playwright(page, role("link", "tour", exact=True).inside(entries.dialog))
    expect(tour).to_have_count(1)
    close = to_playwright(page, role("button", "Close", exact=True).inside(entries.dialog))
    tabs = [entries.tab_happened, entries.tab_planned, entries.tab_repeats]
    for control in (close, tour, *(to_playwright(page, t) for t in tabs)):
        assert control.evaluate(HITS) is True
    line = STEP_COPY[step].dialog
    assert (
        aside.evaluate("el => el.innerText").count(line) == 1
    )  # the peek row shows the step's line
    box = aside.bounding_box()
    assert box is not None
    assert box["y"] + box["height"] >= height - 16  # docked to the viewport bottom
    save = to_playwright(page, entries.save)
    save.scroll_into_view_if_needed()
    page.evaluate("document.querySelector('dialog[open]').scrollTo(0, 1e6)")
    assert save.evaluate(HITS) is True
    _toggle_the_peek(page, aside, step, width)
    page.keyboard.press("Escape")
    page.wait_for_function("document.body.dataset.guideDialog === undefined")
    expect(to_playwright(page, ASIDE)).to_be_visible()


def test_the_phone_peek_clears_save_on_the_planned_step_with_the_recent_chips(
    page: Page, live_server: tuple[str, Path]
) -> None:
    """#780 audit F1/F2: with the chip row Save scrolls clear of the peek, and a save works."""
    base_url, db_path = live_server
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    assert page.request.post(
        f"{base_url}/categories", form={"name": "Salary", "direction": "income"}
    ).ok
    account = db_probe.scalar(db_path, "SELECT id FROM accounts WHERE name = 'Checking'")
    category = db_probe.scalar(db_path, "SELECT id FROM categories WHERE name = 'Salary'")
    assert page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": server_clock.today().isoformat(),
            "category_id": str(category),
            "account_id": str(account),
            "amount": "10.00",
            "description": "seed",
        },
    ).ok  # a used category: the dialog offers it as a recent chip
    _start(base_url, page)
    for _ in range(4):
        assert page.request.post(f"{base_url}/guide/skip").ok
    page.set_viewport_size({"width": 375, "height": 800})
    page.goto(f"{base_url}/ledger?view=upcoming")
    expect(to_playwright(page, ASIDE)).to_have_attribute("data-guide-step", "pay")
    page.wait_for_load_state("networkidle")
    to_playwright(page, rd_shell.tabbar_new_entry).click()
    expect(to_playwright(page, entries.dialog)).to_be_visible()
    page.wait_for_function("document.body.dataset.guideDialog === 'open'")
    page.evaluate(SETTLED)
    chip = to_playwright(page, entries.category_radio("Salary"))
    expect(chip).to_have_count(1)  # the recent chip row is showing
    save = to_playwright(page, entries.save)
    # focus and scroll-into-view stop at the sheet's scroll padding, not at the viewport edge
    save.evaluate("el => el.scrollIntoView({ block: 'end', behavior: 'instant' })")
    assert save.evaluate(HITS) is True
    peek = to_playwright(page, ASIDE).bounding_box()
    box = save.bounding_box()
    assert peek is not None
    assert box is not None
    assert box["y"] + box["height"] <= peek["y"]  # Save ends above the peek's top
    # F2: a save at 375 returns the card to the page
    to_playwright(page, entries.category_group).get_by_text("Salary", exact=True).first.click()
    quiesce(page)
    fill_stable(to_playwright(page, entries.hero_amount), "12.00")
    tab = (
        "planned"
        if to_playwright(page, entries.tab_planned).get_attribute("aria-current")
        else "happened"
    )
    save_entry(page, tab)
    page.wait_for_function("document.body.dataset.guideDialog === undefined")
    expect(to_playwright(page, entries.dialog)).to_have_count(0)
    assert page.evaluate(
        "document.getElementById('guide-root').contains(document.querySelector('[data-guide-card]'))"
    )
