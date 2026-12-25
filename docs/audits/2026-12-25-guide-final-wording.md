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
CHECK-UI: PASS (colours, lengths, tokens; round 6, base origin/feat/guide-rework)
ROUTES: /accounts[1 done], /settings?tab=categories[3 open, done; page tour], /ledger[4 open; 4 save failed], /plan?tab=budget[11 done; page tour, stepped 1 to 3 of 3, 375 peek and open], /plan?tab=goals[14 done, set aside], /today[15; page tour] x 1440/1024/375 x light/dark
Round 3 findings re-checked, fixed: fed line, step 3 body and done points, step 4 body, SAVE_FAILED, afford cut, waiting table, Categories `Income anchor.` (round 3 shots).
Round 5 (a7fc6a66): /plan?tab=budget page tour at 1440, 1024 and 375, light and dark, opened from the header ⋮ `tour this page`. The stepper counts `1 of 3` to `3 of 3`, `›` disabled at 3; each point expands fully when active (point 3 four lines, no ellipsis, card inside the viewport, no inner scroll); slot 3 rings the first row's ⋮. Point 3 reads `The ⋮ menu. Edit budget changes the amount or its scope: every month, every month of that name, or this month only.` No horizontal scroll, overflow, duplicate ids, console errors or failed requests (tour-budget-r5-p3__1440__light.png, __1440__dark.png, __375__light.png, __375__dark.png, tour-budget-r5-peek__375__dark.png). "Differences from v5" lists the fold, `every month of that name` for `every {month}` and the dropped `The narrower one wins.` (guide-rework-copy.md:315).
Round 6 (e8bd2479): the spec's as-shipped row for /plan?tab=budget lists the three shipped points, point 3 equal to the rendered text (guide-rework-copy.md:141). No template or copy changed since round 5; the card.html change on the branch comes from the base merge (#780), not this item. No new render.
FINDINGS:
  - Closed (round 5, RETURN handoff): spec row listed a removed `4. Scopes.` point; fixed at e8bd2479 (guide-rework-copy.md:141).
  - Closed (round 3, RETURN UX): Scopes point unreachable in slot 3; removed, its text folded into point 3, which steps and expands (tour-budget-r5-p3__1440__light.png, __375__dark.png).
  - Closed (round 3, RETURN handoff): `every month of that name` now listed in "Differences from v5" (guide-rework-copy.md:315).
  - Closed ESCALATE (round 2, step 3 body): answered by the run decision recorded in the spec ("Differences from v5": run decision 2026-12-25).
  - Known, not counted (brief): #777, #781, #784, #799, #805 rows.
SUGGESTIONS:
  - Budget tour slot 3: the pin badge sits on the row's ⋮ glyph, so only a dot of the menu shows inside the ring (tour-budget-r5-p3__1440__light.png).
  - Save failed at 1440: card `couldn't reach the server` vs dialog `Something went wrong on our side`; the card line only shows on a 5xx (guide.js:163-168). Designer follow-up on the v5 line.
  - Step 3 done showed `1 of 2` for three points on a fixture user without Transit; a real signup has it.
  - Carried from round 2: ⋮ menu `resume the guide · step 3 of 15` wraps at 1440; step 9 done numbers 3 and 4 in the next-period case; `DIALOG_CANCELLED` fallback at guide_card.py:130; 375 peek cuts a point above the fed line.
VERDICT: PASS
