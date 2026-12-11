"""Feedback surface against the handoff markup (``docs/design/feedback/pages/feedback/``; T-FB06).

Same names as ``tests.ui_map.feedback`` (the dialog's ids, labels and roles are the package's),
plus the help-menu rows and the "your reports" page names, which resolve on the package pages only.
"""

from __future__ import annotations

from tests.ui_map import feedback as _app
from tests.ui_map.locator import by_id, role

dialog = _app.dialog
heading = _app.heading
close = _app.close
type_bug = _app.type_bug
type_feature = _app.type_feature
title = _app.title
where = _app.where
where_options = by_id("fb-where-lb")  # the package's listbox; options are rendered when open
details = _app.details
public_notice = _app.public_notice
attach = _app.attach
attach_hint = _app.attach_hint
send = _app.send
retry = _app.retry
discard_dialog = _app.discard_dialog

# --- help menu (every package page: the topbar "?" menu; hidden until opened) ---
help_menu = by_id("help-menu")
help_row_shortcuts = role("menuitem", "keyboard shortcuts").inside(help_menu)
help_row_feedback = role("menuitem", "send feedback").inside(help_menu)
help_row_reports = role("menuitem", "your reports").inside(help_menu)

# --- "your reports" (pages reports, reports--detail, reports--empty, reports--unreachable) ---
reports_page_heading = role("heading", "Feedback", level=1)
reports_heading = by_id("rep-h")
reports_list = role("list").inside(role("region", "Feedback reports"))
report_rows = role("link").inside(reports_list)
report_dialog = by_id("report")  # detail page only
report_dialog_heading = by_id("rep-d-h")
reports_send_feedback = role("link", "[ send feedback ]")  # empty state call to action
reports_try_again = role("link", "try again")  # unreachable state
