# Visual audit: guide v2 step cards (#778)

Scope: guide card copy and view models of steps 5 (transfer), 7 (anchor), 10 (rules), 12 (one month), 13 (ripple) and 14 (goal), and `fragments/guide/disclosure.html`. No CSS, no template change but the include; card.html belongs to #780, so the disclosure does not draw yet (known, #777 round 2).

## Implementer checks
Playwright e2e (`test_guide_v2_cards.py`, `test_guide_chapter3.py`, 1440, light): transfer unavailable with one account, anchor buttons, keep calendar months moves to the bill. Step 3b: no arithmetic or `float` in templates; dates and amounts come from `guide.anchor_preview` and `money.format_figure`.

## Browser sweep (frontend-visual-audit, Chromium, light and dark)
Scratch DB: copy of `data/demo.sqlite`, migrated, two fresh accounts walked through the guide (A: transfer, anchor with keep calendar months; B: start on payday, then steps 10 to 14). Today in the app: 2026-12-25. Routes x 1440/1024/375, light and dark, one row per state:

| State (route) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
| --- | --- | --- | --- | --- | --- |
| 5 transfer, one account (/ledger) | false | 0 | 0 | 0 | 0 |
| 5 transfer, two accounts (/ledger) | false | 0 | 0 | 0 | 0 |
| 5 transfer done (/ledger) | false | 0 | 0 | 0 | 0 |
| 7 anchor choice (/ledger?view=upcoming) | false | 0 | 0 | 0 | 0 |
| 7 anchor done, keep calendar months | false | 0 | 0 | 0 | 0 |
| 7 anchor done, start on payday | false | 0 | 0 | 0 | 0 |
| 10 rules (/plan/rules, 2 rules) | false | 0 | 0 | 0 | 0 |
| 12 one month, before and after an override (/plan?tab=budget) | false | 0 | 0 | 0 | 0 |
| 13 ripple (/plan?tab=budget) | false | 0 | 0 | 0 | 0 |
| 13 ripple (/plan?tab=forecast) | false | 0 | 0 | 0 | 0 |
| 14 goal, before, no set aside, set aside 300.00 (/plan?tab=goals) | false | 0 | 0 | 0 | 0 |

Each row is 6 captures (3 widths x 2 themes), 96 in all; every diagnostic is 0 or false. The card stays inside the viewport at 375 and no text is cut by the item's copy. The 375 rules, ripple and goal cards show the #776 phone peek (first point, ellipsis on the top line), which is that item's design.

Screenshots: `scratchpad/audit778/shots/<state>__<width>_<theme>.png`; viewed: A_anchor 375 dark, B_rules 375 light, and the diagnostic JSON of the rest.

## Wording against v5 (04-wording-proposal.md)
Matches: step 5 body and unavailable body, step 7 title and both buttons, step 10 body and its four points, step 13 body, three points, forecast points and done line, step 14 body, tasks, both done lines, `next: Upcoming`, `next: Budget`, `next: Goals`, `next: Today`, fed line `Something to rise for · Set aside`. The placeholder lines for the rules, transfer, pay, bill, budget and one-month cards were filled by #799 (see its record). The step 7 window and the disclosure are #777.

## Anchor
Keep calendar months: POST /guide/anchor-skip, step row `done`, no anchor preference, card moves to the bill. Start on payday: POST /guide/anchor 200, preference stored (category id 33, the Salary id), card stays on step 7. Forced 404, 409 and 500 on both routes: the step stays on the card and a visible toast shows ("That item was not found...", "...changed in the meantime...", "Something went wrong on our side"); the card's own `data-guide-failed` line stays hidden.

