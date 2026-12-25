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
