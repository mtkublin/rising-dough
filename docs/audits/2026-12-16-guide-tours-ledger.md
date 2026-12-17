# Visual audit: Ledger page tours (#350)

Skill run at 75c6bb69 (scratch DB, demo copy, 3 deleted, 43 overdue): `/ledger?view=upcoming`, `/ledger/recently-deleted` x 1440/1024/375 x light/dark, five signals 0. No layout shift. Step 3b: no hx, form or arithmetic added.

Re-sweep at 94da7b9c: upcoming rest plus lines 1-6 x 1440/1024/375 x light/dark, deleted at 1440 light; five signals 0; focused slots clear of the card, holes hug (35/35). Decided: slots 3 and 6 are 0x0 at 375.

Re-render at 4604ca27: upcoming rest, lines 2, 4; deleted rest, line 3; 1440/1024/375 x light/dark; five signals 0, no shift.

Screenshots: scratchpad `a350/`, `a350r/`, `a350rr/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: upcoming[rest, lines 2, 4], recently-deleted[rest, line 3] x 1440/1024/375 x light/dark
FINDINGS:
  - Re-review at 4604ca27: earlier RETURN closed; every badge whole, none clipped.
  - Re-check at 790e0ce9: slot 4 on the ⋮ button, badge whole, spotlight hugs it, no shift (768 too).
SUGGESTIONS:
  - Badges in the table cover the ⋮ top dot, the overdue net's cents and "override"'s tail.
VERDICT: PASS
