# Frontend visual audit: guide v5 skipped-step card, finish rows and entry phone line (#805)

Change: `guide_view.py`, `guide_view_finish.py`, `guide_view_goal.py`, `guide_card.py`, `guide_copy_steps.py`,
`guide_page.py`, `domain/guide.py` (ripple route), `services/guide_tasks.py` + `services/planned.py` (promote tick)
and `fragments/guide/card.html` (one `u-hide-from-md` line, no CSS edit). Branch `wi/feat/guide-rework/805` at
0f3b651c, base `origin/feat/guide-rework`.

Run: `frontend-visual-audit` diagnostic (Step 2 signals) driven by Playwright on the e2e `live_server` (temp DB,
migrated, user 1 seeded; never `data/budget.sqlite`), prod CSP enforced, htmx target-error listener on. Viewports
1440x900, 1024x768, 375x812, each in light and dark (`color_scheme`). Screenshots (viewed, not committed):
`<scratch>/fe805/<state>__<width>__<theme>.png`.

## Routes, states and signals

Every row: 6 captures (3 widths x 2 themes). Signals per capture: horizontalScroll, overflowingElements,
duplicateIds, consoleErrors, requestFailures.

| State | Route | Setup | Signals (all 6) | Checked in the screenshots |
|---|---|---|---|---|
| entry | `/ledger` | 1 account, start, 2 skips | false / 0 / 0 / 0 / 0 | phone line `display:block` at 375, `none` at 1024 and 1440; own line under the body |
| skipped | `/ledger` | entry, skip, back | false / 0 / 0 / 0 / 0 | "You skipped this step." / "Do it now, or go on." / do it now (primary), back, skip |
| after do it now | `/ledger` | click `do it now` | false / 0 / 0 / 0 / 0 | the step's own card, ring on new entry, phone line at 375 |
| planned before | `/ledger?view=upcoming` | 1 planned row, 7 skips | false / 0 / 0 / 0 / 0 | ○ promote it, aside optional |
| planned after | `/ledger?view=upcoming` | `POST /planned/{id}/promote` | false / 0 / 0 / 0 / 0 | ✓ promote it |
| one month | `/plan?tab=budget` | 10 skips | false / 0 / 0 / 0 / 0 | forward button "next: Forecast" |
| ripple | `/plan?tab=forecast` | click "next: Forecast" | false / 0 / 0 / 0 / 0 | lands on forecast, holes 1 and 2 only, NOW ON FORECAST |
| finish, no passkey | `/today` | 3 accounts, 3 categories, 1 entry, 2 budgets, 13 skips, finish | false / 0 / 0 / 0 / 0 | rows ✓ Checking and 2 more, ✓ 3 categories, ✓ an entry, ○ a planned item, ✓ a 1,734.56 budget, ○ a goal; hint under the body |
| finish, passkey | `/today` | same plus one passkey | false / 0 / 0 / 0 / 0 | same rows, no hint |

## Behaviour contract (Step 3b)

1. Swap targets: card actions target `#guide-card`; no `htmx:targetError` and no CSP violation in any run.
2. Failing saves: `do it now` with a forced 500 shows the flash "Something went wrong on our side. Try again." and
   keeps the skipped card (`skipped_do_now_500__1440__light.png`; the console logs the 500 itself). Promote with an
   empty amount returns the dialog with `aria-invalid` and "Enter an amount above 0.00".
3. No template arithmetic: the template diff is one `{% if card.phone_line %}`; "and N more" is computed in
   `guide_view_finish.py:13`.
4. Money: the budget row goes through `money.format_figure` in the base currency (PLN only; no non-PLN path here).
5. Rendered equals service: card "a 1,734.56 budget"; `guide_facts.build().budget_total_minor` = 173456,
   `money.format_figure` = "1,734.56".
6. IDs: 0 duplicates after the `do it now` swap.

## Findings

See the UI review below. Signals: none blocking.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /ledger[entry, skipped, after do it now, do it now 500], /ledger?view=upcoming[planned before, after promote], /plan?tab=budget[one month], /plan?tab=forecast[ripple], /today[finish no passkey, finish passkey] x 1440/1024/375 x light/dark
FINDINGS:
  - Round 1 (bb665277), closed in round 2: RETURN handoff /today[finish no passkey] @ 1440/1024/375 light and dark: the passkey hint renders as the
    uppercase mono step label ("SIGNING IN ON YOUR PHONE TOO? ADD A PASSKEY ..."); board `steps/12-finish.html`
    draws it as a muted sentence-case body line (`g-card__body` + `b-muted`). Not listed as a deviation; a full
    sentence in caps is also hard to read. (finish_nopasskey__1440__light.png, finish_nopasskey__375__light.png;
    `fragments/guide/card.html:84` uses `rd-guide-card__step` for `card.hint`)
  - Round 1, closed in round 2: RETURN handoff (spec): `docs/design/specs/guide-rework-copy.md` still describes the pre-#805 finish and
    chrome. Lines 255-263 list removed constants (`FINISH_PLAN`, `FINISH_PLAN_CATEGORIES`, `FINISH_PLAN_SALARY`,
    `FINISH_PLAN_BUDGET`, `FINISH_LEDGER_PLANNED`, `FINISH_LEDGER_RULE`) and the old `FINISH_LEDGER` text; the
    "Waiting for #799" rows Chrome (line 296) and Finish card (line 299) give the old shipped text ("Rows by the
    counts the view has ...", skipped line not shipped). Only `{expense_category}` in the budget row still waits for
    #799. Line 314 says the promote task ticks through `POST /guide/task`; it ticks from
    `planned.promote_to_actual` (`services/planned.py:210`).
SUGGESTIONS:
  - Pre-existing, follow-up: at 375 the collapsed peek stacks the top line and the where-line in one grid cell, so
    "13 OF 15 · PLAN THE PERIOD" and "NOW ON FORECAST" overprint (ripple__375__light.png, ripple__375__dark.png).
    Cause is `components/guide.css:740` (every `.rd-guide-card__step` in `grid-area: 1 / 1`), from #776/#777; base
    has the same where logic, so any peek step with a where-line shows it.
  - After a promote the step 9 card still says "Nothing has moved yet." and the stepper shows no count (the row it
    pointed at is gone; planned_after__1024__light.png). "✓ Promoted." waits for #799; worth a check there.
  - Step 13 now opens done on arrival, so the body "Then open the forecast tab" and the Spent/Committed/Left points
    are never seen; the approved script routes it there (issue #805 scope add), so a copy question for #799/designer.
  - With one own category the finish row reads "1 categories" (`FINISH_CATEGORIES_COUNT`, `guide_view_finish.py`);
    a singular form would read better (r2_finish__1440__light.png).
ROUND 2 (94702744): /today[finish no passkey] @ 1440/375 light/dark: the hint is `p.rd-muted` (card.html:84),
  sentence case (text-transform none), muted (light #635C55 on body #121010; dark #8A8A80 on #EDEDE6), under the
  body as on board 12-finish.html; signals 0 (no horizontal scroll, duplicate ids, console errors or failed
  requests). Spec: the finish constants (lines 254-266), the Chrome and Finish card rows of "Waiting for #799" and
  the step 9 promote line (`services/planned.py` `promote_to_actual`) now match the code. Both RETURN findings
  closed. Screenshots `<scratch>/fe805/r2_finish__<width>__<theme>.png`.
VERDICT: PASS
