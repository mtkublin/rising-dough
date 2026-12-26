"""Goals surface: plan goals tab and goal detail (T-GS06b, package docs/design/goals-starter/).

Role / label / documented id only (ADR-0106 section 2). The app templates (T-GS06f) are built to
these names; ``tests.ui_map.mockup.goals`` resolves the same names over the handoff pages.
"""

from __future__ import annotations

import re as _re

from tests.ui_map.locator import Locator, by_id, label, role

# --- list (plan · goals tab) ---
heading = role("heading", "set aside for goals", level=1)
goal_list = role("list", "Goals, in your order", exact=True)
rows = role("listitem").inside(goal_list)
reorder_live = role(
    "status", "Goal order", exact=True
)  # the polite live region: "Vacation, position 2 of 4"
new_goal = role("link", "new goal")


def goal_link(goal: str) -> Locator:
    return role("link", goal).inside(goal_list)


def row_menu(goal: str) -> Locator:
    return role("button", f"{goal} menu", exact=True)


def reorder_handle(goal: str) -> Locator:
    return role("button", f"Reorder {goal}", exact=True)


# --- detail ---
detail_heading = by_id("hero-label")
allocate = role("link", _re.compile(r"allocate|set aside"))  # the mockup still says allocate
release = role("link", "release", exact=True)
edit = role("link", "edit", exact=True)
archive = role("link", "archive", exact=True)
history_heading = role("heading", "History")
history = role("region", "History")
progress_bar = role("img", "percent saved")  # the detail bar: "80 percent saved"
held_in = role("table")  # accounts the goal's money is held in
history_rows = role("listitem").inside(history)

# --- new goal dialog ---
new_dialog = role("dialog", "new goal")
name = label("name", exact=True).inside(new_dialog)
target = label("target", exact=True).inside(new_dialog)
currency = label("currency", exact=True).inside(new_dialog)
deadline = label("deadline").inside(new_dialog)
colour = role("group", "colour", exact=True).inside(new_dialog)  # swatch buttons in a fieldset
note = label("note").inside(new_dialog)

# --- allocate dialog ---
allocate_dialog = role("dialog", _re.compile(r"allocate|set aside"))
from_account = label("from account", exact=True).inside(allocate_dialog)
amount = label("amount").inside(allocate_dialog)
date = label("date", exact=True).inside(allocate_dialog)
create_goal = role("button", "create goal").inside(new_dialog)
allocate_submit = role("button", _re.compile(r"allocate|set aside")).inside(allocate_dialog)

# --- release and archive dialogs ---
release_dialog = role("dialog", "release")
back_to_account = label("back to account", exact=True).inside(release_dialog)
release_amount = label("amount").inside(release_dialog)
release_submit = role("button", "release").inside(release_dialog)
archive_dialog = role("alertdialog")  # "Set this goal down?" or "Archive <goal>?"
archive_confirm = role("button", "archive").inside(archive_dialog)

# --- bakery shelf (goals tab) ---
shelf = role("heading", "Bakery shelf")


def loaf(goal: str) -> Locator:
    return role("button", f"{goal}, reached")
