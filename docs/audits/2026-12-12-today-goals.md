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
CHECK-UI: PASS (HINT new-template: fragments/today/goals-card.html; covered by Design-Ref, accepted package)
ROUTES: /today[goals], /today[goals-empty] x 1440/1024/375 x light/dark; handoff boards today--starter-hidden, today--no-goals at the same widths and themes. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/uirev/out/
FINDINGS:
  - RETURN handoff /today[goals] @ 1440 light: the reached status `✓ reached` is drawn in the accent (`rd-now`) on the board, the app prints it muted; `is_reached` is in the view but unused, and the difference is not a listed deviation (app_goals_1440_light.png vs ho_today--starter-hidden_1440_light.png; fragments/today/goals-card.html:21).
  - RETURN handoff + rubric /today[goals-empty] @ 1440/1024/375 light, dark: the invite button is a filled `rd-btn--primary` with heading-font title, the board draws a plain outlined `rd-btn` (`+ new goal`) and a body-weight `strong` title; the page then shows two filled primaries (header `[ new entry ]` and the invite). Use `rd-btn` and the body title, or list it under Design deviations with a reason (copy `[ new goal ]` follows the issue AC; list that too) (slot_nogoals_1440_light.png, app_nogoals_1440_dark.png vs ho_today--no-goals_1440_light.png; goals-card.html:33,36; pages/today.css:160).
  - RETURN handoff /today[goals] @ 375 light, dark: `25,000.00 set aside for goals` is not visible on the phone; it lives in `#today-networth`, which the base layout hides below 48rem (pages/today.css:21), while the phone board shows the net-worth block with the set-aside line. Keeping the base layout is reasonable, but it must be a listed deviation with its reason (app_goals_375_light.png vs ho_today--starter-hidden_375_light.png).
SUGGESTIONS:
  - Phone rows: the status line sits a full gap under the name (row height 61 px); the board pulls it up (`margin-top: -10px`). Tighten the row gap at < 48rem (slot_goals_375_dark.png).
  - Dependency, not this item: `[ new goal ]` (hx-get /goals/new) and the row links (/goals/<id>) return 500 on this branch (`fragments/dialogs/goal-form.html` missing, #282 T-GS06e); the error banner shows (dialog_newgoal.png). Re-check the AC "opens the new-goal dialog" on feat/goals after #282 merges.
  - The goal tag colour of Vacation is teal in the app vs orange on the board: the visual seed has no goal colours (data, not template).
  - Passing: tokens only, both themes legible (dark lime bars and muted status readable), section head and row rhythm match the Upcoming section, rows 44 px, focus visible on `all 4 →` and each row (Tab order head link then rows), 0 horizontal scroll, 0 duplicate ids, 0 request failures on load.
VERDICT: RETURN
