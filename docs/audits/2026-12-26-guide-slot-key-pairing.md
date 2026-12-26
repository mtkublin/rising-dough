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

## Signals (ui-reviewer sweep, b7896830 + tests-only 80dadea2)

Scratch DB (fresh users with system categories, seeded over HTTP, guide walked to the step), reduced motion.
Signals are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, the same
in light and dark. Screenshots: scratchpad `ur804/shots/<state>__<width>__<theme>__{full,rest,focus<n>,kfocus<n>}.png`.

| State | Route | 1440 | 1024 | 375 | Line labels -> slot keys | Badges at 1440 / 1024 / 375 |
|---|---|---|---|---|---|---|
| accounts tour, no goal | `/accounts` | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 1,2,3,4 -> 1,4,5,6 | 1,4,5,6 / 1·4,5,6 / 1·5,6 |
| accounts tour, goal + set aside | `/accounts` | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 1..5 -> 1,2,4,5,6 | 1,2,4,5,6 / 1,2·4,5,6 / 1·2·5,6 |
| rules, bill only | `/plan/rules` | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 1,2 -> 1,4 | 1,4 (all widths) |
| step 5 done | `/ledger` | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 1 -> 4 | 4 (all widths) |
| step 14 done | `/plan?tab=goals` | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 1,2 -> 2,6 | 2,6 / 2,6 / 2·6 |

Pairing (focus with the pointer parked, and hover, every line, both themes): each line rings the hole holding
its slot key and no other; on `/plan/rules` line 2 rings slot 4 (the row ⋮) and slot 2 is never lit; the
transfer line rings the transfer amount; "Set aside" rings the goal's saved amount. Step 3b: the template diff
adds one attribute (`data-guide-slot="{{ pin.slot }}"`), no arithmetic, `float` or literal; swap target
`#guide-card` unchanged; guide.js + guide-spotlight.js 7157 B gzip (limit 8000).

## UI review
LAYERS design-system=on: base-ui=on handoff=none (brief: docs/design/guide-rework/ D3, D12; docs/design/specs/guide-rework-copy.md)
CHECK-UI: PASS
ROUTES: /accounts[tour no goal, tour goal], /plan/rules[bill only], /ledger[step 5 done], /plan?tab=goals[step 14 done] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /accounts[tour no goal] @ 1440 light: card line 2 "Reconcile" rings the right hole but its badge reads 4 (⋮ reads 5, net worth 6 for lines 3, 4); D12 renumbers the points and D3 badges carry the point's number, so the user reads "2" on the card and "4" on the page. The badge prints the slot keys `ns.join('·')` where it must print the lines' labels (ur804/shots/accounts-nogoal__1440__light__focus2.png; src/budget_planner/web/static/rd/js/guide-spotlight.js:105).
  - RETURN handoff same defect on /accounts[tour goal] @ 1440 dark (line 3 badge 4: accounts-goal__1440__dark__focus3.png), @ 375 dark (joint badge 1·5 for lines 1 and 3: accounts-nogoal__375__dark__focus2.png), /plan/rules[bill only] @ 1440 light (line 2 badge 4: rules-bill__1440__light__focus2.png), /ledger[step 5 done] @ 1024 dark (line 1 badge 4: ledger-transfer-done__1024__dark__kfocus1.png), /plan?tab=goals[step 14 done] @ 1440 light (lines 1, 2 badges 2, 6: goals-done__1440__light__kfocus2.png). Fix: pair by slot, print the label (map each slot in `ns` to its line's `.rd-guide-pin` text), and assert badge text = line label in the e2e.
SUGGESTIONS:
  - Pre-existing, not from #804: on /accounts @ 375 the reconcile control is hidden, so line "Reconcile" lights nothing and the stepper reads "1 of 3" beside four lines (accounts-nogoal__375__dark__focus2.png); GU1.10 asks for a phone fallback or a drop. Follow-up issue.
  - A focused line loses its ring when the card re-places out from under a resting pointer (mouseout on the old line clears `hovered`; rules-bill__1440__light__focus2.png vs __kfocus2.png). Keyboard-only use is fine.
VERDICT: RETURN
