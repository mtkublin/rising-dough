"""Feedback dialog (T-FB21, design package docs/design/feedback/pages/feedback/)."""

from __future__ import annotations

from tests.ui_map.locator import by_id, label, role

dialog = by_id("feedback")
heading = by_id("fb-h")
close = role("button", "Close").inside(dialog)

type_bug = role("radio", "bug report").inside(dialog)
type_feature = role("radio", "feature request").inside(dialog)
title = label("title", exact=True).inside(dialog)
where = role("combobox", "where").inside(dialog)
where_options = by_id("fb-opt-", prefix=True)  # the list is hidden until opened
where_list = by_id("fb-where-lb")
details = label("details", exact=True).inside(dialog)
public_notice = by_id("fb-public")
attach = label("attach this page", exact=True).inside(dialog)
attach_hint = by_id("fb-attach-hint")
send = role("button", "[ send ]").inside(dialog)
retry = role("button", "retry").inside(dialog)

discard_dialog = by_id("fb-discard")
discard_confirm = role("button", "discard").inside(discard_dialog)
keep_writing = role("button", "keep writing").inside(discard_dialog)

location = by_id("fb-location")  # the hidden field the where combobox writes
title_error = by_id("fb-title-err")
details_error = by_id("fb-desc-err")
where_error = by_id("fb-where-err")
alert = role("alert").inside(dialog)
where_sheet = by_id("fb-where-sheet")
where_search = role("combobox", "where in the app").inside(where_sheet)
where_sheet_options = by_id("fb-wopt-", prefix=True)
where_cancel = role("button", "cancel").inside(where_sheet)
toast = by_id("toast-root")
toast_view = role("link", "view").inside(toast)
sent_toast = role("status").inside(toast)