## Step 3b
Templates: no arithmetic, no `float` in `disclosure.html`. Hx targets: every `hx-target` on all pages matches one element. Duplicate ids after both anchor swaps: none. Numbers: goal set aside 300.00 on the card equals the 30000 minor units stored; `anchor_preview` (service) is Dec 1 to Jan 7 payday window, Dec 1 to Jan 1 calendar, 13 days left, but no card draws it yet (#777), so no rendered window to compare. JPY not exercised: no card prints a money figure in another currency.

## Findings
Round 2 (#778): findings 1, 2 and 6 are fixed in the item; the step 5 button now reads `add an account` (v5); 4 is not this item's; the contrast of `keep calendar months` and the hidden `data-guide-failed` line need card.html, guide.css or guide.js (#780, #783).
1. Medium, step 7 done: both done cards print the shared text `This is already in place from your data. Move on, or add more.` (start on payday and keep calendar months after back), not the v5 done text (`Your periods now start on payday...`, `Your periods run by calendar month...`; keep calendar months prints `Your periods are set. Change it in Settings...`). Not in the deviations above.
2. Medium, step 12: no `change one month - optional` task row and no done text, before or after a one-month override (POST /budget/rules/<id>/overrides tier=one-off, 900.00 saved); the card body is identical. v5 has the task, `has {amount} for {month} only` and the no-override done text.
4. Low, the stale feedback toast `Couldn't send. Your report is still here.` shows on every failed save; not from this item.
5. Low, `keep calendar months` is a quiet link with low contrast in dark at 375.
6. High (CI), `tests/unit/services/test_guide_facts.py::test_counts_each_fact_from_the_users_data` fails at a9045b6c: `GuideFacts` now has `same_currency_accounts=1`, the expected value says 0 (the pytest hook caught it; the rest of the suite passed, 10391).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md (package docs/design/guide-rework/pages/steps/, copy: wording v5 `04-wording-proposal.md`, r5 review `04f`)
CHECK-UI: PASS (colours, lengths, tokens); HINT new-template `fragments/guide/disclosure.html` (covered by the handoff, spec D9)
ROUTES: /ledger[5 transfer: unavailable, available, done], /ledger?view=upcoming[7 anchor: choice, done payday, done calendar], /plan/rules[10 rules: pay + bill, bill only], /plan?tab=budget[12 one month: open, override; 13 ripple], /plan?tab=forecast[13 ripple], /plan?tab=goals[14 goal: open, done, set aside 300.00] x 1440/1024/375 (375 peek open) x light/dark
Round 3 at dbfd8a86, migrated scratch copy of `data/demo.sqlite`, three fresh users (A: 5, 7; B: 7 to 14; C: 10 bill only). 107 captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0, every hx-target matches one element, card inside the viewport. Each point focused in turn, lit element read from the DOM. Shots: `scratchpad/rev778r3/shots/`.
Round-2 findings:
- Rules, pay + bill (no point dropped): 3 `ƒ formula` lights the formula toggle, 4 `The ⋮ menu` lights `Row menu` at 1440 light and 1024 dark. Fixed (B_rules__pin3__1440_light.png, B_rules__pin4__1024_dark.png).
- Slots: the newest transfer amount carries slot 4 (`⇄ 150.00 PLN`), the goal amount slot 6 (`300.00 / 5,000.00 6%`), the goal name link slot 2; the card points name these slots (`CardPin.slot`). Fixed in the view model.
- Copy v5: top lines `5 OF 15 · LOG WHAT HAPPENED · OPTIONAL` and `14 OF 15 · GOALS AND YOUR DAY · OPTIONAL`; goal task 1 plain, task 2 `optional`; `Holiday. How far you are toward 5,000.00 PLN.`; shared ALREADY_DONE, ALREADY_DONE_ONE and UNAVAILABLE match v5 (code and unit tests; no rendered state reached them). Fixed.
FINDINGS:
  - Known, not counted (brief; tracked in #804): card.html prints `pin.number` and guide-spotlight.js pairs by that label, so a point whose slot is not its label still lights by label: transfer done 1 lights `actual 1` (A_transfer_done__pin1__1440_light.png, __375_dark), goal done 1 lights `+ new goal` and 2 lights the goal name (B_goal_done_set_aside__pin1/pin2__1440_light.png, __375_dark), rules bill only 2 `The ⋮ menu` lights the next date (C_rules_bill_only__pin2__1440_light.png). #804's criteria name these three cases.
SUGGESTIONS:
  - Pre-existing (base has `done_pins=_FORECAST_PINS`, guide_copy.py:447): after the forecast visit, step 13's done card on /plan?tab=budget shows the forecast points, and 1 `The projection assumes...` lights `200.00 spent`, 2 lights `0.00 committed` (B_ripple_budget__pin1__1440_light.png). Not a #804 case, since the budget hero holds slots 1 and 2; the done points should show only on the forecast tab. Follow-up issue.
  - UNAVAILABLE renders the v5 no-{reason} form (`...can't be done here. Skip it and go on.`); v5 keeps that form for the permission case only.
  - At 375 the optional top line wraps to two lines (A_transfer_unavailable__375_dark.png); it stays legible.
  - Carried: step 5 `add an account` goes to /accounts, not the dialog in place; rules badge 2 covers the end of the date (#783); focus order enters the card before the header nav.
VERDICT: PASS
