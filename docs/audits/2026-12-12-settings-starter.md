# Visual audit: Starter card in Settings → Preferences (T-GS19b, #301)

Re-audit after the UI-review RETURN, skill frontend-visual-audit, scratch copy of demo.sqlite, route `/settings?tab=prefs`.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each cell, states on / invalid (empty name) / saved toast / off: horizontalScroll=0, overflowingElements=0, duplicateIds=0, requestFailures=0. consoleErrors=0 except Chrome's own "Failed to load resource: 422" line after the empty-name save (expected).

- Step 3b: the form is the one `hx-target` (outerHTML) and matches 1 element after every swap. A 422 re-renders it with `▲ Name must be 1–24 characters.`, `aria-invalid="true"` and the typed text; a save fires the `starter saved` toast (HX-Trigger, no swap). Off render: no name field, stored name in a hidden input. No arithmetic, `float` or money; no inline style or script.
- Layout follows the handoff: caption and the note in the switch line, the name as a second setting line (right at 1440/1024, stacked at 375).

Findings: none.

## UI review
Superseded by the re-audit above, re-review pending (verdict below is the first round).
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/settings/preferences--starter-off.html,docs/design/goals-starter/pages/settings/preferences.html
CHECK-UI: PASS
ROUTES: /settings?tab=prefs[on, invalid, saved, off] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN UX invalid @ all: 422 is muted `starter_name:` text, no ▲ or aria-invalid; want 422 form fragment with rd-field__error (settings.py:75)
  - RETURN UX saved @ all: `ok`; want a "saved" toast (settings.py:76)
  - RETURN handoff on @ all: note and name rows not laid out as drawn, undeclared (preferences.html:52-85)
SUGGESTIONS: none
VERDICT: RETURN
