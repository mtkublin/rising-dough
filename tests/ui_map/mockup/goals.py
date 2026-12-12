"""Goals surface against the handoff markup (``docs/design/goals-starter/pages/goals/``; T-GS06b).

Same names as ``tests.ui_map.goals``. The handoff has fixed sample goals and no row ids, so the
goal-parameterised builders keep their accessible names; the list and detail pages carry the
names below, the dialogs resolve on ``new.html`` and ``allocate.html``.
"""

from __future__ import annotations

from tests.ui_map import goals as _app
from tests.ui_map.locator import Locator, role

heading = _app.heading
goal_list = _app.goal_list
rows = _app.rows
new_goal = _app.new_goal


def goal_link(goal: str) -> Locator:
    return _app.goal_link(goal)


_MENU_DRAWN_FOR = "Vacation"  # the canvas draws one row menu: its trigger is a link to list--menu


def row_menu(goal: str) -> Locator:
    if goal == _MENU_DRAWN_FOR:
        return role("link", f"{goal} menu", exact=True)
    return _app.row_menu(goal)


def reorder_handle(goal: str) -> Locator:
    return _app.reorder_handle(goal)


detail_heading = _app.detail_heading
allocate = _app.allocate
release = _app.release
edit = _app.edit
archive = _app.archive
history_heading = _app.history_heading
history = _app.history
progress_bar = _app.progress_bar
held_in = _app.held_in
history_rows = _app.history_rows

new_dialog = _app.new_dialog
name = _app.name
target = _app.target
currency = _app.currency
deadline = _app.deadline
colour = _app.colour
note = _app.note

allocate_dialog = _app.allocate_dialog
from_account = _app.from_account
amount = _app.amount
date = _app.date
create_goal = _app.create_goal
allocate_submit = _app.allocate_submit

release_dialog = _app.release_dialog
back_to_account = _app.back_to_account
release_amount = _app.release_amount
release_submit = _app.release_submit
archive_dialog = _app.archive_dialog
archive_confirm = _app.archive_confirm

shelf = _app.shelf


def loaf(goal: str) -> Locator:
    return _app.loaf(goal)
