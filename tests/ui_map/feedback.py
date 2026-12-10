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
details = label("details", exact=True).inside(dialog)
public_notice = by_id("fb-public")
attach = label("attach this page", exact=True).inside(dialog)
attach_hint = by_id("fb-attach-hint")
send = role("button", "[ send ]").inside(dialog)
retry = role("button", "retry").inside(dialog)

discard_dialog = by_id("fb-discard")
