# Visual audit: Today skip confirm and occurrence-dated recurring skip/promote (T-MT13, #404)

Branch wi/payday-fixes/T-MT13 at b2a6d1cd (round 3: error flash scrolled into view by app-toast.js). Skill run `frontend-visual-audit` (Playwright, Chromium) against a scratch copy of `data/demo.sqlite` (migrated, login user seeded, rules re-dated to 2026-12-07/09/12, overrides added). Never `data/budget.sqlite`.

## Routes x viewports

| Route | 1440 | 1024 | 375 | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|-------|------|------|-----|------------------|---------------------|--------------|---------------|-----------------|
| /today | yes | yes | yes | false | 0 | 0 | 0 | 0 |
| /ledger?view=recurring | yes | yes | yes | false | 0 | 0 | 0 | 0 |

Also zero on every viewport: duplicate ids after the skip swap on /today, with the promote dialog open on /ledger, console errors during the skip, stale-skip and promote flows.

## Step 3b (behaviour contract and template logic)

- Today, recurring row with an override (rules 10 and 28, due today and future): menu shows skip with hx-confirm "Skip 2026-12-07? Its override is removed.", "remove override" item (post /recurring/10/overrides/2026-12-07/delete), hx-disabled-elt="this". Row without override (rule 24, 21): confirm "Skip 2026-12-09?" / "Skip 2026-12-07?", no remove-override item. The date is in the hx-post URL (`skip-next?occurrence_date=...`). The native confirm dialog text equals the attribute at all three widths.
- Skip accepted on Today: row leaves the list, no duplicate ids after the swap.
- Failing save, stale skip (second page loaded before the first skip, then skip of the same date, row scrolled into view first): 409, exactly one message and one DOM copy ('.rd-flash' count 1), text "2026-12-07 is already handled; next occurrence is 2027-01-07" in the page flash region, no toast, no generic "changed in the meantime" banner. In view at all widths: top 76 / bottom 130 (viewport heights 900, 768, 812); scrollY was 489 (1024) and 679 (375) before and is 0 after, so app-toast.js brought it into view. Same on /ledger?view=recurring skip next ("2026-12-09 is already handled; next occurrence is 2027-01-09"), top 76 / bottom 130 at all widths.
- Stale promote (dialog opened before the first promote, then submitted): 409, one message "2026-12-09 is already handled; next occurrence is 2027-01-09" in the dialog's flash region, unchanged (top 238 / 172 / 310, scrollY unchanged by the flash, no page-level copy), readable at 1440, 1024 and 375.
- Confirm texts unchanged at all widths (override rows: "Skip 2026-12-07? Its override is removed."; plain: "Skip 2026-12-09?"; remove-override item still posts /recurring/10/overrides/2026-12-07/delete).
- Ledger recurring menu: "skip next" confirm "Skip 2026-12-09? An override on that date is removed." (dismissed, nothing posted); promote dialog form action and hx-post are `/recurring/24/promote?occurrence_date=2026-12-09`.
- No arithmetic or float in the touched templates (diff of src/budget_planner/web/templates grepped for float, / 100, * 100, set blocks: no hits). Rendered numbers equal service values: Fixed Costs override 111100 minor renders -1,111.00 PLN, Salary override 500000 renders +5,000.00 PLN; dates equal the stored next_due. No new money markup, so non-PLN/JPY formatting is unchanged and not re-tested.

## Findings

- None blocking. The round-2 off-screen finding is fixed.
- Other page-level error flash (forced 500 on a /today skip, "Something went wrong on our side. Try again."): scrolled to top 76 / bottom 130 at all widths, one copy. Success flash ("Next occurrence skipped") does not scroll: scrollY stays 489 / 679 at 1024 / 375 (it sits above the fold there, as before; not an error, unchanged by this diff). Diagnostics zero; the 409/500 console lines come from the forced requests only.
- Note (not in this diff): at 375 on /ledger?view=recurring the expanded override rows overlap the month label with the amount ("Dec 2026" over "-1,111.00 PLN"; ledger recurring-row.html and override rows not touched). Diagnostics do not flag it (no overflow). Triage separately.

## Screenshots (viewed)

