"""Feedback journeys: the page snapshot, the send and Your reports (T-FB22, T-FB26, #262, #267).

The e2e server runs with a recording feedback sink (``tests/e2e/conftest.py``): a real
``POST /feedback`` files into it and the journeys read back what it stored. The dialog-outcome
journeys for statuses the sink never answers (422, 429, 503, 413) and for a lost network stay on
a ``page.route`` answer: they test what the client does with that status, not the server.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import importlib.util
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest
from playwright.sync_api import Browser, Page, Request, Route, expect

from budget_planner.domain import snapshot
from budget_planner.domain.feedback_issue import LABEL_NEEDS_TRIAGE, LABEL_USER_REPORT
from budget_planner.web.middleware.csrf import CSRF_DEV_COOKIE_NAME, CSRF_FORM_FIELD
from tests.e2e.crawl.seed import (
    USER_B_EMAIL,
    USER_B_PASSWORD,
    USER_B_REPORT,
    seed_feedback,
    sink_file,
)
from tests.e2e.journeys._world import World
from tests.feedback_sink import fail_snapshot_part
from tests.ui_map import _html, feedback, ledger, rd_shell, settings

pytestmark = pytest.mark.e2e

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "snapshots" / "ledger.html"
SCRIPT = "/static/rd/js/feedback-snapshot.js"
TOO_BIG = "This page is too big to attach. Untick it to send."
FIXTURE_SECRETS = (
    "Takeaway",
    "5,014.55",
    "5014",
    "1,250.00",
    "Credit Card",
    "Groceries",
    "CSRFSECRET123",
    "HIDDENTOKEN",
    "hunter2pass",
    "NONCEVAL9",
    "Secret draft",
    "alert(",
    "steal()",
    "evil.example",
    "Note x1",
    "Updated 3 Dec",
)


def _load_view() -> Any:
    path = Path(__file__).resolve().parents[3] / "scripts" / "feedback" / "view.py"
    spec = importlib.util.spec_from_file_location("feedback_view_e2e", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_VIEW = _load_view()


def _server(html: str) -> str:
    return snapshot.mask(snapshot.sanitize(html))


def _browser_mask(page: Page, html: str) -> dict[str, str]:
    """Parse ``html`` in the page and mask it with the shipped module (no network, no send)."""
    result: dict[str, str] = page.evaluate(
        """async ([src, html]) => {
            const m = await import(src);
            const doc = new DOMParser().parseFromString(html, 'text/html');
            return {parsed: '<!doctype html>' + doc.documentElement.outerHTML,
                    masked: m.maskDocument(doc)};
        }""",
        [SCRIPT, html],
    )
    return result


def _open_dialog(world: World) -> None:
    # The header entry that opens it is T-FB20's; the dialog is in every page (T-FB21).
    world.page.evaluate("document.getElementById('feedback').showModal()")
    expect(world.find(feedback.dialog)).to_be_visible()
    world.find(feedback.title).fill("Bar does not move")
    world.find(feedback.details).fill("It stays put after an edit.")


@dataclass(frozen=True)
class Sent:
    """One real send: the form as the browser posted it, and the recording sink's state after."""

    form: dict[str, list[str]]
    report_id: str
    sink: dict[str, Any]


def _sink_state(world: World) -> dict[str, Any]:
    state: dict[str, Any] = json.loads(sink_file(world.db_path).read_text())
    return state


def _send(world: World, *, attach: bool) -> Sent:
    """Tick (or not), press send, wait for the 201 and read what the sink now holds."""
    errors: list[str] = []
    world.page.on("pageerror", lambda e: errors.append(str(e)))
    world.page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    if attach:
        world.find(feedback.attach).check()
    with world.page.expect_response(
        lambda r: r.url.endswith("/feedback") and r.request.method == "POST"
    ) as posted:
        world.find(feedback.send).click()
    response = posted.value
    assert response.status == 201, errors
    form = parse_qs(response.request.post_data or "", keep_blank_values=True)
    sink = _sink_state(world)
    # The response body is gone once the dialog closes; the filed issue carries the report id.
    found = re.search(r"\| report id \| (\S+) \|", sink["filed"][-1]["body"])
    assert found, "the filed issue names its report id"
    return Sent(form, found.group(1), sink)


