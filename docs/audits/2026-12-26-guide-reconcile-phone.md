# Visual audit: accounts tour Reconcile line at 375 (#812)

## Cause
`pages/accounts.css:41` hides `.rd-account__reconcile` on the phone grid (display none), and `fragments/rows/account-row.html:48` puts slot 4 on that cell. The control lives in the row menu there (`accounts_view.py:299`, `phone: True`), closed at rest. Slot 4 had no box, so line 4 lit nothing and the stepper (which counts drawn holes) read "1 of 3" next to four lines.

## Fix (GU1.10, D12), round 3
- Phone pin: below 48rem the reconcile (accounts) and Promote (Upcoming) controls are in the row menu, so the row ⋮ carries their slot: `<span class="rd-guide-menu-slot" data-guide-pin="4|3">` around the menu (`account-row.html`, `upcoming-row.html`; `display: contents` from 48rem so no box on desktop, `inline-flex` below, rule in `components/guide.css`). The spotlight is unchanged for this: it takes the slot elements that have a box. Slots 4 and 5 (accounts), 3 and 4 (Upcoming) share one hole and badge on the phone.
- Wording: `PinCopy.phone_lead` / `phone_text` render beside the desktop text with `u-hide-below-md` / `u-hide-from-md` (`card.html`): "Reconcile is in the account\u2019s \u22ee menu." and "Promote is in the row\u2019s \u22ee menu." (board phone variant, planned--menu).
- Generic drop kept for points with no target at all: `guide-spotlight.js` `draw()` hides a numbered line with no slot element on the page and renumbers the rest. JS gzip: guide.js 3097 + guide-spotlight.js 4864 = 7961 B of 8000 (base 7848, +113).
- The accounts body no longer counts lines ("A few things to know on this page."); `ACCOUNTS_BODY` removed.

## Routes and states
- /accounts accounts tour, seeded account with set-aside: 375 four lines (slots 1 4 5 6, stepper "of 4"); 1024 and 1440 four lines unchanged (the wrapper has no box there).
- /ledger?view=upcoming Upcoming tour: 375 Promote line pinned to the row ⋮.
- Light and dark: tokens only, no colour change.

## e2e
`test_accounts_tour_at_375_keeps_the_reconcile_line_pinned_to_the_row_menu` (tests/e2e/test_guide_spotlight.py): four visible lines, line 2 reads the phone wording, holes cover slots 1 4 5 6, stepper ends "of 4". Contract: `test_the_row_menu_lines_carry_the_phone_wording`.

## Step 3b
No arithmetic in templates (none touched). Rendered numbers are the service values; the only client change is the line label.

## Design deviations
None from the guide-rework spec for the phone pins (they follow the boards). The accounts card body no longer counts lines ("A few things to know on this page."), since the spotlight can hide a line at a width; `ACCOUNTS_BODY` and its special case in `plain_lines` are removed. No other page-tour body counts its lines. Spec Differences line added; `GUIDE_CATALOGUE_HASH` unchanged (hash test rc=0).

## Signals
Scratch copy of `data/demo.sqlite` (owner seeded, migrated), uvicorn on 127.0.0.1:8812, f74d9937. Rows: page tours /accounts, /settings?tab=categories, /plan/rules, /plan?tab=year, /ledger?view=upcoming at 1440, 1024, 375 (375 also peek open and next point); guide step cards with pins (accounts_tour, categories, entry, transfer, anchor, planned, rules, budget, ripple, goal, today, plan_goals) at 375 and 1440. Light and dark. 109 rows.

| Rows | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|------|------|------|------|------|------|
| tours 1440, 1024 x light, dark (20) | false | 0 | 0 | 0 | 0 |
| tours 375 x light, dark (30) | false | 0 | 0 | 0 | 0 |
| steps 375 x light, dark (48) | false | 0 | 0 | 0 | 0 |
| steps 1440 light (11) | false | 0 | 0 | 0 | 0 |

Per row the script checked: visible labels run on from the first, every visible line's slot has a hole, no hidden line's slot has one, each badge reads its lines' labels, the stepper ends "of <visible lines>". All rows pass. Base JS swapped in (same DB): /accounts 375 showed lines 3, 4 dead and "1 of 4" beside 6 lines; /ledger?view=upcoming 375 lines 3, 6 dead; /accounts 1440 line 3 (Over, no account over) dead. The branch hides all of these.

Screenshots (scratch, not committed): `scratchpad/r812/shots/<w>-<theme>-<name>.png`, base JS in `shots-base/`. Viewed: 375-light-tour-accounts-peek, 375-dark-tour-accounts-next, 375-light-step-accounts_tour-peek, 1440-light-tour-accounts, 1024-dark-tour-accounts, 375-light-tour-upcoming-peek, 375-light-tour-rules-peek, 375-light-step-planned-peek, 1440-dark-tour-upcoming.

## UI review
Round 1 verdict below (RETURN on the dropped line); round 3 fixes it, re-review pending.

LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md (+ docs/design/guide-rework/pages/tours/accounts.html, accounts--open.html; spec guide-rework.md D12; requirements GU1.10)
CHECK-UI: PASS
ROUTES: /accounts[tour, step accounts_tour, peek, next], /settings?tab=categories[tour], /plan/rules[tour, step], /plan?tab=year[tour], /ledger?view=upcoming[tour], /today[steps categories..today], /plan?tab=goals[step] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /accounts[tour and step accounts_tour] @ 375 light+dark: the Reconcile line is dropped (lines 1-3 = slots 1 5 6, badge "1·3", "1 of 3/4"), but the phone board keeps it as "Reconcile is in the account's ⋮ menu." pinned on the row ⋮ with badge "2·3" (accounts.html phone variant, accounts--open.html), GU1.10 says "on phones (<48rem) a pin on a control hidden there moves to its fallback control" and D12 "Phone row ⋮ targets: the point is on the ⋮". The record lists no deviation. Fix: at <48rem pin slot 4 on the row ⋮ (slot 5's control) with the board's phone wording, keeping the generic drop for points with no target at all; or list the drop under Design deviations with a reason (it removes what the phone user learns about reconcile, so expect an ESCALATE). (scratchpad/r812/shots/375-light-step-accounts_tour-peek.png, 375-dark-tour-accounts-next.png; src/budget_planner/web/static/rd/js/guide-spotlight.js:192-199)
SUGGESTIONS:
  - /ledger?view=upcoming @ 375: Promote (slot 3) is also a D12 phone row-⋮ target and now drops (a dead line on base, so better than before); same ⋮ fallback as above, follow-up.
  - Pre-existing, not from #812: a step card shown off its page lights the page's same-numbered slot; step 9 "planned" on /today @ 375 rings "can i afford it?" as Promote (375-light-step-planned-peek.png). Follow-up issue.
  - /accounts @ 1440 and 1024: the tour's Over line now drops when no account is over (D12, was dead on base); "all lines as before" holds for every line with a target.
  - 1024 dark /accounts: hole 2 edge cuts the "free" figure of the set-aside pill (1024-dark-tour-accounts.png); pre-existing hole sizing.
VERDICT: RETURN
