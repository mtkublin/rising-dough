# Frontend audit: Ledger planned/recurring views removed, links re-pointed (T-LU22, issue #498)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU22 at e8452307. Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium, uvicorn on a freshly migrated scratch DB, never data/budget.sqlite).
Seed: 5 accounts (Main with planned and rules, RulesOnly with 2 rules only, PlannedOnly with 2 planned only, Empty, Yen), categories Rent/Fun/Pay/Plain, 18 planned items, 4 rules incl. one formula rule.
Screenshots (viewed): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu22aud/shots/<light|dark>-<1440|1024|375>-<state>.png` (204 sweep captures) plus `rules-*.png` and `forced-<code>.png` from the action pass. Viewed: dialogs (account, category) at 375 dark and 1024 light, rules no-rules state at 375, empty-filter state at 1440, Upcoming and Rules landings.

## Routes and states (each x 1440 / 1024 / 375, light and dark)
/ledger (tabs read "actual n | upcoming n", no planned/recurring tab); /ledger?view=upcoming; /ledger?view=planned, ?view=recurring, ?view=bogus; /plan/rules, ?account_id=2, ?account_id=5, ?category_id=3; /today; /ledger?view=upcoming&all=1&account_id=3.
Dialogs opened from /accounts and /settings and every link followed: account delete (RulesOnly, PlannedOnly, Main, Empty), category dialog (Rent, Fun, Pay, Plain). Today footer. Command palette new entry plus topbar button on /ledger?view=upcoming, /plan/rules, /today, /ledger. Upcoming formula expand.

## Diagnostics
horizontalScroll=0, overflowingElements=0, duplicateIds=0, requestFailures=0 on all 204 captures.
consoleErrors=0 except the 18 captures of the old ?view=planned|recurring|bogus URLs (3 URLs x 6 viewport and theme combos), whose only entry is the browser's "Failed to load resource ... 422" line (see finding 1). The action pass logged 404/409/500/422 resource lines only for the forced failures and one empty create.

## Link and landing checks (hrefs read from the page, then clicked)
- Account RulesOnly (rules only): link "view recurring rules" -> /plan/rules?account_id=2; landing lists Streaming and Flat only.
- Account PlannedOnly (planned only): "view planned items" -> /ledger?view=upcoming&all=1&account_id=3; landing lists Dentist and Car service only (all range, "upcoming · all").
- Account Main (both): "view planned items" -> /ledger?view=upcoming&all=1&account_id=1; landing lists planned items and rule occurrences of Main.
- Account Empty: confirm dialog, no links.
- Category Rent: "3 planned" -> /ledger?view=upcoming&all=1&category_id=3 (Gym, Dentist, Car service plus rule rows), "2 rules" -> /plan/rules?category_id=3 (Flat, Income tax). Fun: "1 planned" / "1 rule" (category_id=4), Pay: "1 rule" only (category_id=5), Plain: "14 planned" only (category_id=6). Each landing showed the filtered rows.
- Today footer "open in ledger →" -> /ledger?view=upcoming; Upcoming opens.
- New entry: Upcoming -> /add?when=planned&dialog=1; Rules -> when=repeats (repeats segment pressed, fixed + monthly); Today and Ledger -> when=happened. Topbar href and palette data-href equal on every page; palette (Ctrl K, type "new entry", Enter) opens the same dialog at all widths.
- Upcoming formula expand: aria-expanded=true, panel visible with "20 % x 8,000.00 Pay = 1,600.00 PLN" (equals the Rules page amount 1,600.00 for Income tax 20%), at all widths.
- Rules empty state (no rules): "No recurring rules." with [ new entry ] (opens repeats dialog), no horizontal scroll at 1440/1024/375. Account filter with no rules: "Nothing matches these filters." with clear filters.

## Step 3b
- Rendered = service: Rules hero for account RulesOnly -749.00 equals Streaming 49.00 + Flat 700.00; category Rent -2,300.00 equals Flat 700.00 + Income tax 1,600.00; /ledger?...account_id=3 net -2,419.80 equals Dentist 180.00 + Car service 2,239.80. Palette/links hrefs equal the view-model URLs (upcoming_url, RULES_URL); templates only print them.
- Templates (rg over touched fragments/pages): no float, /100, *100, set blocks or currency literals. formula.js reads [data-formula-preview] (1 node in the new-entry repeats dialog, 0 on Upcoming, which has no preview form); the formula component was not typed into, so a /recurring/formula/preview round-trip was not exercised (hx-post path is /recurring/formula/preview).
- RECURRING_PATH writers: POST /recurring/1 (edit save) 200, POST /recurring/1/skip?occurrence_date=... 204 (row shows "skipped · undo"), POST /plan/rules/3/delete 200 (row gone), POST /recurring/1/overrides 200, POST /recurring (create) 422 with no category picked (reaches the route, dialog stays open with the validation error; a successful create was not completed).
- Failing saves visible: forced 404, 409, 500 on POST /recurring/1 from the edit dialog show the flash ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side. Try again.") and the dialog stays open.
- Swap targets: #modal-root, #ledger-table, #upcoming-table, #rules-results match once; no duplicate ids after the swaps.
- Money by currency: scratch PLN, JPY account has no rate, so Today/Accounts print "rate unavailable for JPY" (existing behaviour, left out of totals); not part of this change.

## Findings
1. Behaviour (blocking per brief wording: old URLs should redirect or default): /ledger?view=planned, ?view=recurring (and any unknown view) answer 422 with the page "Can't save that ... view must be one of actual, upcoming" (src/budget_planner/web/ledger_types.py:25-30, query_view raises ParamError). Visible, no 500, but bookmarks and old links break and log a console resource error. Fix: map planned and recurring to the Upcoming view (redirect to /ledger?view=upcoming with type=planned / type=recurring) in query_view or the router.
2. Layout, minor, 375 (dark-375-dlg-cat-rent.png): the category dialog "locked by 3 planned · 2 rules" line wraps awkwardly: "locked by" breaks onto its own line, the links spread apart and the "·" separator sits detached ("3 planned    .2 rules"). Cosmetic; .rd-locked in the category dialog CSS.

Verdict: FINDINGS (1 behaviour, 1 cosmetic); all other signals clean.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (brief adds spec docs/design/specs/upcoming-and-rules.md and canvas board CategoryLinks)
CHECK-UI: PASS
ROUTES: /ledger[actual tabs], /ledger?view=upcoming, ?view=planned|recurring|bogus, /plan/rules[filters, empty], /today[footer], /accounts[delete dialogs x4], /settings[category dialog x4], palette new entry x4 x 1440/1024/375 x light/dark (204 captures at 75c8a749, shots in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu22ur/shots`; 0 hscroll, overflow, dup ids, failed requests; console only the expected 422 of ?view=bogus)
Previous findings: (2) locked line wraps per part, clean in light and dark at 375 (dark-375-dlg-cat-rent.png, light-375-dlg-cat-rent.png): closed. (1) see first finding.
FINDINGS:
  - RETURN handoff+requirements /ledger?view=planned|recurring @ all widths, both themes: now 303 to /ledger?view=upcoming&type=planned|recurring (dark-1440-route-old-planned.png). Spec "Retired pages" (D5) and requirements F3.10, F3.5 say 422, no redirect; not listed as a design deviation. Revert to 422, or get an operator go and amend F3.10/F3.5 and the spec (src/budget_planner/web/routers/ledger.py:60,72-74).
  - RETURN handoff /accounts[delete Main, blocked by planned and rules] @ all widths, both themes: one link "view planned items"; board CategoryLinks state delete-account--blocked-planned-rules shows "view planned items" and "view recurring rules", copy "1 planned item and 2 recurring rules" (here "18 planned or recurring items") (light-1024-dlg-acc-both.png, src/budget_planner/web/accounts_view.py:398-399,427-433).
SUGGESTIONS:
  - Ledger tabs (actual | upcoming), category links, Today footer and palette new entry (planned / repeats / happened by origin) match the spec; no change asked.
VERDICT: RETURN
