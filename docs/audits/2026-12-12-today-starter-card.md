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
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/today--dormant.html,docs/design/goals-starter/pages/today/today.html (also read: today--covered, today--starter-hidden, checkin-undo, checkin-undo--earlier, specs/starter-checkin-undo.md, COPY-DECK.md)
CHECK-UI: PASS (HINT new-component .rd-levi, new-template x4: covered by the goals-starter handoff)
ROUTES: /today[open, checked-in, undone, earlier-covered, earlier-reload, forced-404/409/500, ledger-covered, ledger-yesterday, dormant, dormant-checked-in, renamed, renamed-earlier, hidden] x 1440/1024/375 x light/dark; regression /ledger, /settings, /settings?tab=prefs. Reviewer run at 64952d0e: 0 horizontal scroll, 0 overflow, 0 duplicate ids, 0 console errors (3 provoked), 0 request failures. Screenshots: scratchpad uirev/out (crops `*-card.png`), handoff renders uirev/ref.
Earlier findings verified fixed: the starter-changed refetch carries no live region (GET /starter/checkins/control, live=None; the POST still announces "Saturday's covered."); a ledger day reads "Last fed: logged, yesterday." (5b-ledger-yesterday).
FINDINGS:
  - RETURN handoff /today[all states] @ 1440 and 1024 light/dark: the Levi card and the Goals card are two stacked full-width panel sections; the handoff draws one band (rd-gsummary) with Levi and Goals side by side at 1440 and 1024 (one column at 375). Deviation 4 says "Layout matches at all widths", which is not what renders, so the difference is undocumented. Either lay them side by side or list it as a deviation with a reason (uirev/out/1440-light-1-open.png, uirev/out/1024-light-1-open.png vs uirev/ref/1440-light-today.png, uirev/ref/1024-light-today-card.png; pages/today/index.html:66-67, fragments/today/starter-card.html:7)
  - RETURN handoff / design system /today[open, checked-in, earlier-covered, dormant] @ 1440/1024/375 light/dark: `rd-btn--link` has no rule in the app CSS (only the handoff's starter.css:33 defines it), so "nothing on <weekday>?" and "undo" render as full 44 px outlined pills with the same weight as "[ nothing to log today ]". The handoff and the check-in spec draw them as small muted underlined links; two equal pills also break the one-primary-action rule (uirev/out/1440-light-1-open-card.png, 1440-light-2-checked-in-card.png, 1440-dark-4-earlier-covered-card.png; fragments/starter/checkin-control.html:17, :30, :37)
  - RETURN handoff /today[dormant] @ 1440/1024/375 light/dark: the dormant card shows "nothing on saturday?" next to the primary button; today--dormant draws the primary "[ nothing to log today ]" only. Not a listed deviation (uirev/out/1440-light-6-dormant-card.png, 1440-dark-6-dormant-card.png vs uirev/ref/1440-light-today--dormant-card.png; fragments/starter/checkin-control.html:35-41)
  - ESCALATE handoff / requirements /today[dormant-checked-in] @ all widths and themes: by S1.3 a "nothing to log" check-in counts only with a real ledger entry in the 13 days before, and dormant means no event for 14 days, so the dormant card's primary action can never wake Levi. After it the card reads "Levi's napping. Log something, or check in, to wake it up." next to "✓ today's covered · Last fed: checked in, just now.", and Levi stays dormant; the handoff flow goes from dormant to covered/rising. The same hard-coded "Last fed: checked in, just now." shows when the check-in did not feed (sleepy demo: the drawer's newest feed stays "saved towards a goal, 11 dec"). Question for the operator and designer: should a check-in wake a dormant starter, or should the dormant copy and action change? (uirev/out/1440-light-6b-dormant-woken-card.png, 1440-light-2-checked-in-card.png; fragments/starter/checkin-control.html:13)
SUGGESTIONS:
  - "nothing on <weekday>?" is offered even when yesterday is already covered (manual check-in or ledger entries); after a reload Saturday, already checked in, is offered again (uirev/out/1440-light-4a-earlier-reload-card.png). Hide it when yesterday is covered.
  - The handoff top bar draws the Levi badge; the app's /today top bar has none. Out of this item's scope; confirm it is tracked.
  - Probe note: the invalid-name step of the reviewer script typed 60 characters into a maxlength=24 field, so no 422 was sent; the auditor's empty-name check stands.
VERDICT: RETURN
