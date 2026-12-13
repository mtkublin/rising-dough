"""Shared toast (T-MT89, spec starter-followups-3.8.1): icon cell, 44 px action, focus return.

The milestone toast carries the Levi badge art in a 44 px cell; other toasts do not. The action is
44 px tall at every width, a long multi-milestone toast keeps all its text inside the box, and the
drawer opened from the toast hands focus back to the header badge when it closes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.forms import wait_for_htmx
from tests.e2e.test_starter_toast import _BALANCED, _launch_levi, _reconcile
from tests.ui_map import shell, starter
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_ICON = "<span class='rd-starter rd-starter--badge' data-state='dormant'></span>"
_LONG = " ".join(
    [
        "Jar on the counter. First account, Levi's fed.",
        "Balanced. First reconciliation, Levi's fed.",
        "Nothing to log. First no-spend check-in, Levi's fed.",
    ]
)

_FIRE = """(detail) => document.dispatchEvent(new CustomEvent('toast', { detail }))"""
_BOXES = """() => {
  const toast = document.querySelector('#toast-root [role="status"]');
  const text = toast.querySelector(':scope > span:not([aria-hidden])');
  const action = toast.querySelector('a');
  const box = (el) => el.getBoundingClientRect().toJSON();
  const cell = toast.querySelector(':scope > [aria-hidden] svg') !== null;
  return { toast: box(toast), text: box(text), action: box(action), cell };
}"""


def test_milestone_toast_has_the_levi_icon_cell_and_a_44px_action(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    account_id = _launch_levi(page, base_url, db_path)
    page.goto(f"{base_url}/accounts")
    wait_for_htmx(page)
    _reconcile(page, account_id, "70.00")
    toast = to_playwright(page, shell.toast_root).get_by_role("status")
    expect(toast).to_contain_text(_BALANCED)
    cell = page.evaluate(_BOXES)
    assert cell["cell"] is True
    link = to_playwright(page, starter.toast_milestones)
    assert link.bounding_box()["height"] == pytest.approx(44, abs=0.1)


@pytest.mark.parametrize("width", [375, 1440])
def test_action_is_44px_and_a_plain_toast_has_no_icon(
    live_server: tuple[str, Path], page: Page, width: int
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": width, "height": 812})
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    page.evaluate(
        _FIRE,
        {"variant": "info", "message": "Saved", "action_url": "/starter", "action_label": "view"},
    )
    toast = to_playwright(page, shell.toast_root).get_by_role("status")
    expect(toast).to_have_count(1)
    assert page.evaluate(_BOXES)["cell"] is False
    assert toast.get_by_role("link", name="view").bounding_box()["height"] == pytest.approx(
        44, abs=0.1
    )


def test_multi_milestone_toast_at_375_keeps_its_text_inside_the_box(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    page.evaluate(
        _FIRE,
        {
            "variant": "success",
            "message": _LONG,
            "action_url": "/starter",
            "action_label": "milestones",
            "icon_html": _ICON,
        },
    )
    expect(to_playwright(page, shell.toast_root).get_by_role("status")).to_have_count(1)
    boxes = page.evaluate(_BOXES)
    toast, text = boxes["toast"], boxes["text"]
    assert toast["x"] >= 0 and toast["x"] + toast["width"] <= 375
    assert text["x"] >= toast["x"] and text["x"] + text["width"] <= toast["x"] + toast["width"]
    assert text["y"] >= toast["y"] and text["y"] + text["height"] <= toast["y"] + toast["height"]
    # the text box corners clear the toast's 28 px (radius-lg) rounded corners: no letter is cut
    corner = 28
    assert text["x"] - toast["x"] >= corner  # icon cell sits before the text
    # the action sits on the row below, so the text only clears the corner curve at the end
    assert toast["x"] + toast["width"] - (text["x"] + text["width"]) >= 20
    assert text["height"] > 80  # the long copy wraps; nothing is line-clamped away
    assert boxes["action"]["y"] >= text["y"] + text["height"]  # the action drops below it
    page.wait_for_timeout(100)
    shown = page.evaluate(
        "() => document.querySelector('#toast-root [role=status] > .rd-toast__text').textContent"
    )
    assert shown == _LONG


_SERVER_TEXT = "Jar on the counter. First account, Levi's fed. +2 more"

# the feedback "sent" toast (feedback.js sentToast): a bare span, no .rd-toast__text
_SENT = """() => {
  const toast = document.createElement('div');
  toast.className = 'rd-toast rd-toast--action';
  toast.setAttribute('role', 'status');
  const text = document.createElement('span');
  text.textContent = 'Thanks, your report is on its way';
  const view = document.createElement('a');
  view.className = 'rd-toast__action';
  view.href = '/feedback';
  view.textContent = 'view';
  toast.append(text, view);
  document.getElementById('toast-root').append(toast);
  const box = (el) => el.getBoundingClientRect().toJSON();
  return { toast: box(toast), text: box(text), action: box(view) };
}"""


def test_feedback_sent_toast_at_320_stays_one_row_with_its_text_at_the_start(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 320, "height": 812})
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    boxes = page.evaluate(_SENT)
    toast, text, action = boxes["toast"], boxes["text"], boxes["action"]
    assert text["x"] - toast["x"] <= 24
    assert toast["height"] <= 64
    assert action["y"] < text["y"] + text["height"]  # "view" sits beside the text


def test_wrapped_plain_toast_at_375_keeps_its_text_clear_of_the_corner(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, _ = live_server
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(f"{base_url}/today")
    wait_for_htmx(page)
    page.evaluate(
        _FIRE,
        {
            "variant": "success",
            "message": "Repeating entry saved, first on 15 DEC, then every month after it",
            "action_url": "/starter",
            "action_label": "view",
        },
    )
    expect(to_playwright(page, shell.toast_root).get_by_role("status")).to_have_count(1)
    boxes = page.evaluate(_BOXES)
    toast, text = boxes["toast"], boxes["text"]
    end_padding = page.evaluate(
        "() => parseFloat(getComputedStyle("
        "document.querySelector('.rd-toast__text')).paddingInlineEnd)"
    )
    content_right = text["x"] + text["width"] - end_padding  # the border box includes the padding
    assert toast["x"] + toast["width"] - content_right >= 16
    assert text["x"] - toast["x"] <= 24


def test_three_milestone_toast_at_375_reads_in_four_lines_with_a_reachable_action(
    live_server: tuple[str, Path], page: Page
) -> None:
    """The text the badge response sends for 3 milestones (synthetic event: the app announces
    them through the same payload), at 375 and at 1440."""
    base_url, _ = live_server
    detail = {
        "variant": "success",
        "message": _SERVER_TEXT,
        "action_url": "/starter",
        "action_label": "milestones",
        "icon_html": _ICON,
    }
    lines = {}
    for width in (375, 1440):
        page.set_viewport_size({"width": width, "height": 812})
        page.goto(f"{base_url}/today")
        wait_for_htmx(page)
        page.evaluate(_FIRE, detail)
        expect(to_playwright(page, shell.toast_root).get_by_role("status")).to_have_count(1)
        boxes = page.evaluate(_BOXES)
        line_height = page.evaluate(
            "() => parseFloat(getComputedStyle("
            "document.querySelector('.rd-toast__text')).lineHeight)"
        )
        lines[width] = round(boxes["text"]["height"] / line_height)
        action, toast = boxes["action"], boxes["toast"]
        assert action["height"] == pytest.approx(44, abs=0.1)
        assert (
            action["x"] >= toast["x"]
            and action["x"] + action["width"] <= toast["x"] + toast["width"]
        )
        link = to_playwright(page, starter.toast_milestones)
        link.focus()
        assert page.evaluate("() => document.activeElement.textContent.trim()") == "milestones"
    assert lines[375] <= 4
    assert lines[1440] == 1


def test_focus_returns_to_the_header_badge_after_the_toast_drawer_closes(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    account_id = _launch_levi(page, base_url, db_path)
    page.goto(f"{base_url}/accounts")
    wait_for_htmx(page)
    _reconcile(page, account_id, "70.00")
    to_playwright(page, starter.toast_milestones).click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    page.keyboard.press("Escape")
    expect(to_playwright(page, starter.drawer)).to_be_hidden()
    assert (
        page.evaluate("() => document.activeElement && document.activeElement.id")
        == "starter-badge"
    )


def test_focus_falls_back_to_main_when_the_header_has_no_badge(
    live_server: tuple[str, Path], page: Page
) -> None:
    base_url, db_path = live_server
    account_id = _launch_levi(page, base_url, db_path)
    page.goto(f"{base_url}/accounts")
    wait_for_htmx(page)
    _reconcile(page, account_id, "70.00")
    expect(to_playwright(page, starter.toast_milestones)).to_be_visible()
    page.evaluate("() => document.getElementById('starter-badge').remove()")
    to_playwright(page, starter.toast_milestones).click()
    expect(to_playwright(page, starter.drawer)).to_be_visible()
    page.keyboard.press("Escape")
    expect(to_playwright(page, starter.drawer)).to_be_hidden()
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "main"
