# Visual audit: Starter card in Settings → Preferences (T-GS19b, #301)

Re-audit after the UI-review RETURN, skill frontend-visual-audit, scratch copy of demo.sqlite, route `/settings?tab=prefs`.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each cell, states on / invalid (empty name) / saved toast / off: horizontalScroll=0, overflowingElements=0, duplicateIds=0, requestFailures=0. consoleErrors=0 except Chrome's own "Failed to load resource: 422" line after the empty-name save (expected).

- Step 3b: the form is the one `hx-target` (outerHTML) and matches 1 element after every swap. A 422 re-renders it with `▲ Name must be 1–24 characters.`, `aria-invalid="true"` and the typed text; a save answers 200 with the clean form (error and aria-invalid gone, name row added or removed at once) and the `Starter saved` toast (HX-Trigger). Off render: no name field, stored name in a hidden input. No arithmetic, `float` or money; no inline style or script.
- Layout follows the handoff: caption and the note in the switch line, the name as a second setting line (right at 1440/1024, stacked at 375).

Sequences re-checked at 1440 light after the fix (round 3): invalid then valid save leaves 0 error lines, no aria-invalid, toast `Starter saved`; hide removes the name row, show restores it; 1 `#starter-form` throughout.

Keyboard (round 4, 1440 light and 375 dark): Enter in the name field saves in place (toast `Starter saved`, no navigation); two arrow presses toggle hidden then shown with focus kept on the radio (stable ids `starter-show-on/off`) and the name row removed then restored. Without JS, Enter posts normally: 303 to the page, or the full page with the error on a bad name.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/settings/preferences--starter-off.html,docs/design/goals-starter/pages/settings/preferences.html
CHECK-UI: PASS
ROUTES: /settings?tab=prefs[invalid>valid, hide>show, Enter, arrow keys] x 1440 light, 375 dark (a7ce6a20)
FINDINGS:
  - closed: stale error after save, toast case
  - RETURN UX Enter in name @ 1440 light: native POST, browser lands on the bare unstyled fragment at /settings/preferences/starter (enter__1440__light.png; starter-form.html hx-trigger)
  - RETURN a11y arrow keys on shown/hidden @ both: outerHTML swap drops focus to body; radios need ids (starter-form.html:21-30)
SUGGESTIONS: forced 404/409 show nothing
VERDICT: RETURN
