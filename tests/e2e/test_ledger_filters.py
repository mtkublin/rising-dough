"""E2E: ledger filters survive refetch, search and pagination (T-D152)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e import db_probe
from tests.ui_map import ledger
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_PAGE_SIZE = 50
_ROWS_A = _PAGE_SIZE + 1
_ROWS_B = 3


def _post_txn(
    page: Page, base_url: str, *, day: str, cat: str, acct: str, amount: str, desc: str
) -> None:
    resp = page.request.post(
        f"{base_url}/transactions",
        form={
            "operation_date": day,
            "category_id": cat,
            "account_id": acct,
            "amount": amount,
            "description": desc,
        },
    )
    assert resp.ok, resp.text()


def _seed_base(base_url: str, db_path: Path, page: Page) -> tuple[str, str, str]:
    """Create an account and two categories; return (account, alpha, beta) ids."""
    assert page.request.post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"},
    ).ok
    for name in ("Alpha", "Beta"):
        assert page.request.post(
            f"{base_url}/categories", form={"name": name, "direction": "expense"}
        ).ok
    return (
        str(db_probe.account_id(db_path, "Checking")),
        str(db_probe.category_id(db_path, "Alpha")),
        str(db_probe.category_id(db_path, "Beta")),
    )


def _seed(base_url: str, db_path: Path, page: Page) -> tuple[str, str]:
    """Seed Alpha/Beta transactions; return (alpha_id, beta_id)."""
    acct, alpha, beta = _seed_base(base_url, db_path, page)
    ids = {"Alpha": alpha, "Beta": beta}
    for i in range(_ROWS_A):
        _post_txn(
            page, base_url, day="2026-01-15", cat=ids["Alpha"], acct=acct,
            amount="1.00", desc=f"alpha apple {i}",
        )  # fmt: skip
    for i in range(_ROWS_B):
        _post_txn(
            page, base_url, day="2026-01-16", cat=ids["Beta"], acct=acct,
            amount="2.00", desc=f"beta banana {i}",
        )  # fmt: skip
    assert db_probe.scalar(db_path, "SELECT COUNT(*) FROM transactions") == _ROWS_A + _ROWS_B
    return ids["Alpha"], ids["Beta"]


def _rows(page: Page, view: str) -> Locator:
    """One entry per data row of a ledger view (its row-actions kebab)."""
    result: Locator = to_playwright(page, ledger.view_row_actions(view))
    return result


def _open_filtered(live_server: tuple[str, Path], page: Page, *, use_alpha: bool) -> list[str]:
    base_url, db_path = live_server
    messages: list[str] = []
    page.on("console", lambda m: messages.append(m.text))
    alpha, beta = _seed(base_url, db_path, page)
    page.goto(f"{base_url}/ledger")
    page.wait_for_function("typeof window.htmx === 'object'")
    wanted = alpha if use_alpha else beta
    # The unfiltered first page also has _PAGE_SIZE rows, so wait for the filtered
    # response (not just a matching count) before the caller interacts further (T-Q248).
    with page.expect_response(lambda r: f"category_id={wanted}" in r.url):
        to_playwright(page, ledger.filter_category).select_option(wanted)
    expect(_rows(page, "actual")).to_have_count(_PAGE_SIZE if use_alpha else _ROWS_B)
    expect(to_playwright(page, ledger.view_table("actual"))).not_to_contain_text(
        "beta banana" if use_alpha else "alpha apple"
    )
    page.wait_for_function("document.querySelector('#ledger-table.htmx-request') === null")
    return messages


def _assert_no_include_warning(messages: list[str]) -> None:
    bad = [m for m in messages if "hx-include" in m and "no matches" in m]
    assert not bad, bad


def test_filter_survives_ledger_stale_refetch(live_server: tuple[str, Path], page: Page) -> None:
    messages = _open_filtered(live_server, page, use_alpha=False)
    page.wait_for_load_state("networkidle")
    with page.expect_response(lambda r: "/ledger/table" in r.url):
        page.evaluate("htmx.trigger(document.body, 'ledger-stale')")
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)
    _assert_no_include_warning(messages)


def test_filter_survives_reload_and_updates_export_links(
    live_server: tuple[str, Path], page: Page
) -> None:
    _, db_path = live_server
    _open_filtered(live_server, page, use_alpha=False)
    beta = str(db_probe.category_id(db_path, "Beta"))
    expect(page).to_have_url(re.compile(rf"/ledger\?view=actual&category_id={beta}$"))
    # the export menu follows the filter, not the unfiltered page
    menu = to_playwright(page, ledger.export_menu)
    csv = menu.get_by_role("menuitem", name="export as csv", include_hidden=True)
    expect(csv).to_have_attribute("href", f"/transactions/export?category_id={beta}&format=csv")
    page.reload()
    expect(to_playwright(page, ledger.filter_category)).to_have_value(beta)
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)
    expect(to_playwright(page, ledger.view_table("actual"))).not_to_contain_text("alpha apple")


def test_back_restores_the_filter_fields_with_the_url(
    live_server: tuple[str, Path], page: Page
) -> None:
    _, db_path = live_server
    _open_filtered(live_server, page, use_alpha=False)  # category Beta, URL pushed
    beta = str(db_probe.category_id(db_path, "Beta"))
    direction = to_playwright(page, ledger.filter_direction)
    search = to_playwright(page, ledger.filter_search)
    with page.expect_response(lambda r: "direction=expense" in r.url):
        direction.select_option("expense")
    expect(page).to_have_url(re.compile(rf"category_id={beta}&direction=expense$"))
    with page.expect_response(lambda r: "q=banana" in r.url):
        search.fill("banana")
    expect(page).to_have_url(re.compile(r"direction=expense&q=banana$"))
    page.wait_for_function("document.querySelector('#ledger-table.htmx-request') === null")

    page.go_back()  # the state with direction, without the search
    expect(page).to_have_url(re.compile(rf"category_id={beta}&direction=expense$"))
    expect(direction).to_have_value("expense")
    expect(search).to_have_value("")
    expect(to_playwright(page, ledger.filter_category)).to_have_value(beta)
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)

    page.go_back()  # the state with the category only
    expect(page).to_have_url(re.compile(rf"category_id={beta}$"))
    expect(direction).to_have_value("")
    expect(search).to_have_value("")
    expect(to_playwright(page, ledger.filter_category)).to_have_value(beta)
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)


def test_search_keeps_other_filters(live_server: tuple[str, Path], page: Page) -> None:
    messages = _open_filtered(live_server, page, use_alpha=False)
    with page.expect_response(lambda r: "q=a" in r.url):
        to_playwright(page, ledger.filter_search).fill("a")
    # "a" matches alpha and beta rows alike; the category filter must still apply.
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)
    with page.expect_response(lambda r: "q=banana" in r.url):
        to_playwright(page, ledger.filter_search).fill("banana")
    expect(_rows(page, "actual")).to_have_count(_ROWS_B)
    _assert_no_include_warning(messages)


def test_pagination_keeps_filters(live_server: tuple[str, Path], page: Page) -> None:
    messages = _open_filtered(live_server, page, use_alpha=True)
    with page.expect_response(lambda r: "page=2" in r.url):
        to_playwright(page, ledger.older_button).click()
    expect(_rows(page, "actual")).to_have_count(_ROWS_A - _PAGE_SIZE)
    expect(to_playwright(page, ledger.view_table("actual"))).not_to_contain_text("beta banana")
    _assert_no_include_warning(messages)


def _seed_planned_and_recurring(base_url: str, db_path: Path, page: Page) -> str:
    """Seed one planned entry and one rule per category; return Beta's id."""
    acct, alpha, beta = _seed_base(base_url, db_path, page)
    for cat, word in ((alpha, "alpha apple"), (beta, "beta banana")):
        assert page.request.post(
            f"{base_url}/planned",
            form={
                "operation_date": "2026-02-10",
                "category_id": cat,
                "account_id": acct,
                "amount": "5.00",
                "description": word,
            },
        ).ok
        assert page.request.post(
            f"{base_url}/recurring",
            form={
                "cadence": "monthly",
                "start_date": "2026-01-15",
                "category_id": cat,
                "account_id": acct,
                "default_amount": "9.00",
                "default_description": word,
            },
        ).ok
    return beta


