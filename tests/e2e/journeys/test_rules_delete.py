"""Plan > Rules: delete a rule from its row menu and the confirm dialog (T-LU24)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.ui_map import plan_rules, rd_dialogs, rd_shell
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e


def test_delete_a_rule_removes_its_row(world: World) -> None:
    account = world.account()
    category = world.category("Rent")
    keep = world.rule(account, category, "100.00", "keep-rule")
    gone = world.rule(account, category, "200.00", "gone-rule")
    world.goto("/plan/rules")
    row = plan_rules.row(gone)
    expect(world.find(row)).to_contain_text("gone-rule")

    world.find(role("button", "Row menu").inside(row)).click()
    world.find(role("menuitem", "delete", exact=True).inside(row)).click()
    dialog = rd_dialogs.alert_dialog("Delete rule gone-rule?")
    expect(world.find(dialog)).to_be_visible()
    world.find(role("button", "delete rule").inside(dialog)).click()

    expect(world.find(row)).to_have_count(0)
    expect(world.find(rd_shell.toast_root)).to_contain_text("Rule gone-rule deleted")
    expect(world.find(plan_rules.row(keep))).to_contain_text("keep-rule")
    assert world.scalar("SELECT deleted_at FROM recurring_rules WHERE id = ?", (gone,))
    assert world.audit_ops("recurring_rule", gone) == ["create", "delete"]
    assert world.scalar("SELECT deleted_at FROM recurring_rules WHERE id = ?", (keep,)) is None
