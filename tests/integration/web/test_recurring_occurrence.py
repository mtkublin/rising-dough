"""Skip and promote are tied to the occurrence the user saw (T-MT13, ADR-0038)."""

from __future__ import annotations

import json
from datetime import date, timedelta

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import NewRecurringOverride, NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
)
from tests.ui_map import _html, edit_dialogs, entries, errors, ledger, today
from tests.ui_map.locator import by_id

USER_ID = 1
_HTMX = {"HX-Request": "true"}


def _rule(
    settings: Settings,
    *,
    start: date,
    direction: Direction = Direction.EXPENSE,
    override: bool = False,
    anchor: bool = False,
) -> int:
    conn = get_connection(settings)
    try:
        acc = accounts_repo.create(conn, USER_ID, NewAccount(name="Main", currency="PLN"))
        cat = categories_repo.create(conn, USER_ID, NewCategory(name="Pay", direction=direction))
        rule = recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=start,
                category_id=cat.id,
                account_id=acc.id,
                default_amount=50_000,
                default_description="Pay",
            ),
        )
        if override:
            recurring_repo.upsert_override(
                conn,
                USER_ID,
                NewRecurringOverride(
                    rule_id=rule.id,
                    occurrence_date=start,
                    state=OverrideState.OVERRIDDEN,
                    amount_override=900_000,
                ),
            )
        if anchor:
            groceries = categories_repo.create(
                conn, USER_ID, NewCategory(name="Groceries", direction=Direction.EXPENSE)
            )
            budgets_repo.set_default(
                conn, USER_ID, NewBudgetDefault(category_id=groceries.id, amount=100_000)
            )
            preferences_repo.upsert(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID, str(cat.id))
        return rule.id
    finally:
        conn.close()


def _next_due(settings: Settings, rule_id: int) -> date:
    conn = get_connection(settings)
    try:
        rule = recurring_repo.find_rule(conn, USER_ID, rule_id)
        assert rule is not None
        return rule.next_due
    finally:
        conn.close()


def test_stale_skip_is_refused_with_a_toast_and_changes_nothing(
    client: TestClient, _migrated: Settings
) -> None:
    due = clock.today_local(_migrated) + timedelta(days=3)
    rule_id = _rule(_migrated, start=due)
    url = f"/recurring/{rule_id}/skip-next?occurrence_date={due.isoformat()}"

    first = client.post(url)
    assert first.status_code == 200
    following = _next_due(_migrated, rule_id)
    assert following > due

    second = client.post(url, headers=_HTMX)
    assert second.status_code == 409
    # One message only: the server's own flash, no toast and no generic client-side banner.
    # The stale events refetch the Today and Ledger lists: the handled row is gone without a reload.
    assert set(json.loads(second.headers["HX-Trigger"])) == {
        "ledger-stale",
        "forecast-stale",
        "budget-stale",
    }
    assert second.headers["HX-Reswap"] == "none"
    assert _html.text_of(second.text, errors.alert) == (
        f"\u25b2 {_display(due)} is already handled; next occurrence is {_display(following)}"
    )
    assert due.isoformat() not in second.text
    assert following.isoformat() not in second.text
    assert _next_due(_migrated, rule_id) == following


def _display(day: date) -> str:
    return f"{day.day:02d} {day.strftime('%b').upper()}"


def test_stale_promote_is_refused_and_creates_no_transaction(
    client: TestClient, _migrated: Settings
) -> None:
    due = clock.today_local(_migrated) + timedelta(days=3)
    rule_id = _rule(_migrated, start=due)
    url = f"/recurring/{rule_id}/promote?occurrence_date={due.isoformat()}"

    assert client.post(url, data={}).status_code == 200
    following = _next_due(_migrated, rule_id)
    stale = client.post(url, data={}, headers=_HTMX)
    assert stale.status_code == 422
    assert _next_due(_migrated, rule_id) == following
    # The dialog reloads for the next occurrence: its promote form is bound to that date.
    form = _html.resolve_one(stale.text, entries.promote_amount).find_parent("form")
    assert form is not None
    assert (
        form.get("hx-post")
        == f"/recurring/{rule_id}/promote?occurrence_date={following.isoformat()}"
    )
    assert f"{_display(due)} is already handled" in _html.page_text(stale.text)
    conn = get_connection(_migrated)
    try:
        count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    finally:
        conn.close()
    assert count == 1


def test_today_skip_names_the_date_and_asks_first(client: TestClient, _migrated: Settings) -> None:
    due = clock.today_local(_migrated) + timedelta(days=3)
    rule_id = _rule(_migrated, start=due, override=True)
    html = client.get("/today/upcoming").text
    actions = ledger.menu_actions(html, today.upcoming_recurring(rule_id))
    skip = actions["skip"]
    assert skip.get("hx-confirm") == f"Skip {_display(due)}? Its override is removed."
    assert skip.get("hx-disabled-elt") == "this"
    assert (
        skip.get("hx-post") == f"/recurring/{rule_id}/skip-next?occurrence_date={due.isoformat()}"
    )
    remove_url = f"/recurring/{rule_id}/overrides/new?occurrence_date={due.isoformat()}&remove=1"
    remove = actions["remove override"]
    assert remove.get("hx-get") == remove_url
    assert remove.get("hx-target") == "#modal-root"
    assert remove.get("hx-post") is None
    dialog = client.get(remove_url, headers=_HTMX)
    assert dialog.status_code == 200
    scope = edit_dialogs.remove_dialog()
    text = _html.all_text(dialog.text, scope)
    assert "Remove override?" in text
    form = _html.resolve_one(dialog.text, scope).find("form")
    assert form is not None
    assert form.get("hx-post") == f"/recurring/{rule_id}/overrides/{due.isoformat()}/delete"


def test_today_skip_without_override_offers_no_remove(
    client: TestClient, _migrated: Settings
) -> None:
    due = clock.today_local(_migrated) + timedelta(days=3)
    rule_id = _rule(_migrated, start=due)
    html = client.get("/today/upcoming").text
    actions = ledger.menu_actions(html, today.upcoming_recurring(rule_id))
    assert actions["skip"].get("hx-confirm") == f"Skip {_display(due)}?"
    assert "remove override" not in actions


def test_removing_the_override_keeps_the_occurrence_due(
    client: TestClient, _migrated: Settings
) -> None:
    due = clock.today_local(_migrated) + timedelta(days=31)
    rule_id = _rule(_migrated, start=due, direction=Direction.INCOME, override=True, anchor=True)

    removed = client.post(f"/recurring/{rule_id}/overrides/{due.isoformat()}/delete")
    assert removed.status_code == 200
    assert _next_due(_migrated, rule_id) == due
    hero = _html.text_of(client.get("/today").text, by_id("today-hero"))
    assert "31 days until next income" in hero
