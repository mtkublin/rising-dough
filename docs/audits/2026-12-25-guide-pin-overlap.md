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
