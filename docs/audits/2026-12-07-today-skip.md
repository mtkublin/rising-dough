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

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[menu open with and without override, skip confirm, skip ok, stale skip 409, remove override], /ledger?view=recurring[menu open, skip-next confirm, promote dialog, stale promote 409, stale skip 409], /plan?tab=forecast[render] x 1440/1024/375 x light/dark
Reviewed at 2ea9a008 on a scratch copy of data/demo.sqlite (migrated, login user, rules 10/24/28 re-dated, overrides on 10 and 28; restored before each width x theme run). Diagnostics zero on every page at every width and theme (no horizontal scroll, no overflow, no duplicate ids, no request failures; the only console lines are the expected 409 responses). Screenshots (scratch, not committed): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/ec9197ac-36a8-49ff-be1d-ab7143134d25/scratchpad/uir/shots/<width>_<theme>__<state>.png.
FINDINGS:
  - RETURN base-ui+ux /today[menu open, recurring row with override, "remove override"] @ 1440/1024/375 light+dark: the new "remove override" item posts the delete directly, with no confirm (Playwright saw no dialog; the row went from -1,111.00 to -2,296.87 PLN at once and the "Override removed" flash rendered off-screen, top -1301 / -1433 / -3022). Every other place that removes an override (Ledger override rows, recurring-row.html:80 via ledger_view.py:557; Plan year, plan_year_view.py:361/413) opens the "Remove override?" confirm dialog (override-remove-occurrence.html: "<category> · <month> goes back to the rule amount <x>", keep / remove). Removing an override loses the user's entered amount and is not undoable, so the destructive action is unconfirmed and breaks the established pattern without a stated reason. Fix: make the item open the existing confirm (hx-get /recurring/<id>/overrides/new?occurrence_date=<date>&remove=1, hx-target #modal-root, as recurring-row.html does). (1440_light__today_remove_override.png, 1024_light__today_remove_override.png, 375_dark__today_menu10.png; src/budget_planner/web/templates/fragments/rows/upcoming-row.html:79-86)
SUGGESTIONS:
  - Copy: the confirms and the stale flash print ISO dates ("Skip 2026-12-07?", "2026-12-09 is already handled; next occurrence is 2027-01-09") while the same screens label dates "07 DEC" / "7 jan". The Ledger confirm was ISO before this change, so it is not a break; consider the display date format for both (1440_light__today_skip_stale.png).
  - After a stale 409 on /today the stale row stays in the list until reload; refetching the upcoming list on the 409 (or HX-Trigger the stale event) would remove a second dead click. The flash itself is visible at all widths and themes (top 76 / bottom 130).
  - Stale promote dialog stays open with the handled date (09/01/2027) and an active [ promote ]; the flash is visible inside the dialog (top 238 / 172 / 310), so recovery is cancel. Consider re-rendering the dialog for the next occurrence.
  - Success flashes on /today (skip, override removed) render at page top while the user is scrolled down (pre-existing; the row change is the visible feedback).
  - Follow-up, pre-existing and not in this diff: /ledger?view=recurring @ 375 the expanded override rows overlap the month label with the amount ("Nov 2026" over "16,213.97 PLN"; 375_light__ledger_promote_stale.png, recurring-row.html override detail rows). Triage as its own issue.
  - Checked and fine: menu items 44 px (52 px sheet rows at 375), sheet with title and cancel at 375; focus moves into the menu and Tab walks skip -> remove override -> override; confirm texts match the brief (override rows "Skip 2026-12-07? Its override is removed.", plain "Skip 2026-12-09?", Ledger "Skip <date>? An override on that date is removed."); dismissing the confirm posts nothing; promote form action carries ?occurrence_date=; dark theme flash and dialog legible; Plan · Forecast renders sanely at all widths and themes.
VERDICT: RETURN
