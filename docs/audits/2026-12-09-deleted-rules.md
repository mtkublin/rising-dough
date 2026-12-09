# Frontend audit: Ledger > Recently deleted, Rules section and rule restore (T-MT51, issue #547)

Date 2026-12-09. Branch wi/fix/post-341/T-MT51. Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a scratch DB `/tmp/mt51aud.sqlite`, never data/budget.sqlite). Seed: 2 ended rules ("Old gym membership with a very long description to test wrapping" stopped 31 dec 2025, "Paused newsletter" with no stop date), 4 soft-deleted rules (Netflix, Side gig in an income category, Spotify, Cloud storage), 1 live rule (Rent, must not appear). Screenshots and scripts in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/mt51aud/` (`shots/<light|dark>-<1440|1024|375>-page.png`, `shots/<theme>-<w>-restore-error.png`, `shots/<theme>-<w>-restore-ok.png`, `audit.py`, `seed.py`, `out.json`).

## Routes (x 1440 / 1024 / 375, light and dark)

/ledger/recently-deleted (6 captures). Restore flow with a forced failure and a success at 1440 light and 375 dark (4 captures).

## Diagnostics

| Route | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|
| /ledger/recently-deleted | 1440, 1024, 375 | light and dark (6 rows) | false x 6 | 0 | 0 | 0 | 0 |
| restore flow (1440 light, 375 dark) | - | - | false | 0 | 0 | 1 each: the browser's "Failed to load resource" line for the intended 404 | 0 |

## What I checked in the screenshots and the DOM

- Section order is Transactions, Planned, Rules, Categories; the Rules heading reads "Rules . 6" and the section has `id="deleted-rules"`. Ended rows read "ended 31 dec 2025" and "stopped" with no button; deleted rows read "09 DEC 21:42" (375: "deleted 09 DEC 21:42") with a restore button; the category chip uses the category colour (Gifts orange, Salary grey) in both themes. Same table, row and button classes as the Categories section (`rd-ledger--deleted-cats`, `rd-row--del-cat`).
- 1024: the status cell wraps "ended 31 dec 2025" onto two lines; no overflow. 375: rows become name, then chip and status, with the restore button on the right, like Categories. The long rule name wraps.
- Restore success (1440 light: Netflix, 375 dark: Spotify): toast "Rule restored", the row leaves the panel, heading "Rules . 4" then "Rules . 2" (the panel refetches on ledger-stale), no duplicate ids, the rule is on /plan/rules.
- Failing restore (the id restored elsewhere, then the stale page clicks restore): visible alert "Recurring rule not found" at the top (404 flash through the shared HTMX error fragment), row not changed by the failed call, both themes and widths.

## Step 3b

- Swap targets: restore buttons use `hx-swap="none"`; the panel refetches itself (`#deleted-panel`, 1 element before and after); duplicateIds 0 after the swap.
- Templates (`fragments/rows/deleted-rule.html`, `fragments/ledger/deleted-panel.html`): no float, `/ 100`, `* 100`, `set`, arithmetic; texts come from `web/ledger_view.py` (`ended_rule_row`, `deleted_rule_row`).
- Money formatting: the section prints no amounts.
- Rendered = service: 2 ended and 4 deleted rows equal `recurring_rules.list_ended` and `list_recently_deleted` on the same DB (integration test `tests/integration/web/test_deleted_rules.py`).
- Listeners: the restore response emits ledger-stale and forecast-stale; the panel listens for ledger-stale.

## Declared deviations

None: existing section, table, row and chip components only; no new CSS.

## Findings

None blocking. Observation: the error flash from a failed restore stays until dismissed (same as the other restores).

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS (colours, lengths, tokens); HINT new-template fragments/rows/deleted-rule.html
ROUTES: /ledger/recently-deleted[rules: 9 ended + 9 deleted, empty, restore success, restore 404 stale, restore forced 500, #deleted-rules anchor, Tab order] x 1440/1024/375 x light/dark
Run: scratch copy of data/demo.sqlite plus a fresh empty DB, worktree at 84c4fd75; screenshots in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/`. All 12 page captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Restore: toast "Rule restored", row leaves, count drops; stale 404 shows "Recurring rule not found", forced 500 shows "Something went wrong on our side. Try again.", row kept (all four width/theme pairs). Buttons 44px high, focus reaches every restore button in order after Planned.
FINDINGS:
  - CLOSED new-template HINT (step 7): issue #547 records the operator's choice "Built from existing components only (same section and row pattern as Transactions/Planned/Categories; no /designer)"; the row uses the existing deleted-row classes and no new CSS.
  - RETURN base-ui /ledger/recently-deleted[rules] @ 1440 and 1024, light and dark: the STATUS column mixes "ended 31 dec 2025", "stopped" and a bare "09 DEC 21:47" on deleted rows; the "deleted " prefix is hidden from md up (`u-hide-from-md`), which only works in the sibling sections because their column header says DELETED. Nothing but the restore button says these rules are deleted, and the issue's acceptance criterion asks for "deleted <date>". Show the prefix at every width for rule rows (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-light-1440-rules.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-dark-1024-page.png, src/budget_planner/web/templates/fragments/rows/deleted-rule.html:7).
SUGGESTIONS:
  - Same column, case: "ended 31 dec 2025" is lower case and the deleted stamp "09 DEC 21:47" upper case (`ledger_view.ended_rule_row` vs `_deleted_stamp`); pick one.
  - Order: the read-only ended rows (no age cutoff, so the list only grows) come before the restorable ones; with 9 ended rules the restore actions start below the fold at 1440. Listing deleted rows first, or ended rows last, keeps the actionable rows on top.
  - The hero subtitle "last 90 days" no longer covers the whole page now that ended rules have no cutoff; consider "deleted in the last 90 days" or a short note under the Rules title.
  - 375: with a long chip (RECONCILIATION) "deleted 09 DEC 21:47" wraps to three lines (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-light-375-page.png); Categories has the same two-line wrap, so it is the inherited pattern.
  - After a restore focus falls to BODY (row removed); same as the sibling sections; moving focus to the section title would help keyboard users.
  - Code: the rule name sits in `rd-del__cat` and the chip in `rd-del__dir` (class names swapped relative to their meaning); the ended-text logic duplicates `plan_rules_view.ended_rule` until T-MT52 removes it.
VERDICT: RETURN

## Review round 1 (2026-12-09)

The UI review's RETURN is fixed in code and tests, not re-swept in the browser: "deleted <date>" shows at every width, the status column prints "ended 31 DEC 2025" (same case as the deleted stamp), deleted rows come before ended rows, the subtitle reads "deleted in the last 90 days", and the name and chip cells use the sibling classes (`rd-del__dir` name, `rd-del__cat` chip). Integration test asserts the exact text and order.
