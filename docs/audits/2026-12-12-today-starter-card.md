# Visual audit: Today starter card and check-in (T-GS17, #181)

Skill frontend-visual-audit at eeca740b. Scratch copy of demo.sqlite (migrated, login user set), uvicorn on a free port per run, Chromium via Playwright, run under the heavy lock. 6 runs (1440, 1024, 375 x light, dark), each on a fresh DB copy. The clock crossed midnight Warsaw during the session, so the "earlier day" reads friday in the first runs and saturday in the last; no effect on results.

Routes: `/today` (all states), regression sweep `/ledger`, `/settings`, `/settings?tab=prefs`.

States per viewport and theme: open ("[ nothing to log today ]", "nothing on <weekday>?"); after check-in; after undo; earlier day covered; covered by the ledger (transaction dated today); dormant (all ledger and goal rows soft deleted plus `welcomed_at=2026-01-01`, since the demo data keeps Levi sleepy otherwise); dormant then check-in; renamed to Bob; hidden; forced 404/409/500 on the check-in; empty name (422) and forced 500 on the preferences save.

| Route | 1440 | 1024 | 375 |
|-------|------|------|-----|
| /today, 12 states | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings, /settings?tab=prefs | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark. Duplicate ids were measured after every HTMX swap. Exception: the forced 404/409/500 answers each log one Chrome "Failed to load resource" console line (3 per run), excluded as provoked.

Step 3b:
- `#starter-art`, `#starter-label`, `#starter-line`, `#starter-live`, `#starter-checkin` each match exactly 1 element in every state and after every swap; hidden state has 0 card markup.
- Check-in: live region "Today's covered.", focus on undo, last-fed line "Last fed: checked in, just now."; undo: live region "Check-in undone.", focus on the open button. Ledger-covered: "Logged, Levi's fed.", no undo. Dormant: "○ dormant", wake hint, primary button, after a check-in the card keeps the label "dormant" (observed, live region "Today's covered."). Renamed: heading "Bob".
- Failing saves are visible: forced 404, 409, 500 on the check-in each show the flash ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side...") and leave the open control; empty name shows "Name must be 1-24 characters." under the field (1440 light, 375 dark); forced 500 on the preferences save shows the flash.
- No `float`, division, multiplication or `set` in the touched templates (rg). No money on the card. Dates go through `date_fmt`.
- Rendered weekday and state text equal the service values on the same DB.

Stylesheet transfer on /today (Lighthouse budget 51200 bytes, `tests/perf/lighthouserc.json`): app.bundle.css 204401 raw / 38214 gzip, overrides.css 9297 / 3553, starter-motion.css 9830 / 2040. Total 223528 raw, 43807 gzip: gzip is 7393 bytes under the budget; the dev server sends uncompressed (225129 on the wire), so the budget holds only with compression, as in prod.

## Design deviations
1. The "Last fed" sentence sits beside the covered pill instead of inside the paragraph (handoff today--covered). Accepted: same words, still one muted span.
2. "Last fed" says "no-spend day" only for a manual check-in without a ledger entry; a ledger day says "logged" (COPY-DECK has no separate last-fed wording, "Logged, Levi's fed." is its ledger line). The check-in line "Last fed: checked in, just now." shows only when the check-in recorded a feed.
3. The covered card shows the muted last-fed line beside the pill (see 1).
4. The Levi card and the Goals card are two rd-panel-section blocks in one grid band (`.rd-today-summary`, page-scoped starter-motion.css): side by side from 56rem, stacked below. The handoff's `rd-gsummary` is one panel; each card keeps its own panel here. rd-levi rules and rd-btn--link are page-scoped, not in the bundle.
5. D-DORMANT: the dormant card shows no check-in controls and its primary action is "[ log something ]", which opens the new-entry dialog. Reason: S1.3 says a "nothing to log" check-in can never wake a dormant starter, so offering it would be a button that does nothing. Copy: "Levi's napping. Log something to wake it up." (COPY-DECK and today--dormant say "Log something, or check in, to wake it up."; "or check in" dropped for the same reason).
6. "nothing on <weekday>?" is hidden once yesterday is covered (check-in or entry).

