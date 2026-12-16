# Visual audit: Settings page tours (#352)

Re-sweep at 85978c09 (skill run, scratch DB, admin plus member): prefs (starter on/off), fx (empty, with rates), security, users, feedback (empty, with report) x 1440/1024/375 x light/dark, every line focused. Five signals 0 on all 312 captures (the member's deliberate 404 on `/settings/users` excluded). With the tour open, layout equals the no-tour baseline for every element (feedback status pill keeps its box); every focused visible slot, fx slots 1 and 2 at 375 included, is fully visible and clear of card, header and tab bar; spotlight hugs the slot; badges whole; done returns to the exact URL; the tour writes nothing. Step 3b: no arithmetic added, hx targets unique. No findings.

Screenshots: scratchpad `a352/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (hints: guide handoff parts)
ROUTES: users[rest, focus 1-2, hover line/slot 1-2] x 1440/1024/375 x light/dark; ledger upcoming[rest, focus 3-4] x 1440 x light/dark. Diagnostics 0; no layout shift; boxes hug slots.
FINDINGS:
  - RETURN handoff /ledger?view=upcoming[focus 3, 4] @ 1440 light, dark: the per-box mask cuts each ring where boxes overlap; ring 3 loses its top and right, ring 4 its top and left, badge 3 is half veiled (upcoming-focus3__light-1440, upcoming-focus4__dark-1440; guide-spotlight.js:84-91).
  - RETURN handoff /settings/users[focus 2, hover 2] @ 1440, 1024 light, dark: badge 1 is half veiled, half lit (users-focus2__light-1440, users-focus2__dark-1024; guide-spotlight.js:84-91).
  - closed: heading pins, state slots and the users corner pin are PR #734 Design deviations.
SUGGESTIONS:
  - fx @375: badges 1 and 2 cover "PLN" and a date digit (#357).
VERDICT: RETURN
