"""Feedback journeys: the page snapshot captured and masked in the browser (T-FB22, #262).

The send POST is caught at the network edge (``page.route``) and stands in for the recording sink:
its ``snapshot`` field goes through the server pass the sink would store
(``snapshot.mask(snapshot.sanitize(decode))``, services.feedback). The live server runs with
feedback off; the recording-sink journeys over a real ``POST /feedback`` are T-FB26.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest
from playwright.sync_api import Page, Request, Route, expect

from budget_planner.domain import snapshot
from tests.e2e.journeys._world import World
from tests.ui_map import _html, feedback, ledger, settings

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


def _sent_form(world: World, *, attach: bool) -> dict[str, list[str]]:
    """Tick (or not), press send and return the POST /feedback form fields as sent."""
    sent: list[Request] = []
    errors: list[str] = []
    world.page.on("pageerror", lambda e: errors.append(str(e)))
    world.page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    def record(route: Route) -> None:
        sent.append(route.request)
        route.fulfill(status=201, content_type="application/json", body='{"report_id": "r"}')

    world.page.route("**/feedback", record)
    if attach:
        world.find(feedback.attach).check()
    world.find(feedback.send).click()
    for _ in range(100):
        if sent:
            break
        world.page.wait_for_timeout(100)
    assert len(sent) == 1, errors
    return parse_qs(sent[0].post_data or "", keep_blank_values=True)


def _stored(form: dict[str, Any]) -> tuple[str, str]:
    """(browser-masked page as received, what the sink stores after the server pass)."""
    decoded = snapshot.decode(base64.b64decode(form["snapshot"][0], validate=True))
    assert decoded.status == "ok"
    return decoded.text, _server(decoded.text)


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
    form = _sent_form(world, attach=False)

    assert "snapshot" not in form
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
    form = _sent_form(world, attach=True)

    assert form["path"] == ["/ledger"]
    sent = [part for key, values in form.items() for part in (key, *values)]
    assert [part for part in sent if "Takeaway" in part] == []
    received, _ = _stored(form)
    assert "Takeaway" not in received  # the search box value is masked in the snapshot too


def test_ledger_snapshot_hides_seed_data_and_keeps_tab_captions(world: World) -> None:
    account = world.account("Visa Platinum Card")
    category = world.category("Restaurants")
    world.transaction(account, category, "5014.55", "Takeaway Sushi Bar")
    world.goto("/ledger")
    expect(world.find(ledger.table_rows("actual")).first).to_be_visible()
    _open_dialog(world)
    received, stored = _stored(_sent_form(world, attach=True))

    for value in ("5,014.55", "5014", "Takeaway", "Sushi", "Visa Platinum", "Restaurants"):
        assert value not in received, value
        assert value not in stored, value
    assert _html.exists(stored, ledger.view_tab("actual"))
    assert _html.exists(stored, ledger.view_tab("upcoming"))
    assert _server(received) == stored


def test_csrf_token_and_password_never_leave_the_browser(world: World) -> None:
    world.goto("/settings/security")
    world.find(settings.current_password).fill("Hunter2-Typed-Secret")
    _open_dialog(world)
    form = _sent_form(world, attach=True)
    token = form["_csrf_token"][0]
    received, stored = _stored(form)

    assert len(token) >= 16
    for value in (token, "Hunter2-Typed-Secret"):
        assert value not in received
        assert value not in stored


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


def test_send_201_closes_and_shows_the_sent_toast(world: World) -> None:
    world.goto("/ledger")
    _open_dialog(world)
    sent = _answer(world, 201, OK_BODY)
    world.find(feedback.send).click()

    expect(world.find(feedback.dialog)).to_be_hidden()
    expect(world.find(feedback.toast)).to_contain_text("● Sent. Thanks for the report.")
    expect(world.find(feedback.toast_view)).to_have_attribute("href", "/settings/feedback")
    assert len(sent) == 1
    form = parse_qs(sent[0].post_data or "", keep_blank_values=True)
    assert form["title"] == ["Bar does not move"]
    assert form["location"] == ["ledger.actual"]
    assert form["type"] == ["bug"]
    assert "Bar does not move" not in world.page.evaluate(GONE)
    _show(world)  # reopened: the draft is gone
    expect(world.find(feedback.title)).to_have_value("")
    expect(world.find(feedback.title)).to_be_focused()


def test_feature_sent_toast_says_idea(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    world.find(feedback.type_feature).check(force=True)
    expect(world.find(feedback.title)).to_have_attribute(
        "placeholder", "e.g. Split one payment across two categories"
    )
    _answer(world, 201, '{"report_id": "r", "issue": 8, "type": "feature"}')
    world.find(feedback.send).click()

    expect(world.find(feedback.toast)).to_contain_text("● Sent. Thanks for the idea.")


def test_ctrl_enter_sends_from_a_field(world: World) -> None:
    world.goto("/today")
    _open_dialog(world)
    sent = _answer(world, 201, OK_BODY)
    world.find(feedback.details).press("Control+Enter")

    expect(world.find(feedback.dialog)).to_be_hidden()
    assert len(sent) == 1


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
    world.find(feedback.type_feature).check(force=True)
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
