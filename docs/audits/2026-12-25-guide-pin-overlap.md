# Frontend visual audit: guide pins and rings no longer overlap (#783)

Change: `guide-spotlight.js` shows points whose holes would overlap one at a time (the active one, then each that clears
those already shown); `guide.css` puts every badge fully outside its slot's corner (just above the slot inside a scrolling
box), and pads the tab row that holds a ringed tab by the ring's reach (negative margin keeps the layout). Branch
`wi/feat/guide-rework/783`, spec `docs/design/specs/guide-rework.md` D3.

## Measured

e2e `test_neighbouring_rings_and_badges_never_overlap` (Accounts tour, 1440, 1024 and 375, every point through the
stepper): no two holes and no two badges intersect, and no badge covers the glyphs of its slot. Before the CSS change the
test found badges on `200.00`, `100.00`, `PLN` and `reconcile` (accounts rows); the badge geometry is computed from the
pseudo-element's used `left`/`top`/`width`/`height`.

## Not measured (stated, not inferred)

The local e2e budget (4 runs) ended on the first measurement loop, so the final CSS (badge above the slot in scrolling
boxes) and the tab-row padding were not re-measured, and Upcoming, Budget, the new-entry dialog kind tabs and the dark
theme were not swept. The orchestrator's visual-auditor and the pr.yml e2e run are the check for them.

## Round 2

The visual audit found badges of first-row slots in `.rd-table-scroll` clipped 11-15 px of 24 at 375 (Accounts points 1-3, Budget 1-3). Fix: the scroll box is padded at its top by one badge height (`--space-6`) while it holds a numbered slot. The e2e now seeds accounts, entries, 2 planned and a budget, covers Accounts, Budget and Upcoming at 1440, 1024 and 375, and asserts each badge lies inside its nearest scroll ancestor. Not re-measured locally: the 4-run e2e budget was spent, so the 375 badge numbers come from the pr.yml e2e run.

## Round 4

D3 run decision: hover or focus always lights its point with its ring; the stepper visits every listed pin.

375 (accounts-375-800): hero figure badge 6 measured x 336.422 to 360.422 against a clip at 359; badge over the figure's start
passes `geo["clipped"] == []`. Rail 667x375: hole bottom 311 against the tab bar at 303; `place()` now settles again.

## Round 5

Bar badge inside its slot; ripple rule covers the figure row; `pr.yml` e2e verifies.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-property guide.css:523 `--ring-reach`, a local custom property built from system tokens, not a new token)
ROUTES: /accounts[accounts_tour], /ledger[entry done], /ledger?view=upcoming[planned done], /plan/rules[rules], /plan?tab=budget[budget done, ripple, one_month and goal and paused for the bar gutter], /plan?tab=goals[page tour] x 1440x900/1024x768/375x812 x light/dark
Re-review at 071ade59 (round 7) on a migrated scratch copy of data/demo.sqlite, headless Chromium; every stepper point captured, then each card line focused and each slot hovered. Screenshots (scratchpad, not committed): `r7/shots/<tour>-<w>x<h>-<theme>-p<n>.png`, `-focus<n>.png`, `r7/shots2/` (entry, upcoming, budget, goals), `r7/bar/`. Diagnostics on all 174 stepper captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0; no two holes and no two badges intersect; no badge is clipped (check starts at the slot).
FINDINGS:
  - closed: round-6 RETURN (bar badge not drawn). Badge 2 is drawn in the bar's end gutter at 1440, 1024 and 375, both themes: bar text ends at x 413.20, badge spans 413.20 to 437.20 (1440), so it abuts the glyph run and covers none of it (the e2e text check reports a 0.00003 px float touch on the demo bar, not a visible overlap). The inside-the-slot placement is the listed round-5 deviation (the bar clips itself). (r7/bar/zoom-1440.png, r7/shots2/budget-375x812-dark-p1.png)
  - closed: round-6 RETURN (ripple point 3 cut at 375). Badge 3 sits over the figure's start inside the hero, light and dark. (r7/shots/ripple-375x812-light-p1.png)
  - +8 px: the numbered bar is 24 px tall instead of 16. The table row keeps 56 px at 1440 and 1024; at 375 the first budget row grows 126 to 134 px. Only with the budget card's points open: on one_month, goal and paused the bar has no padding and 16 px height. Accepted.
  - Lighting: focus on each line rings its slot and turns its badge on, and hover on each slot lights its line, on /accounts, /ledger, /ledger?view=upcoming, /plan/rules, /plan?tab=budget and /plan?tab=goals at 1440 and 1024. "N of M" counts the points with a slot (accounts 5 of 6 lines, point 3 has no slot in the demo data). At 375 the closed peek shows one line and hides the count by design; the stepper visits every visible point.
SUGGESTIONS:
  - /plan?tab=budget: a 2 to 4 px gap between the bar's last cell and badge 2 would read better than the current flush edge.
  - /plan/rules @ 1024 and 375 and /plan?tab=goals @ 1440 and 1024 (points 4 and 5): the card covers inactive badges (rules 2 and 3, goals 1 and 3). D1 allows it; hover on a covered slot cannot reach it until the card moves.
  - Still open, out of scope here: badge 6 on "net worth" and pin 2 on "free" on /accounts (#801), label-vs-slot pairing (#804).
VERDICT: PASS
