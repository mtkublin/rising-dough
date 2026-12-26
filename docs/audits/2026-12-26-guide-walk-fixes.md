# Visual audit: guide walk fixes (#816)

## Change
Guide card behaviour only (no copy, no CSS), reviewed at 92ff8007:
- (a) a failed overlay-tour "got it" POST keeps the card open (`guide.js:178`, now `event.detail.xhr?.status < 400`);
- (c) the spotlight stepper total counts every card line (`guide-spotlight.js:153`);
- (d) a done step card off its own page carries no pins (`guide_view.py` `_done_card`, `path` argument);
- (e) the phone peek focus observer attaches only for a card with `[data-guide-slot]` (`guide.js:241`);
- the anchor-done interrupt card now gets `where` ("now on Upcoming") on its page, like every other done card.

JS gzip: guide.js 3117 + guide-spotlight.js 4784 = 7901 B (limit 8000).

## Routes and states
Scratch copy of `data/demo.sqlite` (owner seeded, migrated, first-visit tours on), uvicorn on 127.0.0.1:8816. Each at 1440, 1024 and 375, light and dark:
- /today page tour (first visit or ⋮ menu), stepped with next to the last point; 375 also peek open.
- /accounts page tour, same.
- /ledger?view=upcoming page tour, same.
- /today feedback overlay tour: open, "got it" answered 500, "got it" aborted (network error), "got it" OK.
- Step 5 transfer done: on /ledger (on its page) and on /today (off its page).
- Step 7 anchor done (interrupt card): on /ledger?view=upcoming (on its page) and on /today (off its page).

84 rows (14 per width x theme).

## Signals

| Rows | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|------|------|------|------|------|------|
| page tours, 3 routes x 1440, 1024 x light, dark (24) | false | 0 | 0 | 0 | 0 |
| page tours, 3 routes x 375 x light, dark incl. peek (18) | false | 0 | 0 | 0 | 0 |
| overlay open, got-it OK x 6 (12) | false | 0 | 0 | 0 | 0 |
| overlay got-it 500 x 6 | false | 0 | 0 | 1 (the forced 500) | 0 |
| overlay got-it network error x 6 | false | 0 | 0 | 3 (htmx sendError log of the forced abort) | 1 (the forced abort) |
| step cards transfer, anchor on and off page x 6 (24) | false | 0 | 0 | 0 | 0 |

The console errors and request failures are the forced failures themselves.

Measured per row:
- Stepper: /today "1 of 6" to "6 of 6", /accounts "1 of 5" to "5 of 5" (five lines; Over dropped, no account over), /ledger?view=upcoming "1 of 6" to "6 of 6", with next disabled on the last point. The total equals the line count at every width; every line had a hole (375 merges 1 4 5 on /accounts and 3 4 on Upcoming into one hole).
- Off-page done cards (transfer and anchor on /today): no `[data-guide-slot]`, no hole, no ring, no stepper, no `where` line at every width. On page: transfer one line (slot 4) with "now on Ledger", anchor one line (slot 1) with "now on Upcoming".
- got-it 500: card stays, no `guide_tours_seen` row, flash "Something went wrong on our side. Try again." plus the card's failed line; got-it OK afterwards closes the card and writes the `feedback` row.
- got-it network error: the card closes and no row is written (finding below).

## Step 3b
- No template touched; no arithmetic. The transfer done body's amount (21.93 PLN, Checking to Credit Card) matches the Transit row shown on /ledger.
- `hx-post` got-it target exists once before and after; no duplicate ids after any swap.
- Failing save: 500 now visible and the card stays; network error loses the card (finding).

## Screenshots
Scratch, not committed: `scratchpad/r816/shots/<width>-<theme>-<name>.png`. Viewed: 1440-light-overlay-open, 1440-light-overlay-gotit-500, 375-dark-overlay-gotit-500, 1024-light-overlay-gotit-neterr, 1440-light-step-transfer-done-onpage, 1440-light-step-transfer-done-offpage, 1440-dark-step-transfer-done-offpage, 375-light-step-transfer-done-offpage, 375-dark-step-transfer-done-onpage, 1440-light-step-anchor-done-onpage, 375-dark-step-anchor-done-onpage, 1440-light-tour-accounts, 1024-light-tour-accounts, 1440-dark-tour-today.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (design references read: docs/design/specs/guide-rework.md D6, docs/design/specs/guide-rework-copy.md, docs/design/guide-rework/pages/steps)
CHECK-UI: PASS
ROUTES: /today[tour, overlay got-it 500/network error/OK, transfer done off page, anchor done off page], /accounts[tour], /ledger[transfer done on page], /ledger?view=upcoming[tour, anchor done on page] x 1440/1024/375 x light/dark
FINDINGS:
  - Closed in round 2 (was RETURN) behaviour /today[overlay feedback tour, got-it network error] @ 1440, 1024, 375 light and dark: a got-it POST that never reaches the server (status 0) still closes the card. `event.detail.xhr?.status < 400` is true for 0, so `dropDialogCards` runs; no `guide_tours_seen` row is written, and the user loses the card without a "not saved" line. Acceptance criterion (a) covers every failed POST. Fix: also require `event.detail.successful` and status > 0, like filters.js:38 and skeleton.js:37 (`successful && status > 0 && status < 400`), and add the abort case to `test_a_failed_got_it_leaves_the_card_open`. (scratchpad/r816/shots/1024-light-overlay-gotit-neterr.png, 1440-dark-overlay-gotit-neterr.png, 375-light-overlay-gotit-neterr.png; src/budget_planner/web/static/rd/js/guide.js:178)
  - Checked, no finding: the anchor-done interrupt card now shows "now on Upcoming" on /ledger?view=upcoming. That is right. Spec D6 says the card shows `now on …` on arrival, and every other done card already shows it on its own page (transfer: "now on Ledger"). The step boards do not draw a done card on its own route, so they do not contradict this. Off its page the line is absent.
SUGGESTIONS:
  - At 375 the collapsed peek of a done card on its own page now holds three rows (step line, "now on …", the first line cut to "This…"/"Your…"). This was already true for the other done cards; consider dropping the `where` row from the collapsed peek.
  - The card's failed line after a 500 reads "Not saved: the app couldn't reach the server. Try again; the step stays open.", while the flash says the server failed. For a tour, "the step stays open" is also off. A tour-specific failed line would read better (a copy change, so it needs the spec).
  - Older issue at 1024: on /accounts the set-aside hole for slot 2 cuts the text "13,800.00 set aside · 3,191.29 free" at "3,191"; the rest runs under the reconcile column (1024-light-tour-accounts.png).
ROUND 2 (a8fb066a): `guide.js:178` now drops the card only when `xhr.status > 0 && < 400`. Re-checked /today feedback overlay got-it at 1440 and 375, light and dark: answered 500, then aborted (`route.abort`). The card stayed both times, no `guide_tours_seen` row was written, and the failed line "Not saved: the app couldn't reach the server…" showed. On abort the offline panel also showed ("You're offline … retry now"). A retry then closed the card and wrote the `feedback` row. Round-1 passes held at both widths and themes (56 rows): steppers /today 6 of 6, /accounts 5 of 5, /ledger?view=upcoming 6 of 6, with next disabled at the end; off-page done cards had no slots or holes; on-page done cards had one line plus "now on Ledger" / "now on Upcoming". The five signals were false or 0 except the forced 500 and abort. check-ui PASS. Screenshots: scratchpad/r816/shots/{1440,375}-{light,dark}-overlay-gotit-{500,neterr,ok}.png (viewed 375-light-overlay-gotit-neterr).
VERDICT: PASS
