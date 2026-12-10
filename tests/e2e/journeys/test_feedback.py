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