Directory (round 3, out3/ and out2/) /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/ec9197ac-36a8-49ff-be1d-ab7143134d25/scratchpad/out3/ (scratch, not committed): desktop|tablet|mobile__r3_today_skip_stale.png, __r3_today_500.png, __r3_ledger_skip_stale.png, __r3_ledger_promote_stale.png (and earlier out2/ __today.png, __ledger_view_recurring.png, __today_skip_ok.png, __today_skip_stale.png, __ledger_promote_stale.png, __ledger_skip_stale.png. Checked: layout, toast visibility over the bottom nav at 375, dialog fits, rows and chips aligned.

## Round 4: Today remove override opens the confirm dialog (fbac7859)

Skill run `frontend-visual-audit` (Playwright, Chromium) at fbac7859 on a scratch copy of `data/demo.sqlite` (migrated, login user seeded, rule 10 re-dated to 2026-12-07 with a 1,111.00 override, rule 2,296.87 PLN). Never `data/budget.sqlite`. Change: the Today upcoming-row "remove override" item hx-gets `/recurring/10/overrides/new?occurrence_date=2026-12-07&remove=1` into `#modal-root` instead of posting the delete.

| Route | 1440 | 1024 | 375 | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|-------|------|------|-----|------------------|---------------------|--------------|---------------|-----------------|
| /today (load, menu, dialog, keep, remove, forced 404/409/500) | yes | yes | yes | false | 0 | 0 | 0 | 0 |

375 dark spot check (menu, dialog, forced 500): same zeros. Console lines during the forced 404/409/500 are those responses only (3 per width), none otherwise.

Step 3b:

- Menu: item is an anchor with `hx-get` to the `remove=1` URL, `hx-target="#modal-root"`, `hx-select="unset"`; opening it sends no POST and the DB override (111100) is unchanged. Dialog "Remove override? Fixed Costs - December 2026 goes back to the rule amount 2,296.87 PLN." with keep / remove (form posts `/recurring/10/overrides/2026-12-07/delete`, target `#modal-root`). Same text at all widths: centred 440 px dialog at 1440 and 1024, bottom sheet at 375 (top 608, full width).
- Keep: dialog closes, no non-GET request, DB override and row amount (-1,111.00 PLN) unchanged.
- Remove: DB override row deleted; with no reload the Today row changes from -1,111.00 PLN to -2,296.87 PLN (equals the rule amount in the dialog and after reload), dialog closes (the dialog's HX-Trigger refreshes the list). Visible stale state: none. One "Override removed" flash (one `.rd-flash`). Its position is page top (top -1362 / -1494 / -3109 with scrollY 1438 / 1570 / 3185): off-screen while the user is scrolled to the row. The row change is the visible feedback; same as the earlier "success flashes at page top" suggestion, not a regression.
- Failing remove (forced 404 / 409 / 500 on the delete POST): a visible flash inside the dialog at all widths and in dark (404 "That item was not found. It may have been removed.", 409 "That item changed in the meantime. Reload and try again.", 500 "Something went wrong on our side. Try again."), top 314 / 248 / 539, in view; the dialog stays open, row amount unchanged, no duplicate flash. A real already-removed override (deleted in the DB after the dialog opened) answers 2xx "Override removed" (idempotent delete) and the row shows the rule amount: not an error path.
- Duplicate ids after the remove swap and with the dialog open: 0. `#modal-root` exists once. HX-Trigger events (today-stale, ledger-stale) have listeners on the upcoming list (it refreshed).
- Template diff: no `float`, `/ 100`, `* 100` or `set` block; the URL comes from `UpcomingRowView.remove_url` (empty when no override). Amounts 1,111.00 and 2,296.87 PLN equal the stored override (111100) and the rule amount in the dialog; no new money markup, so non-PLN/JPY formatting is unchanged.

Findings: none blocking. The round-1 UI-review RETURN (unconfirmed destructive remove) is fixed.

Screenshots (viewed, scratch, not committed): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/ec9197ac-36a8-49ff-be1d-ab7143134d25/scratchpad/ar/{desktop,tablet,mobile}__dialog.png, __after_remove.png, __err404/409/500.png, mobile-dark__menu.png, mobile-dark__err500.png. Checked: dialog fit and contrast at each width and in dark, error flash in view above the sheet at 375, row amount after remove.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[menu open with override, remove override dialog, keep, Escape, remove, forced 500 and 409 on remove], /ledger?view=recurring[menu open] x 1440/1024/375 x light/dark
Round 2, reviewed at 4b1fd53b on a scratch copy of data/demo.sqlite (migrated, login user, rules 10/24/28 re-dated, overrides on 10 and 28; restored before each width x theme run). Diagnostics zero at every width and theme (no horizontal scroll, no overflow, no duplicate ids before or after the swap, no console errors, no request failures). Screenshots (scratch, not committed): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/ec9197ac-36a8-49ff-be1d-ab7143134d25/scratchpad/uir/shots2/<width>_<theme>__<state>.png.
FINDINGS:
  - Round 1 RETURN resolved: /today "remove override" deleted with no confirm (upcoming-row.html:79-86). Fix fbac7859: the item hx-gets /recurring/10/overrides/new?occurrence_date=2026-12-07&remove=1 into #modal-root and opens the shared "Remove override?" dialog ("Fixed Costs · December 2026 goes back to the rule amount 2,296.87 PLN.", keep / remove), the same one Ledger and Plan · Year use. Verified at 1440/1024/375 light and dark: centred dialog at 1440/1024, bottom sheet at 375, legible in both themes, keep 48 px / remove 48 px, focus lands on keep; keep and Escape post nothing and the row stays -1,111.00 PLN; remove posts once, closes the dialog and reverts the row to -2,296.87 PLN without reload, and the menu loses "remove override"; forced 500 and 409 keep the dialog open with an in-dialog flash ("Something went wrong on our side. Try again." / "That item changed in the meantime. Reload and try again.") and the row unchanged (*__today_remove_dialog.png, *__today_after_remove.png, 375_dark__today_remove_500.png).
  - No regression: /ledger?view=recurring menu at 375 light and dark is the same sheet (promote, override, skip next, edit, delete, cancel; 52 px rows) and renders clean at 1440/1024 (375_light__ledger_menu.png, 375_dark__ledger_menu.png).
SUGGESTIONS:
  - Round 1 suggestions stand (ISO dates in confirms and the stale flash; stale row stays after a 409 on /today; stale promote dialog stays on the handled date; success flashes on /today render at page top, here "Override removed" at top -1362 / -1494 / -3077; pre-existing /ledger 375 override detail rows overlap month and amount).
  - Shared dialog, pre-existing and not in this diff: Tab from "remove" leaves the dialog to "skip to content" before cycling back, and after keep focus goes to the body, not back to the row menu button. Trap focus and return it to the trigger in fragments/dialogs/dialog.html.
VERDICT: PASS
