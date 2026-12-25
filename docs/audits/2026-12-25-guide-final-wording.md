# Visual audit: guide final wording v5 (#785)

Scope: copy only. `web/guide_copy.py`, `guide_copy_steps.py`, `guide_copy_tours.py`, `guide_copy_overlay.py`, `guide_copy_types.py`, `guide_view.py`, `guide_entry.py`, `routers/guide.py`; no template, CSS or JS change. Handoff: wording v5 (`04-wording-proposal.md`, approved in review round 5) and `docs/design/specs/guide-rework-copy.md` (its "Waiting for #799" table). Reviewed at 13a937dd.

## Browser sweep (frontend-visual-audit, Chromium, light and dark)
Scratch DB: migrated copy of `data/demo.sqlite`, fresh review users (never `data/budget.sqlite`), server on 127.0.0.1:8785, today 2026-12-25. Walker user: start the guide, then each step open, do it by POST, the done card, `next`. Pay rule monthly from 28 dec, start on payday, rent rule, planned item 29 dec, budget 900.00, goal Holiday 2,000.00 with 200.00 set aside. Menu user: never started, then paused at step 3. Every state at 1440 and 375 in light and dark (375 with the peek opened), 1024 light spot checks. 224 captures.

| State (route) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
| --- | --- | --- | --- | --- | --- |
| ⋮ menu: never started, paused, finished (/today) | false | 0 | 0 | 0 | 0 |
| Paused notice (/today) | false | 0 | 0 | 0 | 0 |
| 1 account open, done (/accounts) | false | 0 | 0 | 0 | 0 |
| 2 accounts tour (/accounts) | false | 0 | 0 | 0 | 0 |
| 3 categories open, done (/settings?tab=categories) | false | 0 | 0 | 0 | 0 |
| 4 entry open, done (/ledger) | false | 0 | 0 | 0 | 0 |
| 5 transfer unavailable, open, done (/ledger) | false | 0 | 0 | 0 | 0 |
| 6 pay, 7 anchor, 8 bill, 9 planned: open and done (/ledger?view=upcoming) | false | 0 | 0 | 0 | 0 |
| 10 rules (/plan/rules) | false | 0 | 0 | 0 | 0 |
| 11 budget open, done; 12 one month; 13 ripple (/plan?tab=budget, forecast) | false | 0 | 0 | 0 | 0 |
| 14 goal open, done, done with set aside (/plan?tab=goals) | false | 0 | 0 | 0 | 0 |
| 15 today, finish card (/today) | false | 0 | 0 | 0 | 0 |
| Page tours: accounts, categories, ledger, upcoming, rules, budget, forecast, goals, today | false | 0 | 0 | 0 | 0 |
| Overlay tours: new entry, send feedback, starter drawer, paid by existing (opened from the dialog's tour link) | false | 0 | 0 | 0 | 0 |

No card leaves the viewport; no card text overflows its box. At 375 the peek's top line ends in an ellipsis (#776 design). Paid by existing was read at 375 and 1024 (at 1440 the running step card held the slot). Screenshots: `scratchpad/ur785/shots/<state>__<width>__<theme>.png` (`__open` = 375 peek opened); viewed: every 1440 light card's text, the 375 shots of steps 1, 2, 3, 4, 5, 15, the budget tour, the finish card and the new entry overlay, 1024 budget done, and the menu at 1440 and 375.

## Step 3b
No template changed, so no `hx-target`, arithmetic or `float` to check; the static guards cover the rest. Numbers on cards equal what was stored: `200.00 in Everyday is set aside for Holiday` (20000 minor posted), `How far you are toward 2,000.00 PLN` (target), finish row `a 900.00 budget` (default posted 900.00). Failed saves: not exercised (copy-only change).

## Round 3 sweep (2bb07490)
Fresh scratch DB (migrated `data/demo.sqlite` copy), walker user rev80, server 127.0.0.1:8785. States at 1440 and 375, light and dark, 1024 light spot checks: step 1 done (fed line), step 3 open and done, step 4 open, step 4 save failed (POST /transactions forced to 500 with the dialog open), step 11 done, step 14 done with and without set aside, step 15, page tours of categories, budget (also stepped to 3 of 3 and row 4 clicked) and today. 56 captures, `scratchpad/ur785r3/shots/`.

| State (route) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
| --- | --- | --- | --- | --- | --- |
| 1 done, 3 open and done, 4 open (/accounts, /settings?tab=categories, /ledger) | false | 0 | 0 | 0 | 0 |
| 4 save failed (/ledger, forced 500) | false | 0 | 0 | 0 (the forced 500 only) | 0 |
| 11 done, 14 done, 15 (/plan?tab=budget, /plan?tab=goals, /today) | false | 0 | 0 | 0 | 0 |
| Page tours: categories, budget, today | false | 0 | 0 | 0 | 0 |

Save failed: at 1440 the card shows `Not saved: the app couldn't reach the server. Try again; the step stays open.` beside the dialog's `▲ Something went wrong on our side. Try again.`; at 1024 and 375 the card folds to the `guide · 4 of 15` chip while the dialog is up (#780) and the dialog's error carries the message; the dialog stays open with the amount kept.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md (wording v5 `04-wording-proposal.md`, r5 `04f`)
CHECK-UI: PASS (colours, lengths, tokens)
ROUTES: /accounts[1 done], /settings?tab=categories[3 open, done; page tour], /ledger[4 open; 4 save failed], /plan?tab=budget[11 done; page tour, stepped to 3 of 3], /plan?tab=goals[14 done, set aside], /today[15; page tour] x 1440/1024/375 x light/dark
Round 2 findings re-checked, fixed: fed line `Jar on the counter · Levi is fed` (s01-account-done__375__dark.png); step 3 body `Press starter categories to start from a list, or add your own.` (s03-categories-open__1440__light.png); step 3 done shows three points under `three groups` (s03-categories-done__1440__dark.png); step 4 body without the phone sentence at every width (s04-entry-open__1440__light.png, __375__dark.png); SAVE_FAILED v5 text (s04-save-failed__1440__light.png); afford cut listed in "Differences from v5"; unrendered v5 states in the waiting table with owners #799, #805, #777; Categories tour carries `Income anchor.` as point 4 of 4.
FINDINGS:
  - RETURN UX /plan?tab=budget[page tour] @ 1440 light, 375 dark: the new `4 Scopes.` point can never be read. It shares slot 3, so the stepper counts `1 of 3`; at `3 of 3` only row 3 expands and `›` is disabled; clicking row 4 only focuses it. The text stays cut at `Scopes. Edit budget can cover every…` (tour-budget-slot3__1440__light.png, tour-budget-click4__1440__light.png, tour-budget__375__dark__open.png; guide_copy.py:235-242, slot=3). Fix: a slot of its own (or expand every row of the current slot), so the tour steps to it.
  - RETURN handoff /plan?tab=budget[page tour] @ 1440 light: the Scopes point reads `every month of that name`; v5 is `every {month}`. Same placeholder-free swap as step 12 and Year point 3, but this line is in neither the waiting table nor the differences (tour-budget-slot3__1440__light.png; guide_copy.py:239; spec "Placeholder-only differences" row).
  - Closed ESCALATE (round 2, step 3 body): answered by the run decision recorded in the spec ("Differences from v5": run decision 2026-12-25); the body renders as decided.
  - Known, not counted (brief): #777, #781, #784, #799, #805 rows.
SUGGESTIONS:
  - Save failed at 1440 shows two messages that disagree: the card says the app `couldn't reach the server`, the dialog says `Something went wrong on our side`; the card line only shows on a 5xx (guide.js:163-168), when the server was reached. A designer follow-up on the v5 line (s04-save-failed__1440__light.png).
  - Budget tour point 3 says `that's next`, which reads as a step in the guide but is a page tour (v5 text).
  - Step 3 done showed `1 of 2` for three points on this scratch user, who had no System group yet (fixture user without Transit); a real signup has it.
  - Carried from round 2: ⋮ menu `resume the guide · step 3 of 15` wraps at 1440; step 9 done numbers 3 and 4 in the next-period case; `DIALOG_CANCELLED` fallback at guide_card.py:130; 375 peek cuts a point above the fed line (s03-categories-done__375__dark__open.png).
VERDICT: RETURN