@pytest.fixture
def reports(world: World) -> World:
    """``world`` with user A's five reports and user B's one in the recording sink."""
    seed_feedback(world.db_path)
    return world


def _stored(sent: Sent) -> tuple[str, str]:
    """(browser-masked page as received, what the sink holds after the server pass)."""
    decoded = snapshot.decode(base64.b64decode(sent.form["snapshot"][0], validate=True))
    assert decoded.status == "ok"
    stored = _joined(sent)
    assert stored == _server(decoded.text)
    return decoded.text, stored


def _joined(sent: Sent) -> str:
    """The page the viewer rebuilds from the snapshot comments (digest checked by the viewer)."""
    (parts,) = sent.sink["comments"].values()
    assert all(f"<!-- rd-snapshot:{sent.report_id} part " in part for part in parts)
    return str(_VIEW.join_parts(sent.report_id, parts))


def test_browser_and_server_masks_agree_on_the_shared_fixture(
    anon_page: Page, live_server: tuple[str, Path]
) -> None:
    # A page without the CSP listener: parsing the fixture's inline style and onclick reports
    # (blocked, never run) CSP violations, which the signed-in page fixture fails on.
    anon_page.goto(f"{live_server[0]}/health")
    out = _browser_mask(anon_page, FIXTURE.read_text())

    # server(browser(x)) == server(x) over the same parsed page (the parser adds tbody etc.).
    assert _server(out["masked"]) == _server(out["parsed"])
    leaked = [s for s in FIXTURE_SECRETS if s in out["masked"]]
    assert leaked == []
    text = _html.page_text(out["masked"])
    assert "actual 000" in text  # .rd-tab keeps its words, digits masked
    assert "Ledger 0000" in text  # [data-snapshot-keep] on the h1
    assert "xxxxxxx 0 xxx" in text  # a p never inherits keep
    assert "Totals 00" in text  # [data-snapshot-keep] on a p is honoured
    assert "-0,000.00 PLN" in text  # .rd-unit kept, the amount masked


def test_unticked_sends_no_snapshot_and_fills_the_context(world: World) -> None:
    world.goto("/ledger")
    _open_dialog(world)
    sent = _send(world, attach=False)

    form = sent.form
    assert "snapshot" not in form
    assert sent.sink["comments"] == {}
    assert len(sent.sink["filed"]) == 1
    assert form["path"] == ["/ledger"]
    assert form["theme"][0] in {"light", "dark"}
    size = world.page.viewport_size
    assert size is not None
    assert form["viewport"][0].startswith(f"{size['width']}x{size['height']}@")
    assert form["locale"][0] != ""
    assert form["time_zone"][0] != ""
    assert form["browser"][0] != ""


def test_path_is_sent_without_the_search_query(world: World) -> None:
    # The issue is public and a ledger search can name a payee: path only, no query or hash.
    world.goto("/ledger?q=Takeaway#txn")
    _open_dialog(world)
    sent = _send(world, attach=True)

    assert sent.form["path"] == ["/ledger"]
    parts = [part for key, values in sent.form.items() for part in (key, *values)]
    assert [part for part in parts if "Takeaway" in part] == []
    received, stored = _stored(sent)
    assert "Takeaway" not in received  # the search box value is masked in the snapshot too
    assert "Takeaway" not in stored
    assert "Takeaway" not in sent.sink["filed"][0]["body"]


