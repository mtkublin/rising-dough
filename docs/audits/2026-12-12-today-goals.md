# Frontend audit 2026-12-12: T-GS08 Today goals card and no-goals state

Item T-GS08 (#172), branch `wi/feat/goals/T-GS08`. Change: `fragments/today/goals-card.html` (new), `pages/today/index.html` (include, set-aside note), `today_data.py` (`today_goals_view`), `routers/today.py` (passes `goals`), Today goals rules in `pages/today.css`.
Design-Ref: `docs/design/goals-starter/pages/today/today--starter-hidden.html` (layout; release 1 draws no Levi, accepted deviation 1), `docs/design/goals-starter/pages/today/today--no-goals.html`.

## Routes and diagnostics
Route `/today` on the handoff visual seed (scratch DB, frozen 2026-10-31): state `goals` (four goals) and state `goals-empty`, Chromium, light and dark:

| State | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|-------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| goals, no goals | 1440, 1024, 375 | light, dark | false | 0 | 0 | 0 | 0 |

Screenshots viewed (goals dark 1440, goals light 375, no goals light 1440): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/T-GS08/out/. Card: three rows (tag, 10-cell bar, percent, status) under a `Goals` head with `all 4 →`; phone collapses the status under the tag; the empty slot is the dashed invite with `[ new goal ]`.

## Step 3b
- Rendered values equal the services: Emergency fund `72%` `→ nov 2026`, Vacation `116%` `✓ reached`, 100k net worth `34%` `◐ behind`, `all 4 →`, `25,000.00 set aside for goals` (visual seed; the issue's 73% and 71% predate day-based months, T-GS02c). `tests/unit/web/test_today_goals.py` asserts them against `goal_views.today_goals`.
- No arithmetic, `float` or `set` block in the two templates; percent, bar cells, status words and the set-aside line come from `today_goals_view`. No inline `style` or `<script>` in the slot (0 found).
- Swap targets: the `[ new goal ]` link uses `hx-get="/goals/new"` with `#modal-root` (one element); no new form or save on the page, so failing-save checks do not apply. `#today-networth` stays in the out-of-band refresh and carries the set-aside note. Ids added: `today-goals`, `today-goals-title`, `today-set-aside`; duplicateIds 0.
- Levi absent: no Levi heading, image or check-in link on either state (tested).

## Design deviations
- Release 1 has no Levi: the goals slot stands alone as in `today--starter-hidden`; the handoff Today sample statuses read `73%` / `71%`, the app prints the service values.
- The handoff mini-row classes (`rd-gmini*`, `rd-gempty-slot`) were not ported by T-GS06; the slot uses new `rd-today-goals*` rules in `pages/today.css` from tokens only, reusing `rd-goal-tag` and `rd-gbar`.

- Reached status draws in the accent (`rd-now`) as on the board (round 1 fix).
- Invite: plain outlined `rd-btn` and body-size title as on the board; the label stays `[ new goal ]` (issue AC) where the board reads `+ new goal`.
- Set-aside line is not shown on the phone: the existing Today layout hides the net-worth panel below 48rem (base UI kept); the handoff phone board shows it.
- Phone rows: row gap removed so the status sits under the name.
- `[ new goal ]` and the goal links depend on T-GS06e (dialog) and T-GS06d (detail page) and answer 500 until they merge; the AC "opens the new-goal dialog" is verified on feat/goals after #282.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/today--no-goals.html,docs/design/goals-starter/pages/today/today--starter-hidden.html
CHECK-UI: PASS (HINT new-template goals-card.html, covered by the Design-Ref)
ROUTES: /today[goals], /today[goals-empty] x 1440/1024/375 x light/dark, round 2 on f3558040 (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev/out2/)
FINDINGS:
  - Round 1 RETURNs closed: `✓ reached` in the accent (slot_goals_1440_light.png); invite is an outlined `rd-btn`, one filled primary per page (slot_nogoals_1440_dark.png); phone set-aside line and the `[ new goal ]` label are listed deviations with reasons.
SUGGESTIONS:
  - Invite title keeps the display font at body size; the board uses a body-font `strong`.
  - Phone rows now 49 px with the status right under the name (slot_goals_375_light.png); fine.
  - Re-check `[ new goal ]` opening the dialog and the row links on feat/goals after T-GS06d/e (500 on this branch, error banner shown).
VERDICT: PASS
