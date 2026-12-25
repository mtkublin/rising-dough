# Visual audit: guide focus rows (#779)

Change: `data-guide-target` on each own account, entry, rule and budget row, `data-guide-focus` and the pins on the guide's row; the `first_row` and `tour_first` hooks are replaced. Branch `wi/feat/guide-rework/779` at 3a291662 (the whole sweep was first run at c5e7eb14 with identical results; the tip then moved by one commit and it was run again), compared with base `feat/guide-rework` at 0ea25fff (an ancestor of the branch). Run with the `frontend-visual-audit` diagnostics under the heavy lock, headless Chromium, today 2026-12-25.

Data: scratch copies only. Demo = migrated copy of `data/demo.sqlite` (10 accounts, 616 entries, 27 rules). Fresh = new account with 2 accounts (Main, Savings), 2 expense categories (Aardvark, no spending; Utilities, 3 entries = 60.00 PLN in December), 2 rules (Gym monthly, Rent quarterly, due January 2027).

## Diagnostics
Each row is the worst value over 16 captures: 2 themes (light, dark) x 2 databases x guide running at the route's step or the page tour from the header menu. The same sweep on the base branch and a guide-off sweep (status dismissed, 48 captures) are also all zero.

| Route | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /accounts | 1440 | 0 | 0 | 0 | 0 | 0 |
| /accounts | 1024 | 0 | 0 | 0 | 0 | 0 |
| /accounts | 375 | 0 | 0 | 0 | 0 | 0 |
| /ledger | 1440 | 0 | 0 | 0 | 0 | 0 |
| /ledger | 1024 | 0 | 0 | 0 | 0 | 0 |
| /ledger | 375 | 0 | 0 | 0 | 0 | 0 |
| /plan/rules | 1440 | 0 | 0 | 0 | 0 | 0 |
| /plan/rules | 1024 | 0 | 0 | 0 | 0 | 0 |
| /plan/rules | 375 | 0 | 0 | 0 | 0 | 0 |
| /plan?tab=budget | 1440 | 0 | 0 | 0 | 0 | 0 |
| /plan?tab=budget | 1024 | 0 | 0 | 0 | 0 | 0 |
| /plan?tab=budget | 375 | 0 | 0 | 0 | 0 | 0 |

## Pins and ring on the expected own row
Same result at 1440, 1024 and 375 and in both themes (read from the DOM).

| Route | Expected | Marked focus and pins | Result |
|---|---|---|---|
| /accounts fresh | newest account Savings (id 2) | `account:2`, pins 1, 4, 5 | ok |
| /accounts demo | newest account (id 10) | `account:10`, pins 1, 4, 5 | ok |
| /ledger fresh | newest entry Gas (id 3) | `entry:3`, pins 2, 3 | ok |
| /ledger demo | newest entry (id 616) | `entry:616`, pins 2, 3 | ok |
| /plan/rules fresh | Rent (id 1), not Gym (id 2) | pins 2, 3, 4 on `rule:1` only | ok |
| /plan/rules demo | guide rule (id 11, Fixed Costs) | pins on `rule:11`, the first listed row (id 15) has none | ok |
| /plan?tab=budget fresh | Utilities (id 6), not Aardvark (id 5) | ring on `budget:6` (summary) | ok |
| /plan?tab=budget demo | facts target (id 26, no spending in December) | summary `budget:26`, pins 2, 3 on `budget-line:13` | ok |

Every row carries its own `data-guide-target`; marker counts equal the rows shown (2, 10, 3, 50, 2, 27, 2, 16). The ring value equals `guide_facts.build` in every case.

## Layout shift
Row heights, table heights and page height compared head against base, same data and guide state.
- Guide off: all 24 route x viewport x database pairs equal.
- Guide on: equal except demo /accounts at 1024 (base row 1 is 68 px, head 81 px; table 807 against 820; page 1719 against 1732). Cause: on base the pinned first row (pin on its set-aside text) shrinks 13 px; on the branch the pin sits on account 10, which has no set-aside text, and every row keeps its natural height (equal to guide off). Not a regression.