def test_ledger_snapshot_hides_seed_data_and_keeps_tab_captions(world: World) -> None:
    account = world.account("Visa Platinum Card")
    category = world.category("Restaurants")
    world.transaction(account, category, "5014.55", "Takeaway Sushi Bar")
    world.goto("/ledger")
    expect(world.find(ledger.table_rows("actual")).first).to_be_visible()
    _open_dialog(world)
    received, stored = _stored(_send(world, attach=True))

    for value in ("5,014.55", "5014", "Takeaway", "Sushi", "Visa Platinum", "Restaurants"):
        assert value not in received, value
        assert value not in stored, value
    assert _html.exists(stored, ledger.view_tab("actual"))
    assert _html.exists(stored, ledger.view_tab("upcoming"))
    assert _server(received) == stored


def test_snapshot_keeps_the_apps_stylesheets_from_absolute_hrefs(world: World) -> None:
    world.goto("/today")
    hrefs = world.page.evaluate(
        "[...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)"
    )
    assert any(h.startswith("http") and "app.bundle.css" in h for h in hrefs)
    _open_dialog(world)
    _, stored = _stored(_send(world, attach=True))
    links = re.findall(r'<link rel="stylesheet" href="([^"]*)"', stored)
    assert "/static/rd/css/app.bundle.css" in links
    assert "/static/rd/app/overrides.css" in links
    assert [h for h in links if not h.startswith("/static/")] == []


def test_csrf_token_and_password_never_leave_the_browser(world: World) -> None:
    world.goto("/settings/security")
    world.find(settings.current_password).fill("Hunter2-Typed-Secret")
    _open_dialog(world)
    sent = _send(world, attach=True)
    token = sent.form["_csrf_token"][0]
    received, stored = _stored(sent)

    assert len(token) >= 16
    for value in (token, "Hunter2-Typed-Secret"):
        assert value not in received
        assert value not in stored


def test_bug_from_ledger_files_one_issue_with_the_snapshot_and_heads_your_reports(
    reports: World,
) -> None:
    reports.goto("/ledger")
    _open_dialog(reports)
    sent = _send(reports, attach=True)

    assert len(sent.sink["filed"]) == 1
    issue = sent.sink["filed"][0]
    assert issue["title"] == "Bar does not move"
    assert issue["issue_type"] == "Bug"
    assert issue["labels"] == [LABEL_USER_REPORT, LABEL_NEEDS_TRIAGE, "area:ledger.actual"]
    assert (
        f"| page | [page snapshot](https://example.invalid/issues/7#issuecomment-1) attached "
        f"(1 comment(s), open with `just feedback-view {sent.report_id}`) |"
    ) in issue["body"]
    _, stored = _stored(sent)
    assert _html.exists(stored, ledger.view_tab("actual"))
    (parts,) = sent.sink["comments"].values()
    digest = re.search(r"sha256:([0-9a-f]{64})", parts[0])
    assert digest is not None
    assert hashlib.sha256(gzip.compress(stored.encode(), mtime=0)).hexdigest() == digest.group(1)

    reports.goto("/settings/feedback")
    rows = reports.find(settings.report_row)
    expect(rows).to_have_count(6)
    expect(rows.first).to_contain_text("Bar does not move")
    expect(rows.first).to_contain_text("○ received")
    expect(rows.first).to_have_attribute("href", "/settings/feedback/7")


def test_your_reports_lists_all_five_statuses_and_the_note(reports: World) -> None:
    reports.goto("/settings/feedback")
    rows = reports.find(settings.report_row)
    expect(rows).to_have_count(5)
    expected = (
        ("Wont do report", "✕ won't do"),
        ("Done report", "● done"),
        ("In progress report", "◐ in progress"),
        ("Planned report", "◇ planned"),
        ("Received report", "○ received"),
    )
    for index, (title, status) in enumerate(expected):
        expect(rows.nth(index)).to_contain_text(title)
        expect(rows.nth(index)).to_contain_text(status)
    expect(rows.nth(2)).to_contain_text("Fixed in the next release.")
    expect(rows.filter(has_text="Second user report")).to_have_count(0)


