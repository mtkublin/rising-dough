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
