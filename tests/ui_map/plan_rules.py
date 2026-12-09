"""Plan > rules tab on the Rising Dough markup (T-LU20, canvas PlanRules).

The plan tabs live in ``plan_budget``; the empty and no-matches states are shared fragments.
"""

from __future__ import annotations

import re

from tests.ui_map import plan_budget
from tests.ui_map.locator import Locator, by_id, role

hero = by_id("rules-hero")
heading = role("heading", "recurring · per month", level=1)
panel = role("region", "Recurring rules", exact=True)

tab_links = role("link").inside(plan_budget.tabs)

# The filters (labels are the visible field names)
filters = role("search", "Filter recurring rules")
cadence_filter = role("combobox", "cadence", exact=True)
category_filter = role("combobox", "category", exact=True)
account_filter = role("combobox", "account", exact=True)
direction_filter = role("combobox", "direction", exact=True)

# The list: one row per rule (id ``rule-<id>``), one group row per cadence
table = role("table", "Recurring rules by cadence")
rule_rows = by_id("rule-", prefix=True)
group_headers = role("columnheader", re.compile(r"^(MONTHLY|QUARTERLY|YEARLY)$")).inside(table)
column_headers = role(
    "columnheader",
    re.compile(r"^(DAY|DESCRIPTION · ACCOUNT|CATEGORY|AMOUNT|NEXT|OVERRIDES|Actions)$"),
).inside(table)

# Link under the table to the ended and deleted rules on Recently deleted
ended_rules_link = role("link", "ended and deleted rules →", exact=True)


def row(rule_id: int) -> Locator:
    return by_id(f"rule-{rule_id}")
