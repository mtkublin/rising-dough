# Frontend visual audit: guide card points pair with page slots by slot key (#804)

Change: `fragments/guide/card.html` (one `data-guide-slot` attribute on each point line) and
`static/rd/js/guide-spotlight.js` (`number()` reads the slot key, not the label text). No CSS edit, no new
style write. Branch `wi/feat/guide-rework/804`, base `origin/feat/guide-rework`.

Scope of this record: the implementer ran the e2e and contract checks below. The viewport sweep (signals per
route at 1440, 1024 and 375) is filled in by the visual-auditor the orchestrator sends; none is claimed here.

## Routes and states to sweep

| State | Route | Setup |
|---|---|---|
| rules, bill only | `/plan/rules` | seeded tours, one rent rule, rules step |
| accounts tour | `/accounts` | two accounts, step 2 |

## Behaviour contract (Step 3b)

1. Pairing: on `/plan/rules` with only a bill the pay point drops; the line labelled 2 carries
   `data-guide-slot="4"` and focusing it rings the hole whose `data-ns` holds 4 and puts `rd-guide-pin--on` on the
   `data-guide-pin="4"` element only (e2e `test_a_dropped_point_still_lights_its_own_slot_on_the_rules_page`).
2. Contract: each rendered line's `data-guide-slot` equals the copy's slot key
   (`tests/contract/test_guide_pin_slots.py`).
3. No arithmetic or `float` in the template diff; badge numbers are the slot keys the holes use.
4. Swap targets unchanged (`#guide-card`); no new failing-save path.

## Findings

Pending the sweep.

## UI review
