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
