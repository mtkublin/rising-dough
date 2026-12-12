# Visual audit: Starter card in Settings → Preferences (T-GS19b, #301)

Re-audit after the UI-review RETURN, skill frontend-visual-audit, scratch copy of demo.sqlite, route `/settings?tab=prefs`.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each cell, states on / invalid (empty name) / saved toast / off: horizontalScroll=0, overflowingElements=0, duplicateIds=0, requestFailures=0. consoleErrors=0 except Chrome's own "Failed to load resource: 422" line after the empty-name save (expected).

- Step 3b: the form is the one `hx-target` (outerHTML) and matches 1 element after every swap. A 422 re-renders it with `▲ Name must be 1–24 characters.`, `aria-invalid="true"` and the typed text; a save answers 200 with the clean form (error and aria-invalid gone, name row added or removed at once) and the `Starter saved` toast (HX-Trigger). Off render: no name field, stored name in a hidden input. No arithmetic, `float` or money; no inline style or script.
- Layout follows the handoff: caption and the note in the switch line, the name as a second setting line (right at 1440/1024, stacked at 375).

Sequences re-checked at 1440 light after the fix (round 3): invalid then valid save leaves 0 error lines, no aria-invalid, toast `Starter saved`; hide removes the name row, show restores it; 1 `#starter-form` throughout.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/settings/preferences--starter-off.html,docs/design/goals-starter/pages/settings/preferences.html
CHECK-UI: PASS
ROUTES: /settings?tab=prefs[on, invalid, saved, off] x 1440/1024/375 x light/dark (368a399c)
FINDINGS:
  - closed: 422 ▲ field error, toast, handoff layout
  - RETURN UX saved @ all: after a 422, a valid save keeps the ▲ error and aria-invalid beside the toast (HX-Reswap none); answer 200 with the clean form (saved__1440__light.png, settings.py:90)
  - RETURN copy saved: "starter saved"; toasts are sentence case ("Snapshot saved"): "Starter saved" (settings.py:91)
SUGGESTIONS: forced 404/409 show nothing
VERDICT: RETURN