def test_a_report_opens_read_only_for_its_owner(reports: World) -> None:
    reports.goto("/settings/feedback")
    reports.find(settings.report_row).filter(has_text="Planned report").click()

    dialog = reports.find(settings.report_dialog_any)
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("Planned report")
    expect(dialog).to_contain_text("◇ planned")
    expect(dialog).to_contain_text("Details of report 2.")


def _login_as_b(browser: Browser, base_url: str) -> Page:
    context = browser.new_context()
    context.request.get(f"{base_url}/healthz")
    token = next(c["value"] for c in context.cookies() if c["name"] == CSRF_DEV_COOKIE_NAME)
    login = context.request.post(
        f"{base_url}/auth/login",
        form={
            "email": USER_B_EMAIL,
            "password": USER_B_PASSWORD,
            "next": "/today",
            CSRF_FORM_FIELD: token,
        },
        headers={"Origin": base_url},
        max_redirects=0,
    )
    assert login.status == 303
    return context.new_page()


def test_user_b_gets_404_for_user_as_reports_and_sees_only_their_own(
    reports: World, _browser: Browser
) -> None:
    page_b = _login_as_b(_browser, reports.base_url)
    try:
        request = page_b.context.request
        for number in range(1, USER_B_REPORT):
            assert request.get(f"{reports.base_url}/settings/feedback/{number}").status == 404
        own = request.get(f"{reports.base_url}/settings/feedback/{USER_B_REPORT}")
        assert own.status == 200
        assert "Second user report" in _html.page_text(own.text())
        listing = request.get(f"{reports.base_url}/settings/feedback")
        rows = _html.texts(listing.text(), settings.report_row)
        assert len(rows) == 1
        assert "Second user report" in rows[0]
    finally:
        page_b.context.close()
    # and the other way: A cannot open B's report
    others = reports.page.request.get(f"{reports.base_url}/settings/feedback/{USER_B_REPORT}")
    assert others.status == 404


def test_help_menu_sheet_at_375_opens_the_feedback_sheet(world: World) -> None:
    world.page.set_viewport_size({"width": 375, "height": 812})
    world.goto("/today")
    world.find(rd_shell.help_button).click()
    expect(world.find(rd_shell.help_sheet)).to_be_visible()
    world.find(rd_shell.help_sheet_feedback).click()

    expect(world.find(feedback.dialog)).to_be_visible()
    expect(world.find(rd_shell.help_sheet)).to_be_hidden()
    expect(world.find(feedback.title)).to_be_focused()


def test_help_menu_and_f_open_the_dialog_at_1440(world: World) -> None:
    world.page.set_viewport_size({"width": 1440, "height": 900})
    world.goto("/today")
    world.find(rd_shell.help_button).click()
    expect(world.find(rd_shell.help_menu)).to_be_visible()
    world.find(rd_shell.help_menu_feedback).click()
    expect(world.find(feedback.dialog)).to_be_visible()
    expect(world.find(rd_shell.help_menu)).to_be_hidden()

    world.page.keyboard.press("Escape")  # nothing typed: closes at once
    expect(world.find(feedback.dialog)).to_be_hidden()
    # Focus returns to the help button on close; `f` is a page shortcut, so leave the control.
    world.page.evaluate("document.activeElement.blur()")
    world.page.keyboard.press("f")
    expect(world.find(feedback.dialog)).to_be_visible()


