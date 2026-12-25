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
Matches: step 5 body and unavailable body, step 7 title and both buttons, step 10 body and its four points, step 13 body, three points, forecast points and done line, step 14 body, tasks, both done lines, `next: Upcoming`, `next: Budget`, `next: Goals`, `next: Today`, fed line `Something to rise for · Set aside`. Placeholders are left out (#799). The step 7 window and the disclosure are #777.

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
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md (package docs/design/guide-rework/pages/steps/, copy: wording v5 `04-wording-proposal.md`, approved r5)
CHECK-UI: PASS (colours, lengths, tokens); HINT new-template `fragments/guide/disclosure.html` (covered by the handoff, spec D9)
ROUTES: /ledger[5 transfer: unavailable one account, available, done], /ledger?view=upcoming[7 anchor: choice, done start on payday, done keep calendar months; failed POST 404/409/500], /plan/rules[10 rules: pay + bill, bill only], /plan?tab=budget[12 one month: open, override ticked, done override, done plain; 13 ripple], /plan?tab=forecast[13 ripple], /plan?tab=goals[14 goal: open, done no set aside, done set aside 300.00] x 1440/1024/375 (375 collapsed and peek open) x light/dark
Reviewer run at 71dc37ea on a migrated scratch copy of `data/demo.sqlite`, four fresh users (A, B, C, D). Every capture: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0, every hx-target matches one element, card inside the viewport. Shots: `scratchpad/rev778/shots/`, `scratchpad/rev778c/shots/`. Round-2 fixes confirmed: step 12 task row `change one month · optional` ticks after a one-month override, done texts `Your budget repeats every period...` (no override) and the interim override line; step 7 done texts for start on payday and keep calendar months; step 5 button `add an account`. Out of scope per the brief: the step 7 window and the advance after the choice, the disclosure include and `keep calendar months` contrast, the hidden failed line (#777, #780), the placeholders {rule} {account_2} {expense_category} {month} {amount} and the Transit ring (#799).
FINDINGS:
  - RETURN handoff+UX /ledger[5 transfer done] @ 1440 light, 375 dark: point 1 `Your transfer.` lights the `actual 1` tab, not the transfer row; the ledger page's slot 1 is the actual tab (ledger_view.py:72), and no element carries the transfer row as a point (rev778/shots/A_transfer_done__1440_light.png, A_transfer_done__375_dark_open.png; guide_copy.py:289-296)
  - RETURN handoff+UX /plan/rules[10 rules, pay + bill] @ 1440 light: points 3 and 4 are swapped against the page: card 3 `The ⋮ menu` lights the ▸ formula-and-overrides button (rules-row.html:32, slot 3) and card 4 `ƒ formula` lights the ⋮ menu (rules-row.html:34, slot 4) (rev778/shots/B_rules__1440_light.png; guide_copy.py:256-287)
  - RETURN handoff+UX /plan/rules[10 rules, bill only] @ 1440 dark: with the pay pin dropped, the card renumbers `The ⋮ menu` to 2 and it lights the next date (slot 2, rules-row.html:21). The page slots are fixed numbers, so the D12 renumbering in `_pins` moves every later point onto the wrong element (rev778c/shots/C_rules_bill_only__1440_dark.png; guide_view.py:103-122)
  - RETURN handoff+UX /plan?tab=goals[14 goal done] @ 1440 light, 375 dark: point 1 `Holiday. How far you are...` lights `+ new goal` (goals.html:44, slot 1) and point 2 `Set aside. 300.00 so far` lights the goal row's bar, not the set-aside amount (rev778/shots/B_goal_done_set_aside__1440_light.png, B_goal_done_set_aside__375_dark_open.png, B_goal_done_no_aside__1440_light.png; guide_copy.py:299-304)
  - RETURN handoff (copy v5) /ledger[5] and /plan?tab=goals[14] @ all widths, both themes: the top line lacks `optional` (v5 step 5 and step 14 title rows: "The top line adds optional"), reads `5 OF 15 · LOG WHAT HAPPENED` and `14 OF 15 · GOALS AND YOUR DAY`; goal task 1 shows the hint `optional` (v5: `create a goal` stays plain, only `set money aside · optional`); goal point 1 drops `toward {target}` ({target} is not on the #799 list). No `## Design deviations` entry covers them (rev778/shots/A_transfer_unavailable__375_dark.png, B_goal__1440_light.png; guide_view.py:131-150, guide_copy.py:300)
SUGGESTIONS:
  - Step 5 `add an account` goes to /accounts and leaves the user to find `+ new account`; it does not open the dialog or light the button. Opening the account dialog in place (as v5 does for prerequisite buttons) would save a step (rev778/shots/A_transfer_add_account_click__1440_light.png).
  - Step 7 done with start on payday prints `Your periods now start on payday` while Upcoming shows 01 dec – 06 jan, a window that starts on the 1st (service: starts_on_payday False, next payday 7 jan). The `ANCHOR_DONE_BEFORE` variant exists (guide_view.py:296-301) and should show once #777 passes the preview to the card. Check this in #777 (rev778/shots/B_anchor_done__1440_dark.png).
  - Step 10 point 2 `Your pay's next date` lights the first row's date, which is the bill (Rent, fri 01 jan); #799's {rule} should name the row it lights.
  - Rules badge 2 covers the end of the date text (`fri 01 jan 2…`) at 1440 (badge geometry, #783).
  - Focus order: Tab from the skip link enters the card (pause, actions, back, skip) before the header nav. This is acceptable for an overlay, but check it against D10 focus rules in #776 or #780.
  - The shared lines `This is already in place from your data. Move on, or add more.` and `You can't do this one here...` are still the pre-v5 texts. They are shared states, not this item's, but nothing in the run tracks them yet.
VERDICT: RETURN