Findings:
- Behavior / a11y, 1440, 1024, 375, both themes: after "nothing on <weekday>?" the POST returns "<Weekday>'s covered." in `#starter-live`, then the `starter-changed` refetch (GET /starter/checkins/control, sent without `?acted=`, because the swapped-out control had no `earlier`) rewrites the live region to "Check-in undone." The control shows "✓ <weekday>'s covered" and undo, so a screen reader hears the wrong announcement. Fix: the refetch must not announce (oob only on mutations) or carry the acted day. Screenshot: 1440-light-4-earlier-covered.png. Triaged to the implementer.
- No layout, overflow, duplicate-id, console or request findings.

Screenshots (viewed 1440 light dormant, 375 dark earlier-covered): scratchpad T-GS17/out, 126 PNGs. Card reads cleanly at 375, undo and open button wrap without overflow; dormant primary button is distinct; both themes legible.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/today--dormant.html,docs/design/goals-starter/pages/today/today.html (also read: today--covered, checkin-undo, checkin-undo--earlier, specs/starter-checkin-undo.md, COPY-DECK.md)
CHECK-UI: PASS (re-run at 90333782; HINT new-component .rd-levi and 4 new templates are covered by the goals-starter handoff)
ROUTES: /today[open, covered, covered-fed, undone, earlier-day, earlier-reload, ledger-covered, ledger-yesterday, dormant, dormant-log-dialog] x 1440/1024/375 x light/dark. Re-review at ccd3c077: 0 horizontal scroll, 0 overflow, 0 duplicate ids, 0 request failures; the only console line is a 422 from the probe's incomplete new-entry form ("Pick a category" shows). Screenshots: scratchpad uirev2/out (band crops `*-band.png`).
Fixed since the first review (6782360e): the band puts Levi beside Goals at 1440 and 1024 (cards 616/616 px and 464/464 px, Levi text 437 and 296 px wide, enough for the line and both controls) and stacks them at 375; "nothing on <weekday>?" and "undo" are 12 px underlined links (still 44 px tall); the dormant card has no check-in controls; "Last fed: checked in, just now." shows only when the check-in fed (5c-covered-fed) and not otherwise (2-covered); "nothing on <weekday>?" hides once yesterday is covered (4a-earlier-reload, 5b-ledger-yesterday). The refetch still never announces.
FINDINGS:
  - RETURN handoff / visual /today[all states] @ 1440 and 1024 light/dark: the two cards are separate panels in a grid with a 48 px gap and `align-items: start`. The page background shows as a strip between the panels and under the shorter one, so the panel band has a hole with ragged edges. The handoff draws one continuous panel; deviation 4 lists the separate panels but not this gap. Fix: give the band the panel surface (or stretch the cards and drop the column gap onto the panel padding) (uirev2/out/1440-light-6-dormant.png, 1440-dark-4-earlier-band.png, 1024-dark-5c-covered-fed-band.png; static/rd/css/components/starter-motion.css:159-162)
  - ESCALATE handoff /today[dormant] @ all widths and themes: deviation 5 (D-DORMANT) replaces the handoff's dormant action "[ nothing to log today ]" with "[ log something ]", which opens the new-entry dialog, and drops "or check in" from the copy. The S1.3 reason is sound, but this changes what the user can do on the card, so it is the operator's or designer's call. The orchestrator decided it; no operator answer is quoted yet. Question: accept D-DORMANT (and update today--dormant and COPY-DECK), or redesign the dormant card? (uirev2/out/1440-light-6-dormant.png, 375-dark-6-dormant.png; fragments/starter/checkin-control.html:11-18)
SUGGESTIONS:
  - Not verified: whether Levi wakes and the card refreshes after a real entry saved from the "[ log something ]" dialog. The probe's form lacked a category, so it got the 422. Worth one e2e check (the starter-changed refetch from ledger edits, T-GS15e).
  - The handoff top bar draws the Levi badge; /today has none. Out of this item's scope; confirm it is tracked.
VERDICT: RETURN
