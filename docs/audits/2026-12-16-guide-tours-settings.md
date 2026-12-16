# Visual audit: Settings page tours (#352)

Re-sweep at 85978c09 (skill run, scratch DB, admin plus member): prefs (starter on/off), fx (empty, with rates), security, users, feedback (empty, with report) x 1440/1024/375 x light/dark, every line focused. Five signals 0 on all 312 captures (the member's deliberate 404 on `/settings/users` excluded). With the tour open, layout equals the no-tour baseline for every element (feedback status pill keeps its box); every focused visible slot, fx slots 1 and 2 at 375 included, is fully visible and clear of card, header and tab bar; spotlight hugs the slot; badges whole; done returns to the exact URL; the tour writes nothing. Step 3b: no arithmetic added, hx targets unique. No findings.

Screenshots: scratchpad `a352/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (hints: guide handoff parts)
ROUTES: prefs[starter on/off], fx[empty, rates], security, users, feedback[empty, report], member x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /settings/users[focus 1, 2] @ 1440 and 1024, light and dark: the "+ add user" and "+ invite by email" slots sit 8 px apart, so the slot 2 box covers the right half of badge 1 and crosses ring 1. The number that ties line 1 to its slot is half washed out (users-focus1__light-1440.png, users-focus1__dark-1440.png, users-rest__light-1024.png; pages/settings/users.html:21-31, settings.css:222).
  - closed: heading pins in place of whole sections, slots that depend on state, and the corner pin covering the users ⋮ are PR #734 Design deviations. The intent is kept: each line still points at its section.
SUGGESTIONS:
  - fx @375: badges 1 and 2 cover "PLN" and a digit of the wrapped date (container fix #357).
VERDICT: RETURN
