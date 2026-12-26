# Frontend visual audit: guide v5 placeholders, the rest (#811)

Change: `domain/guide.py` (fact types), `services/guide_facts.py`, `web/guide_view.py`, `web/guide_view_facts.py`,
`web/guide_copy_steps.py`, `web/guide_page.py` and `web/routers/guide.py` (the tour card builds the facts). No template,
CSS or JS edit: only card text changes. Branch `wi/feat/guide-rework/811`, base `origin/feat/guide-rework`.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| step 1 done | `/accounts` | one account, 4,240.00 opening | "Main A is in, with 4,240.00 PLN. Have savings or cash too? ..." |
| step 2 | `/accounts` | one account | body "4 things to know on this page." and the Balance point names the account |
| step 3 done | `/settings?tab=categories` | 1 income, 2 expense | "You have 1 income category and 2 expense categories." |
| step 4 done | `/ledger` | expense entry, no budget | "{entry} is in Actual, ..." plus "Once you set a budget, it counts as spent." |
| step 9 done | `/ledger?view=upcoming` | planned in 7 days; today, overdue, later period | variants; Promote point starts "Due in 7 days." |
| step 9 promoted | `/ledger?view=upcoming` | promote task ticked | one body line, no points, one ticked task row |
| step 11, 12 | `/plan?tab=budget` | one budget | period point with month and dates; scope list "every november" |
| step 15 | `/today` | no set aside | per-day with days left, period bar with dates, afford without the goal clause |
| tours | `/settings?tab=categories`, `/plan?tab=year` | anchor not set | income anchor point names the income category; year point counts |

## Behaviour contract (Step 3b)

1. No template arithmetic: no template changed; amounts go through `money.format_figure`, dates through
   `view_models.day_month` and `month_name`.
2. Rendered equals service: `tests/contract/test_guide_v5_placeholders_rest.py` asserts the exact strings against
   `guide_facts.build`; a second user's names and amounts are absent.
3. A failing save keeps the existing flash paths; this change adds none.
4. Guide JS unchanged (gzip total as before).

## Findings