def test_upcoming_keeps_url_filters_on_refetch(live_server: tuple[str, Path], page: Page) -> None:
    """Upcoming (planned items and rule occurrences) keeps its category and search filters.

    The filters arrive in the URL and the stale-refetch must carry them (T-LU15).
    """
    base_url, db_path = live_server
    messages: list[str] = []
    page.on("console", lambda m: messages.append(m.text))
    beta = _seed_planned_and_recurring(base_url, db_path, page)
    window = "from=2026-02-01&to=2026-02-28"
    page.goto(f"{base_url}/ledger?view=upcoming&{window}")
    table = to_playwright(page, ledger.table_container)
    expect(table).to_contain_text("apple")
    expect(table).to_contain_text("banana")
    page.goto(f"{base_url}/ledger?view=upcoming&{window}&category_id={beta}")
    expect(table).not_to_contain_text("apple")
    expect(table).to_contain_text("banana")
    page.wait_for_function("typeof window.htmx === 'object'")
    with page.expect_response(
        lambda r: "/ledger/table" in r.url and f"category_id={beta}" in r.url
    ):
        page.evaluate("htmx.trigger(document.body, 'ledger-stale')")
    expect(table).not_to_contain_text("apple")
    expect(table).to_contain_text("banana")
    page.goto(f"{base_url}/ledger?view=upcoming&{window}&q=apple")
    expect(table).to_contain_text("apple")
    expect(table).not_to_contain_text("banana")
    _assert_no_include_warning(messages)


