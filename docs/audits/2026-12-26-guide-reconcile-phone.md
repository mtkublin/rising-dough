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
Round 1 (a71f19e6): RETURN, the Reconcile line dropped at 375 against the phone board. Fixed in 6bfe0264.
Round 2 (6bfe0264): RETURN, two page-tour lines lit nothing (accounts Over, upcoming Type @ 375). Scratch demo copy, /accounts and /ledger?view=upcoming tours, the accounts_tour step, rules and categories tours and steps, 375 and 1440, light and dark; 100 rows, all five signals 0/false.
Round 3 (d5c16ead): both closed. /accounts tour @ 1440 and 375 light+dark: Over dropped server-side (no account over), lines 1-5 (slots 1 2 4 5 6), every line one hole, "1 of 5"; @ 375 Reconcile rings the row ⋮ (badge "1·3·4"). /ledger?view=upcoming @ 375 light+dark: six lines, six slots lit, "of 6"; line 6 "Type is under filters." rings the filters button at "6 of 6" (375-dark-tour-upcoming-type6.png). 40 rows plus 2 stepper captures, all five signals 0/false.
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md (+ docs/design/guide-rework/pages/tours/accounts.html, accounts--open.html; D12; GU1.10)
CHECK-UI: PASS
ROUTES: /accounts[tour, step accounts_tour, peek, next], /ledger?view=upcoming[tour, peek, next], /plan/rules[tour, step], /settings?tab=categories[tour], /today[steps] x 1440/375 x light/dark
FINDINGS:
  - Closed (round 1): accounts_tour step @ 375 light+dark now matches the board: line 3 "Reconcile is in the account's ⋮ menu." rings the row ⋮ (merged hole with Balance and the ⋮ line, badge "1·3·4"), lines 1-5, "1 of 5", body without a count; 1440 unchanged (lines 1-5, holes 1 2 4 5 6). Promote on upcoming @ 375 reads "Promote is in the row's ⋮ menu." and rings the ⋮ (hole "3 4").
  - Closed (round 3) UX /accounts[page tour] @ 375 and 1440, light+dark: line 3 "Over" lights nothing (no account is over) and the stepper reads "1 of 5" beside six lines; #812's criterion "the stepper count equals the visible line count" fails on the tour path (the step path drops slot 3 server-side, the tour path does not). Same on base; round 1's JS drop hid it, the revert brings it back. GU1.10: a point whose data is missing is dropped, never left pointing at nothing. Fix: apply the step's pin-needs filter to the page-tour pins. (scratchpad/r812/shots/375-dark-tour-accounts-peek.png, 1440-light-tour-accounts.png; src/budget_planner/web/guide_pin_needs.py)
  - Closed (round 3) UX /ledger?view=upcoming[page tour] @ 375 light+dark: line 6 "Type" lights nothing (the type filter sits behind "filters" on a phone) and the stepper reads "of 5" beside six lines (375-light-tour-upcoming-next.png). Same on base. Fix: a phone fallback on the filters button (D12) or drop it below 48rem. Either finding may instead be split to a follow-up by an orchestrator decision line with its issue number.
SUGGESTIONS:
  - /accounts @ 1440: the Reconcile line shows unclamped while point 1 is active (1440-light-tour-accounts.png); the other inactive lines clamp to one line.
  - Pre-existing: a step card shown off its page lights that page's same-numbered slot (step 9 "planned" on /today @ 375 rings "can i afford it?" as Promote). Follow-up.
  - At 375 the Balance, Reconcile and ⋮ holes merge into one ring on the last row (badge "1·3·4"); the board draws Balance separately ("1", then "2·3"). Fine where the row is short; consider pinning Balance on the amount only.
  - 1024 dark /accounts: hole 2 cuts the "free" figure of the set-aside pill; pre-existing.
VERDICT: PASS