## Step 3b
- Rendered equals service: all 10 demo and 2 fresh account balances equal `balance.derive_balances` through `format_money`; 25 demo and 3 fresh ledger amounts equal the stored amount; fresh Utilities spent 60.00 equals 6000 minor in the DB; net worth 1,940.00 = 1,000.00 + 940.00.
- No arithmetic, `float`, `/ 100`, `* 100`, `set` or currency literal in the six touched templates (`rg`, no hit); the added expressions are `row.guide_focus`, `budget.pin_category_id` comparisons and id interpolation.
- Not exercised: forced 404, 409 and 500 saves, hx-target checks and JPY: the diff changes no form, hx attribute or amount filter.

## Findings
- Low, /accounts: pins 2 and 3 (set aside, over) land nowhere when the newest account has no goal allocation (demo account 10, fresh Savings); base showed pin 2 on the first row. Pin 4 is hidden at 375 on base too.
- Info, guide not running (page tour only): pins fall back to the first or newest row (rule 15 Sport & Hobby, budget-line 13, newest account and entry), not the guide's rule; by design.
- Info, /plan/rules demo: the guide rule is row 11 of 27, below the first screen at every width.

Screenshots (viewed: accounts 1440 light, rules 1024 light, ledger 375 dark, budget 375 dark): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/au/out/head-<demo|fresh>__<vp>__<theme>__<run|tour>___<route>.png`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS
ROUTES: /accounts[guide step accounts_tour, page tour, point stepper; over on two rows; focus row over], /ledger[step entry, page tour], /plan/rules[step rules, page tour, point stepper], /plan?tab=budget[step budget, page tour] x 1440/1024/375 x light/dark
Round 4, reviewed at 49c9f1d0 on a migrated scratch copy of data/demo.sqlite, a fresh account seeded through the app, and two demo variants with goal allocations added (Savings and Investments C over; Everyday Spending, the newest, over). 96 captures plus 36 variant captures, every point stepped with ›; every diagnostic 0 (horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur779r4/out/` (`head-<demo|fresh>__<vp>__<theme>__<run|tour>___<route>[__step<n>].png`) and `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur779r4/out3/` (`<variant>_<vp>_<theme>_step<n>.png`).
- /accounts demo, run and page tour: pin 2 on Investments A (first row with "set aside · free"), pins 1, 4, 5 on Everyday Spending (the newest), pin 6 on net worth. Stepper "1 of 5" to "5 of 5" at 1440 and 1024 walks 1, 2, 4, 5, 6; at 375 "1 of 4" walks 1, 2, 5, 6 (pin 4 is hidden at 375, as on base); › disables on the last point. Point 3 has no row to sit on (no account is over), so it is undrawn: the card's drop-and-renumber is #786, not a finding.
- Over variant (two rows over): exactly one pin 3, on the first over row (Savings); pin 2 stays on Investments A; "1 of 6" to "6 of 6" walks every point. Focus-over variant: pin 3 on the newest account even though Savings is over too; pin 2 on Investments A.
- Fresh: no row shows set-aside or over text; no pin 2 or 3, stepper "1 of 4" (1, 4, 5, 6), "1 of 3" at 375.
- /ledger, /plan/rules, /plan?tab=budget: unchanged against round 3 (entry 616 and 3; rule 11 in run, 15 in tour, 1 fresh; budget-line 13, ring budget:6 fresh); both themes legible, no restyled component.
FINDINGS:
  - (none; round-3 RETURN on /accounts points 2 and 3 is fixed: `ur779r4/out/head-demo__1440__light__run___accounts__step1.png`, `ur779r4/out3/over2_1440_dark_step2.png`)
SUGGESTIONS:
  - /accounts @ 1440 and 1024: the pin 2 badge sits on the "free" amount of the set-aside line ("3,191.29 f" at 1440, covers most of the number at 1024); same position as base. Badge placement belongs with #783 (`head-demo__1024__light__run___accounts__step1.png`).
  - The record's "Findings" list above still says pins 2 and 3 land nowhere; that described 89aaf2df and is out of date at 49c9f1d0.
  - Carried from round 3, owned elsewhere: card drop-and-renumber of undrawn points (#786); budget ring with the disclosure open (#782); rules point 2 badge on the next-date text and holes 3 and 4 overlapping (#783); budget page-tour copy (#785).
VERDICT: PASS
