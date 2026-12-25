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

D3 run decision: `lit()` may hide an overlapping neighbour at rest; hover or focus always lights its point with its ring; the
stepper visits every listed pin; "N of M" counts listed pins.

375 (accounts-375-800): the hero figure badge 6 measured x 336.422 to 360.422 against a clip at 359. Badge at the figure's end
still measured right 360.422 (the span itself runs past the clip); badge over the figure's start (`inset-inline: 0 auto`) passes
`geo["clipped"] == []`, 13 passed in `test_guide_spotlight.py`.

Rail 667x375: hole bottom 311 against the tab bar at 303. `place()` now settles again after a layout shift. Not re-measured
(local e2e budget spent): the pr.yml e2e run checks it.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-property guide.css:523 `--ring-reach`, a local custom property built from system tokens, not a new token)
ROUTES: /accounts[accounts_tour, every stepper point], /plan?tab=budget[budget done points 1-3], /ledger?view=upcoming[planned points 3-4], /plan?tab=budget[ripple points 1-3, forecast tab ring] x 1440x900/1024x768/375x812/667x375 x light/dark
Reviewed at 3cd7df56 on a migrated scratch copy of data/demo.sqlite (user 1, guide step set per tour), headless Chromium. Screenshots (scratchpad, not committed): `shots783/<tour>-<w>x<h>-<theme>-p<n>.png` (one per stepper point) and `shots783b/budget-*`. Diagnostics on every capture: horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. No two holes and no two visible badges intersect at any point, width or theme. Reference: the run decision quoted in the brief (lit() may hide an overlapping neighbour at rest; hover or focus always lights; the stepper visits every pin; N of M counts listed pins; badges outside the slot corner, hero figure badge at 375 start-aligned inside the clip).
FINDINGS:
  - RETURN handoff (D3, run decision "badges sit outside the slot corner") /plan?tab=budget[budget, point 2 the bar] @ 1440, 1024, 375, 667x375 light and dark: badge 2 is not drawn at all. The slot is `.rd-bar`, which has `overflow: hidden` (bar.css:14); the scroll-box rule moves its `::after` to `top: -24px` (guide.css:606-609), so the slot clips its own badge completely (measured: `::after` content "2", top -24px, slot ancestor chain `.rd-bar` overflow hidden). On the base the badge sat inside the slot and showed. The e2e clip check starts at `slot.parentElement` (tests/e2e/test_guide_spotlight.py:215), so a slot that clips itself passes. (shots783b/budget-1440x900-dark-p0.png, shots783b/budget-375x812-light-p0.png; src/budget_planner/web/templates/fragments/rows/budget-line.html:11)
  - RETURN handoff (run decision "hero figure badge at 375 start-aligned inside the clip") /plan?tab=budget[ripple, point 3 budget left] @ 375x812 and 667x375 light and dark: badge 3 is cut by the hero's clip (badge x 339-363 against clip right 359 at 375; 315-339 against 335 at 667x375). The phone rule targets `.rd-hero__figure[data-guide-pin-on]` (guide.css:643), but the budget hero's slot is `.rd-hero__figure-row` (fragments/plan/budget-hero.html:8-9), so it keeps the default end corner, -24 px outside. The base drew it inside the corner on phones (`--offset-pin-sm`), so this is new with the change. (shots783/ripple-375x812-light-p1.png, shots783/ripple-375x812-dark-p1.png, shots783/ripple-667x375-light-p1.png)
SUGGESTIONS:
  - Accounts @ 375 and 667x375: badge 6 (start-aligned, per the run decision) covers "net" of the dimmed "net worth" label; badge 5 (row menu) covers the "N" of the dimmed first-row "PLN"; Upcoming @ 375 badge 4 touches the row's "PLN". All are dimmed neighbour text, none is a lit slot's text; D3's flip rule (flip when the corner would cover text) would avoid them.
  - Accounts tour: the card lists 6 points but the stepper says "1 of 5" (1440/1024) and "1 of 4" (667x375), because point 3 (over) has no slot in the demo data and point 4 (reconcile) is hidden on phones; at "3 of 5" line 4 is open. This is base behaviour (points = lines with a slot) and D12's drop-and-renumber, not this change; worth a check against the D12 item.
  - Rail 667x375 (ripple): after "Next point" the active line 3 sits under the stepper row inside the scrolling card body (body scrollHeight 196 vs 129, scrollTop 0); scroll the active line into view in the rail. Base behaviour, not this change.
  - Ripple @ 1440/1024: badge 1 and 2 (hero stats, end corner) touch the bottom of the dimmed hero figure line box; no glyph visibly covered.
VERDICT: RETURN
