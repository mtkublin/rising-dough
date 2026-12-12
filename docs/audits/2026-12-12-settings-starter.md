# Visual audit: Starter card in Settings → Preferences (T-GS19b, #301)

Skill frontend-visual-audit, scratch copy of demo.sqlite, route `/settings?tab=prefs`.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each cell, states on / error (empty name saved) / off: horizontalScroll=0, overflowingElements=0, duplicateIds=0, requestFailures=0. consoleErrors=0 except the browser's own "Failed to load resource: 422" line after the empty-name save (expected).

- Step 3b: `#starter-status` (the one `hx-target`) matches exactly 1 element in every state. A 422 swaps the server text `starter_name: starter name must be 1-24 characters` into it (visible); the next valid save shows `ok`. Off render: no name field, stored name `Bob` kept in a hidden input. No arithmetic, `float` or money in the section; no inline style or script.
- Screenshots checked: card matches the handoff `preferences` / `preferences--starter-off` structure on the base card, setting line and radio-segmented parts, both themes.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/settings/preferences--starter-off.html,docs/design/goals-starter/pages/settings/preferences.html
CHECK-UI: PASS
ROUTES: /settings?tab=prefs[on, invalid, saved, off] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN UX invalid @ all: 422 is muted `starter_name:` text, no ▲ or aria-invalid; want 422 form fragment with rd-field__error (settings.py:75)
  - RETURN UX saved @ all: `ok`; want a "saved" toast (settings.py:76)
  - RETURN handoff on @ all: note and name rows not laid out as drawn, undeclared (preferences.html:52-85)
SUGGESTIONS: none
VERDICT: RETURN