def test_upcoming_filter_bar_keeps_the_range_and_updates_export(
    live_server: tuple[str, Path], page: Page
) -> None:
    """Changing a field of the Upcoming filter bar swaps the rows in the same range (T-LU16)."""
    base_url, db_path = live_server
    messages: list[str] = []
    page.on("console", lambda m: messages.append(m.text))
    beta = _seed_planned_and_recurring(base_url, db_path, page)
    page.goto(f"{base_url}/ledger?view=upcoming&from=2026-02-01&to=2026-02-28")
    page.wait_for_function("typeof window.htmx === 'object'")
    table = to_playwright(page, ledger.table_container)
    expect(table).to_contain_text("apple")
    with page.expect_response(
        lambda r: (
            "/ledger/table" in r.url
            and f"category_id={beta}" in r.url
            and "from=2026-02-01" in r.url
        )
    ):
        to_playwright(page, ledger.filter_category).select_option(beta)
    expect(table).not_to_contain_text("apple")
    expect(table).to_contain_text("banana")
    expect(page).to_have_url(
        re.compile(rf"/ledger\?view=upcoming&from=2026-02-01&to=2026-02-28&category_id={beta}$")
    )
    csv = to_playwright(page, ledger.export_menu).get_by_role(
        "menuitem", name="export as csv", include_hidden=True
    )
    expect(csv).to_have_attribute(
        "href", f"/upcoming/export?from=2026-02-01&to=2026-02-28&category_id={beta}&format=csv"
    )
    with page.expect_response(lambda r: "q=zzz" in r.url and "from=2026-02-01" in r.url):
        to_playwright(page, ledger.filter_search).fill("zzz")
    expect(to_playwright(page, ledger.no_match)).to_contain_text("No matches for \u201czzz\u201d")
    _assert_no_include_warning(messages)