Run (ui-reviewer, 96762bbb): temp DB, uvicorn on 127.0.0.1, Playwright, `color_scheme` light and dark; user 1 staged
step by step, user 2 with every fact under other names and amounts, user 3 fresh. 118 captures in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/`
(`<state>__<width>__<theme>.png`, `__view.png` for the viewport; cards expanded at 375).

| State | Route | Widths | hscroll | overflow | dupIds | console | reqfail |
|---|---|---|---|---|---|---|---|
| fresh: step 1 body, year, categories, today and accounts tours | `/accounts`, `/plan?tab=year`, `/settings?tab=categories`, `/today` | 1440, 375 | false | 0 | 0 | 0 | 0 |
| s01 done (1 account; 2 accounts) | `/accounts` | 1440, 1024, 375 | false | 0 | 0 | 0 | 0 |
| s02 body (1 account; 2 accounts) | `/accounts` | 1440, 1024, 375 | false | 0 | 0 | 0 | 0 |
| s03 done, s04 done | `/settings?tab=categories`, `/ledger` | 1440, 375 | false | 0 | 0 | 0 | 0 |
| s06, s08 later period | `/ledger?view=upcoming` | 1440, 375 | false | 0 | 0 | 0 | 0 |
| s09 due, today, overdue, later, promoted | `/ledger?view=upcoming` | 1440, 1024, 375 | false | 0 | 0 | 0 | 0 |
| s11 body (calendar; anchored), s12 body | `/plan?tab=budget` | 1440, 1024, 375 | false | 0 | 0 | 0 | 0 |
| s15 body (anchored; calendar) | `/today` | 1440, 1024, 375 | false | 0 | 0 | 0 | 0 |
| tours: year (2 unbudgeted; none), categories anchor (not set; set) | `/plan?tab=year`, `/settings?tab=categories` | 1440, 375 | false | 0 | 0 | 0 | 0 |

Strings against the seeds (today 2026-12-26, calendar period 1 dec - 31 dec; anchored 1 dec - 9 jan before the
10 jan first payday): "Main A is in, with 4,240.00 PLN" (`money.format_figure(424000, "PLN")` = 4,240.00); "Main A and
1 more are in"; "4 things to know" over 4 points; "1 income category and 2 expense categories"; "Bakery run is in
Actual ... counts as spent"; "Acme payroll ... 10 jan, is in a later period"; "Utilities A ... 3 jan, in a later
period"; step 9 "due 29 dec" / "Due in 3 days", "due today", "was due 20 dec" / "Overdue 6 days" (the row reads
"overdue 6 days"), "due 5 jan, in a later period"; promoted body "It's a happened entry now, in Actual." with the
ticked task and no points; "December: 1 dec – 31 dec, a calendar month." and "December: 1 dec – 9 jan. It takes the
name ..."; step 12 "every december"; Today "15 days left" (page: "15 days until next income"), "6 days left" with
calendar months; Year "2 expense categories without a budget" (page: "2 categories without a budget"); anchor point
"Choose Salary A here" / "The paydays of Salary A". No user 2 name or amount in any card text (checked over all 118
captures). Fresh user: every line reads placeholder-free. The text fits the card at 375 with the pager whole in every
state (screenshots viewed); the five signals are zero everywhere.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /accounts[s01 done x2, s02 body x2, fresh step 1, accounts tour], /settings?tab=categories[s03 done, tour anchor not set/set, fresh tour], /ledger[s04 done], /ledger?view=upcoming[s06 later, s08 later, s09 due/today/overdue/later/promoted], /plan?tab=budget[s11 calendar/anchored, s12 body], /plan?tab=year[tour 2 unbudgeted/none, fresh], /today[s15 anchored/calendar, fresh tour] x 1440/375 (1024 for s01, s02, s09 due, s11, s15) x light/dark
FINDINGS:
  - Round 1, closed at f3bd8534: handoff+UX /plan?tab=year[tour, every expense category budgeted] @ 1440 and 375 light/dark: point 4 reads "No budget yet. Every expense category has a budget." The label contradicts the line, no "without a budget" row is on the page to light, and v5 has no such variant (not under Differences). Drop the point's fact text when n is 0, or list a reworded variant. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/t-year-none__1440__light__view.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/t-year-none__375__dark__view.png; src/budget_planner/web/guide_view_facts.py:234-235, guide_copy_steps.py:194)
  - Round 1, closed at f3bd8534: UX /ledger?view=upcoming[s09 done, newest planned item in a later period, other planned rows in this period] @ 1440 and 375 light/dark: the Promote point says "Due in 10 days." (the newest item, 5 jan) while its ring and badge 3·4 sit on the first row of this period, which reads "overdue 6 days". The point names a row that is not the one lit. Give the Due clause only when the newest item is in this period (`_later`), or take it from the lit row. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/s09-later__1440__light.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/s09-later__375__light__view.png; src/budget_planner/web/guide_view_facts.py:267-271)
  - Round 1, closed at f3bd8534: handoff /plan?tab=budget[s12 body] @ 1440 and 375 light/dark: v5's step 12 row ends "every {month} covers {month} each year"; the shipped body stops at "The narrower one wins." without it, and the spec's Differences list does not name the cut. Add the clause or list the difference with its reason. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out/s12-body__375__dark__view.png; src/budget_planner/web/guide_copy_steps.py:188)
SUGGESTIONS:
  - Dates print "3 jan", "1 dec" (`view_models.day_month`) where the spec's placeholder rule says the Upcoming header format "07 oct"; the page headers beside the card read "01 dec". Guide-wide and older than #811 (anchor step, #799): one follow-up for every guide date.
  - Today's period bar point says "from 1 dec to 9 jan" (inclusive last day, as the spec asks) next to the page caption "1 DEC → 10 JAN"; the two disagree by a day at a glance. A caption or copy alignment belongs to a follow-up.
  - Step 2 at 375: the body says "4 things to know" while the pager reads "1 of 3" (points 1 and 3 share a badge); consider counting holes or letting the pager say points.
ROUND 2 (f3bd8534, 20 captures in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/ur811/out2/`, 1440 and 375, light and dark, signals all zero, no user 2 text): Year tour with 2 unbudgeted reads "2 expense categories without a budget."; with every category budgeted point 4 is gone, points 1-3 and "1 of 3" stay (r2-t-year-none__375__dark__view.png). Step 9 with an overdue item in this period and a newer later one names the lit row: "Dentist C was due 20 dec" and "Promote. Overdue 6 days." on the row reading "overdue 6 days" (r2-s09-overdue-plus-later__1440__dark.png); a later item alone keeps the general Promote text and the later-period body (r2-s09-later-alone__375__light__view.png). Step 12 ends "Every december covers december each year." (r2-s12-body__375__light__view.png). Spec Differences now list the Year-tour count, the step 12 swap and the Due clause; the `GuideFacts.account` comment is fixed. Every round 1 finding is closed.
  Round 2 suggestion: with a later-period item alone, step 9's points 3 and 4 light nothing and the pager shows no count; consider dropping them there.
VERDICT: PASS
