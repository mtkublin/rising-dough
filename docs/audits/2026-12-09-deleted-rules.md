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
ROUTES: /ledger/recently-deleted[rules: 9 deleted + 9 ended, long names (deleted and ended), empty, restore success, restore 404 stale, restore forced 500, #deleted-rules anchor, Tab order] x 1440/1024/375 x light/dark
Round 3: worktree agent-a68932227247519de at 99bcc6ad plus the round-2 rework as staged in the index (Planned row structure); rounds 1 (84c4fd75) and 2 (1f95dcd6) returned. Scratch copy of data/demo.sqlite plus a fresh empty DB; screenshots in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/`. All 12 page captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Restore: toast "Rule restored", row leaves, count drops; stale 404 "Recurring rule not found", forced 500 "Something went wrong on our side. Try again.", row kept (1440 and 375, both themes). Buttons 44px; Tab reaches every restore button in order.
FINDINGS:
  - CLOSED new-template HINT (step 7): issue #547 records the operator's choice "Built from existing components only (same section and row pattern as Transactions/Planned/Categories; no /designer)".
  - CLOSED round 2 RETURN (375 status cell squeezed to 0px): the name is full width in `rd-del__desc`, status on its own line, long deleted and ended names wrap cleanly (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-dark-375-rules.png).
  - RETURN base-ui /ledger/recently-deleted[rules] @ 1440 and 1024, light and dark: with `u-hide-from-md` on both prefixes, the WHEN column shows "09 DEC 22:10" for a deleted rule and "31 DEC 2025" for an ended one, the same date shape with no verb. An ended rule reads as a rule deleted on 31 Dec 2025; only the missing restore button tells them apart (the round 1 concern). In Planned the hidden prefix works because every row is deleted and the header says DELETED; here the column holds two kinds. Fix: delete the `u-hide-from-md` wrappers so the words show at every width, i.e. in src/budget_planner/web/templates/fragments/rows/deleted-rule.html lines 7 and 9 render plain `deleted ` and `ended ` ("deleted 09 DEC 22:10", "ended 31 DEC 2025", "stopped"); the 120-150px WHEN track fits "ended 31 DEC 2025" on one line at 1440 and wraps to two at 1024 like the FROM cell (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-light-1440-rules.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-dark-1024-rules.png).
SUGGESTIONS:
  - 1024: "from 05 JAN 2025" wraps to two lines in every row (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir51/shots/demo-dark-1024-rules.png); dropping the year when it is the current one, or a wider FROM track at the tablet band, would keep rows on one line.
  - 1440: the hidden amount column leaves a wide gap between CATEGORY and restore; acceptable as the Planned grid, noted only.
  - After a restore focus falls to BODY (row removed); same as the sibling sections.
VERDICT: RETURN

## Review round 1 (2026-12-09)

The UI review's RETURN is fixed in code and tests, not re-swept in the browser: "deleted <date>" shows at every width, the status column prints "ended 31 DEC 2025" (same case as the deleted stamp), deleted rows come before ended rows, the subtitle reads "deleted in the last 90 days", and the name and chip cells use the sibling classes (`rd-del__dir` name, `rd-del__cat` chip). Integration test asserts the exact text and order.

## Review round 2 fixes

The Rules table now mirrors the Planned deleted row (`rd-ledger--deleted-planned`, `rd-row--del-planned`): the stamp sits in `rd-del__when`, the rule name in the full-width `rd-del__desc`, "from <start>" in the due cell, the chip in `rd-del__cat`, restore in `rd-row__actions`. The prefix words "deleted" and "ended" show below 48rem only (the `WHEN` header carries them above). Re-measured on a scratch DB, light theme: at 375 the stamp is one line (20px high), nothing clipped, no horizontal scroll; at 1024 the stamp is one line in the 120px track, no horizontal scroll, no duplicate ids.

## Review round 3 fixes

The status word ("deleted", "ended", "stopped") is now its own cell at every width, so ended and deleted rows differ on desktop too. The date sits in the due cell, one line at 375, 1024 (110px track) and 1440, no horizontal scroll. The rule start date was dropped from the row.
