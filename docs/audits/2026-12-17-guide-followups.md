# Visual audit: guide follow-ups (#751, #752, #753, #749)

Skill run at 997edf13 (merged into wi/feat/guide/docs-390). Scratch copy of `data/demo.sqlite` (migrated, login user added), dev server on 127.0.0.1:8123, Chromium, under the heavy lock. Screenshots in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4120e2e7-fe07-4da3-a0cc-5aa72884aebd/scratchpad/shots/` (viewed: `tour_ledger__375-light.png`, `tour_accounts__1024-light.png`, `overlay_feedback__1440-dark.png`, `g3_dialog__375-light.png`, `g3_today__1440-dark.png`, `plain_settings_tab_prefs__1440-dark.png`).

## Routes and diagnostics
| Set | Rows | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| Plain, no guide: /today /ledger /ledger?view=upcoming /accounts /plan/rules /plan?tab=budget /plan?tab=goals /settings?tab=prefs /settings?tab=categories, 1440/1024/375 x light/dark | 108 | 0 | 0 | 0 | 0 | 0 |
| Page tours (help menu "tour this page"): /ledger, /ledger?view=upcoming, /accounts, /today, /plan/rules, /settings?tab=prefs, /plan?tab=budget + /accounts with scroll, 3 widths x light/dark | 48 | 0 | 0 | 0 | 0 | 0 |
| Feedback overlay tour on /today and /ledger, 3 widths x light/dark | 12 | 0 | 0 | 0 | 0 | 0 |
| Guide running: /today /ledger /accounts /plan/rules, new-entry/override dialog, at 1440 light+dark, 1280, 1024, 375 light+dark | 40 | 0 | 0 | 0 | 0 | 0 |
| Paused notice, Preferences guide card (before start, after start, paused) at 1440/1280/1024/375 | 30 | 0 | 0 | 0 | 0 | 0 |

(`/reports` was in the first list by mistake; it is not an app route, 404 each time, excluded.)

## Per item
- #751: pin badges render above the spotlight on all tours; /accounts tour at 1024 and 375: hole tops follow the page scroll (420 -> 270 after scrolling 150 px at all widths). The grey pins on the table scroll container were not separately exercised (demo table does not scroll horizontally at 1024).
- #752: page-tour header reads `TOUR · LEDGER › UPCOMING`, `PLAN › RULES`, `SETTINGS › PREFERENCES` etc.; `got it` button present; overlay tour card (feedback) has `close` in the top row and `got it`, card left of dialog at 1440 (24-404 vs 440-1000), 1024 and 375 above the sheet. Starter badge clear of the card at 1440/1280/1024/375 (0 overlaps). Dialogs at 1280: card 24-404, dialog 602-1122, no overlap. Below 1200 the `guide · 1/12` pill sits in the header above the backdrop at 375 (the earlier "pill hidden" finding is gone). Ringed control at 375 on /today: not exercised (step 1 has no ring). Ruled task rows and phone toast stack: not exercised in the sweep.
- #753: Preferences guide card shows `start` for a never-started guide, `start over` + `resume at step 1` when paused; paused notice shows `stop` and `resume`. /plan/rules hero refresh after adding a rule: NOT exercised (rules page has only a filter form here); held-back toast: NOT exercised.
- #749: /today at 1440/1024/375 renders Levi card and animated badge; minified bundle: 108 plain-route rows and the guide rows show no styling loss in the screenshots viewed (settings prefs, today, ledger, accounts tours).

## Step 3b
- Templates (guide fragments, rules-hero, help-menu): `rg` for `float`, `/ 100`, `* 100`, `{% set` returns nothing.
- Swap targets: hx-target ids in the guide fragments (#guide-card, #guide-notice-slot, #modal-root) are present on the pages; duplicate ids 0 after the guide actions run. The single-match count per target and the hx-swap-oob refresh were not measured live.
- Rendered numbers: no number printed by the guide templates; rules hero shows -13,754.94 PLN out / in +23,252.61 / net +9,497.67 / 27 rules (not compared against the service).
- Forced 404/409/500 saves and a non-PLN/JPY money check: NOT run.

## Findings
- Medium: /ledger tour at 375, pin badge "1" overlaps the "Actual 616" tab label; #751 says badges stay clear of tab labels (tour_ledger__375-light.png).
- Low: /accounts tour at 1024, the tour card covers the pins on the right-hand table columns (tour_accounts__1024-light.png); check against the accepted deviations.
- Not verified (gaps above): rules hero OOB after add, held-back toast, ruled task rows, phone toast stack, forced failing saves.