def _layout(world: World) -> tuple[Any, float]:
    """The header box and the top of <main>: what a drop-down must not move (T-FB30)."""
    header = world.find(rd_shell.header).bounding_box()
    main_top = world.find(rd_shell.main).bounding_box()["y"]
    return header, main_top


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (2560, 1200), (1024, 768), (800, 600)])
def test_help_menu_floats_without_moving_the_header_or_content(
    world: World, width: int, height: int
) -> None:
    world.page.set_viewport_size({"width": width, "height": height})
    world.goto("/today")
    before = _layout(world)
    world.find(rd_shell.help_button).click()
    menu = world.find(rd_shell.help_menu)
    expect(menu).to_be_visible()

    assert _layout(world) == before
    box = menu.bounding_box()
    button = world.find(rd_shell.help_button).bounding_box()
    assert box["y"] >= button["y"] + button["height"]  # under the ?
    assert box["x"] >= 0
    assert box["x"] + box["width"] <= width  # inside the viewport
    assert (
        world.page.evaluate("getComputedStyle(document.getElementById('help-menu')).position")
        == "absolute"
    )
    if width >= 1024:  # right-aligned to the ? (the wrapped header aligns to its left edge)
        assert abs(box["x"] + box["width"] - (button["x"] + button["width"])) < 1

    world.page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(world.find(rd_shell.help_button)).to_be_focused()
    assert _layout(world) == before

    world.find(rd_shell.help_button).click()
    expect(menu).to_be_visible()
    world.page.mouse.click(width // 2, height - 20)  # outside click closes
    expect(menu).to_be_hidden()


def test_rendered_pages_link_first_party_css_and_js_with_the_version_query(world: World) -> None:
    world.goto("/today")
    urls = world.page.evaluate(
        "[...document.querySelectorAll('link[rel=stylesheet], script[src]')]"
        ".map(e => e.getAttribute('href') || e.getAttribute('src'))"
        ".filter(u => u.includes('/static/'))"
    )
    assert any(u.split("?")[0].endswith("rd/css/app.bundle.css") for u in urls)
    assert any(u.split("?")[0].endswith("rd/js/help-menu.js") for u in urls)
    assert [u for u in urls if not re.search(r"\?v=[^&]+$", u)] == []


@pytest.mark.parametrize("width", [320, 336, 375, 383, 384, 390])
def test_phone_header_brand_never_runs_under_the_help_button(world: World, width: int) -> None:
    world.page.set_viewport_size({"width": width, "height": 800})
    world.goto("/today")
    brand = world.find(rd_shell.brand_link).bounding_box()
    help_button = world.find(rd_shell.help_button).bounding_box()
    on_one_row = brand["y"] < help_button["y"] + help_button["height"] and (
        help_button["y"] < brand["y"] + brand["height"]
    )
    if on_one_row:
        assert brand["x"] + brand["width"] <= help_button["x"]
    assert world.page.evaluate("document.documentElement.scrollWidth") <= width
    assert (
        world.page.evaluate("getComputedStyle(document.querySelector('.rd-brand')).fontSize")
        == "18px"
    )


def test_page_over_two_megabytes_shows_the_too_big_line_and_sends_nothing(world: World) -> None:
    world.goto("/today")
    posts: list[Request] = []
    world.page.on("request", lambda r: posts.append(r) if r.method == "POST" else None)
    world.page.evaluate("document.body.append('a'.repeat(2 * 1024 * 1024 + 1))")
    _open_dialog(world)
    world.find(feedback.attach).check()
    world.find(feedback.send).click()

    expect(world.page.get_by_text(TOO_BIG, exact=True)).to_be_visible()
    world.page.wait_for_timeout(300)
    assert [r.url for r in posts if r.url.endswith("/feedback")] == []
    world.find(feedback.attach).uncheck()
    expect(world.page.get_by_text(TOO_BIG, exact=True)).to_be_hidden()


OK_BODY = '{"report_id": "r", "issue": 7, "type": "bug"}'
GONE = "JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])"


def _answer(
    world: World, status: int, body: str, *, headers: dict[str, str] | None = None
) -> list[Request]:
    """Route POST /feedback to a fixed answer; the returned list collects the requests."""
    sent: list[Request] = []

    def handle(route: Route) -> None:
        sent.append(route.request)
        route.fulfill(
            status=status, content_type="application/json", body=body, headers=headers or {}
        )

    world.page.route("**/feedback", handle)
    return sent


def _show(world: World) -> None:
    world.page.evaluate("document.getElementById('feedback').showModal()")
    expect(world.find(feedback.dialog)).to_be_visible()


def _pick_feature(world: World) -> None:
    """Choose "feature request" the way a user does: click its visible pill (the label).

    The radio itself is transparent and pointer-events:none, so a forced click on it lands on
    whatever sits at its absolutely positioned box and did not always toggle it (WebKit, #603).
    """
    radio = world.find(feedback.type_feature)
    world.find(feedback.dialog).get_by_text("feature request", exact=True).click()
    expect(radio).to_be_checked()


def test_send_201_closes_and_shows_the_sent_toast(world: World) -> None:
    world.goto("/ledger")
    _open_dialog(world)
    sent = _send(world, attach=False)

    expect(world.find(feedback.dialog)).to_be_hidden()
    expect(world.find(feedback.toast)).to_contain_text("● Sent. Thanks for the report.")
    expect(world.find(feedback.toast_view)).to_have_attribute("href", "/settings/feedback")
    assert len(sent.sink["filed"]) == 1
    form = sent.form
    assert form["title"] == ["Bar does not move"]
    assert form["location"] == ["ledger.actual"]
    assert form["type"] == ["bug"]
    assert sent.sink["filed"][0]["labels"][-1] == "area:ledger.actual"
    assert "Bar does not move" not in world.page.evaluate(GONE)
    _show(world)  # reopened: the draft is gone
    expect(world.find(feedback.title)).to_have_value("")
    expect(world.find(feedback.title)).to_be_focused()


def test_feature_sent_toast_says_idea(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    _pick_feature(world)
    expect(world.find(feedback.title)).to_have_attribute(
        "placeholder", "e.g. Split one payment across two categories"
    )
    sent = _send(world, attach=False)

    expect(world.find(feedback.toast)).to_contain_text("● Sent. Thanks for the idea.")
    assert sent.sink["filed"][0]["issue_type"] == "Feature"


def test_ctrl_enter_sends_from_a_field(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    with world.page.expect_response(
        lambda r: r.url.endswith("/feedback") and r.request.method == "POST"
    ) as posted:
        world.find(feedback.details).press("Control+Enter")

    assert posted.value.status == 201
    expect(world.find(feedback.dialog)).to_be_hidden()
    assert len(_sink_state(world)["filed"]) == 1


def test_422_messages_sit_under_their_fields_and_focus_the_first(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    body = (
        '{"errors": {"title": "Title needs at least 3 characters.",'
        ' "details": "A few more words, please."}}'
    )
    _answer(world, 422, body)
    world.find(feedback.send).click()

    expect(world.find(feedback.title_error)).to_have_text("▲ Title needs at least 3 characters.")
    expect(world.find(feedback.details_error)).to_have_text("▲ A few more words, please.")
    expect(world.find(feedback.title)).to_be_focused()
    expect(world.find(feedback.dialog)).to_be_visible()
    expect(world.find(feedback.send)).to_have_text("[ send ]")


def test_empty_form_shows_the_messages_without_posting(world: World) -> None:
    world.goto("/today")
    _show(world)
    sent = _answer(world, 201, OK_BODY)
    world.find(feedback.send).click()

    expect(world.find(feedback.title_error)).to_have_text("▲ Add a short title.")
    expect(world.find(feedback.details_error)).to_have_text("▲ Tell us what happened.")
    expect(world.find(feedback.title)).to_be_focused()
    _pick_feature(world)
    expect(world.find(feedback.details_error)).to_have_text("▲ Tell us what would help.")
    assert sent == []


def test_429_shows_the_too_many_line(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    _answer(
        world,
        429,
        '{"errors": {"form": "Too many reports at once. Try again in a minute."}}',
        headers={"Retry-After": "60"},
    )
    world.find(feedback.send).click()

    expect(world.find(feedback.alert)).to_contain_text(
        "▲ Too many reports at once. Try again in a minute."
    )
    expect(world.find(feedback.title)).to_have_value("Bar does not move")


def test_413_without_a_field_message_shows_the_failed_line_and_no_retry(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    _answer(world, 413, '{"errors": {}}')
    world.find(feedback.send).click()

    expect(world.find(feedback.alert)).to_contain_text(
        "▲ Couldn\u2019t send. Your report is still here."
    )
    expect(world.find(feedback.retry)).to_be_hidden()
    expect(world.find(feedback.details)).to_have_value("It stays put after an edit.")


def test_503_keeps_the_text_and_retry_resends(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    calls: list[Request] = []

    def handle(route: Route) -> None:
        calls.append(route.request)
        status, body = (503, '{"errors": {"form": "x"}}') if len(calls) == 1 else (201, OK_BODY)
        route.fulfill(status=status, content_type="application/json", body=body)

    world.page.route("**/feedback", handle)
    world.find(feedback.send).click()

    expect(world.find(feedback.alert)).to_contain_text(
        "▲ Couldn\u2019t send. Your report is still here."
    )
    expect(world.find(feedback.details)).to_have_value("It stays put after an edit.")
    world.find(feedback.retry).click()
    expect(world.find(feedback.dialog)).to_be_hidden()
    assert len(calls) == 2


def test_offline_shows_the_offline_line(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    world.page.context.set_offline(True)
    try:
        world.find(feedback.send).click()
        expect(world.find(feedback.alert)).to_contain_text(
            "▲ You\u2019re offline. Your report is still here."
        )
    finally:
        world.page.context.set_offline(False)
    expect(world.find(feedback.details)).to_have_value("It stays put after an edit.")


def test_escape_with_text_asks_before_discarding(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    world.page.keyboard.press("Escape")
    expect(world.find(feedback.discard_dialog)).to_be_visible()
    expect(world.find(feedback.keep_writing)).to_be_focused()

    world.find(feedback.keep_writing).click()
    expect(world.find(feedback.discard_dialog)).to_be_hidden()
    expect(world.find(feedback.dialog)).to_be_visible()
    expect(world.find(feedback.details)).to_have_value("It stays put after an edit.")

    world.find(feedback.close).click()
    expect(world.find(feedback.discard_dialog)).to_be_visible()
    world.find(feedback.discard_confirm).click()
    expect(world.find(feedback.dialog)).to_be_hidden()
    _show(world)
    expect(world.find(feedback.title)).to_have_value("")
    assert "Bar does not move" not in world.page.evaluate(GONE)


def test_escape_with_nothing_typed_closes(world: World) -> None:
    world.goto("/today")
    _show(world)
    expect(world.find(feedback.title)).to_be_focused()
    world.page.keyboard.press("Escape")
    expect(world.find(feedback.dialog)).to_be_hidden()
    expect(world.find(feedback.discard_dialog)).to_be_hidden()


def test_where_combobox_filters_moves_and_writes_the_key(world: World) -> None:
    world.goto("/today")
    _show(world)
    expect(world.find(feedback.location)).to_have_value("today")
    world.find(feedback.where).click()
    world.find(feedback.where).fill("recurring")
    expect(world.find(feedback.where_options)).to_have_count(2)
    world.page.keyboard.press("ArrowDown")
    world.page.keyboard.press("Enter")

    expect(world.find(feedback.location)).to_have_value("dialog.recurring_rule")
    expect(world.find(feedback.where)).to_have_value("recurring rule")
    expect(world.find(feedback.dialog)).to_be_visible()


def test_where_escape_closes_only_the_list(world: World) -> None:
    world.goto("/today")
    _show(world)
    world.find(feedback.where).click()
    expect(world.find(feedback.where)).to_have_attribute("aria-expanded", "true")
    world.page.keyboard.press("Escape")
    expect(world.find(feedback.where)).to_have_attribute("aria-expanded", "false")
    expect(world.find(feedback.dialog)).to_be_visible()


def test_phone_where_sheet_picks_a_key(world: World) -> None:
    world.page.set_viewport_size({"width": 375, "height": 812})
    world.goto("/today")
    _show(world)
    world.find(feedback.where).click()
    expect(world.find(feedback.where_sheet)).to_be_visible()
    expect(world.find(feedback.where_search)).to_be_focused()
    world.find(feedback.where_search).fill("forecast")
    expect(world.find(feedback.where_sheet_options)).to_have_count(1)
    world.page.keyboard.press("Enter")

    expect(world.find(feedback.where_sheet)).to_be_hidden()
    expect(world.find(feedback.location)).to_have_value("plan.forecast")
    expect(world.find(feedback.where)).to_have_value("plan · forecast")


def test_phone_placeholders_are_the_package_copy(world: World) -> None:
    """T-FB31: the phone sheet shows the same placeholders as the dialog (bug-empty.p390)."""
    world.page.set_viewport_size({"width": 375, "height": 812})
    world.goto("/ledger")
    _show(world)
    expect(world.find(feedback.title)).to_have_attribute(
        "placeholder", "e.g. Budget bar doesn\u2019t move after an edit"
    )
    _pick_feature(world)
    expect(world.find(feedback.title)).to_have_attribute(
        "placeholder", "e.g. Split one payment across two categories"
    )


def test_desktop_where_list_sits_in_the_form_flow(world: World) -> None:
    """T-FB31: where-open.html draws the list in the flow, pushing details and [ send ] down."""
    world.page.set_viewport_size({"width": 1440, "height": 900})
    world.goto("/ledger")
    _show(world)
    world.find(feedback.where).click()
    world.find(feedback.where).fill("rec")
    expect(world.find(feedback.where_options)).to_have_count(5)
    box = world.find(feedback.where_list).bounding_box()
    details = world.find(feedback.details).bounding_box()
    assert box is not None and details is not None
    assert details["y"] > box["y"] + box["height"]
    position = world.find(feedback.where_list).evaluate("el => getComputedStyle(el).position")
    assert position == "static"


def test_sent_toast_is_the_action_toast(world: World) -> None:
    """T-FB31: sent.html draws the toast with the outlined `view` action (rd-toast--action)."""
    world.goto("/ledger")
    _open_dialog(world)
    _send(world, attach=False)
    expect(world.find(feedback.sent_toast)).to_have_class(re.compile(r"\brd-toast--action\b"))


def test_phone_where_sheet_keeps_cancel_a_touch_target_with_the_full_list(world: World) -> None:
    """T-FB31: with every place listed, cancel keeps its 48px (not squeezed)."""
    world.page.set_viewport_size({"width": 375, "height": 812})
    world.goto("/ledger")
    _show(world)
    world.find(feedback.where).click()
    expect(world.find(feedback.where_sheet)).to_be_visible()
    box = world.find(feedback.where_cancel).bounding_box()
    assert box is not None
    assert box["height"] >= 44
    expect(world.find(feedback.where)).to_have_attribute("aria-expanded", "true")
    world.find(feedback.where_cancel).click()
    expect(world.find(feedback.where)).to_have_value("ledger \u00b7 actual")
    expect(world.find(feedback.where)).to_have_attribute("aria-expanded", "false")


def test_a_failing_snapshot_part_files_the_issue_with_the_note(reports: World) -> None:
    fail_snapshot_part(sink_file(reports.db_path), 1)
    reports.goto("/ledger")
    _open_dialog(reports)
    sent = _send(reports, attach=True)

    assert sent.sink["comments"] == {}
    (issue,) = sent.sink["filed"]
    assert "| page | no page attached |" in issue["body"]
    assert issue["body"].endswith("\n\npage could not be attached")
    assert sent.sink["failed"] == [7]
