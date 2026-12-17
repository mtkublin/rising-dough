"""Plan > Rules: saving a rule from the dialog refreshes the hero figure and count (#753)."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.e2e.journeys._world import World
from tests.e2e.ui_actions import choose_account, choose_category, fill_stable, save_entry
from tests.ui_map import entries, plan_rules
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e


def test_new_rule_updates_hero_figure_and_count_without_reload(world: World) -> None:
    account = world.account("Checking")
    category = world.category("Rent")
    world.rule(account, category, "100.00", "first-rule")
    world.goto("/plan/rules")
    hero = world.find(plan_rules.hero)
    expect(hero).to_contain_text("100.00")
    expect(hero).to_contain_text("1 rule ")

    world.find(role("link", "+ new rule", exact=True)).click()
    expect(world.find(entries.dialog)).to_be_visible()
    choose_category(world.page, "Rent")
    choose_account(world.page, "Checking")
    fill_stable(world.find(entries.hero_amount), "40.00")
    fill_stable(world.find(entries.field_note.inside(entries.dialog)), "second-rule")
    save_entry(world.page, "repeats")
    expect(world.find(entries.dialog)).to_have_count(0)

    expect(hero).to_contain_text("140.00")
    expect(hero).to_contain_text("2 rules")
    expect(
        world.find(
            plan_rules.row(
                world.scalar(
                    "SELECT id FROM recurring_rules WHERE default_description = 'second-rule'"
                )
            )
        )
    ).to_be_visible()
