# Visual audit: guide steps 5 and 6 (#346)

Skill run at 0d2d4a7f on `/ledger?view=upcoming` (ring, dialog, cancelled, errors, offer, anchor set) and `/plan?tab=budget` (ring on the summary, opened, dialog, cancelled, errors, done tour), light and dark at 1440, 1024, 375, demo copy. Step 3b ok: texts exact, 422 and 500 saves show errors, step stays todo, no template logic. Re-run at b28d6915: all five signals 0 on 114 captures. Screenshots: scratchpad `a346/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[ring,dialog,cancelled,errors,offer,anchor-set], /plan?tab=budget[ring,opened,dialog,cancelled,errors,done-tour] x 1440/1024/375 x light/dark
FINDINGS:
  - fixed: offer actions on own row, inside the card; ring on tab-bar `+` at 375, copy location-neutral; done tour = period, bar, row ⋮, each revealed clear of the card.
SUGGESTIONS:
  - list deviation: offer is a filled primary, board an outline-sm with spotlight.
VERDICT: PASS
