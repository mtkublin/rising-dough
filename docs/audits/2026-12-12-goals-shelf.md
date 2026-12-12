# Frontend audit 2026-12-12: T-GS19 bakery shelf on the Goals tab

Item T-GS19 (#183), branch `wi/feat/goals/T-GS19`. Change: `fragments/shelf/*`, `pages/plan/goals.html`, `components/shelf.css`, shelf tokens, `rd/js/shelf.js`, `services/shelf.py`, `web/shelf_view.py`, first-reach toast in `web/goal_forms.py`.
Design-Ref: `docs/design/goals-starter/pages/goals/list--loaf-baked.html`, `list--many.html`, `list--empty.html`.

## Routes and diagnostics
Route `/plan?tab=goals`, Chromium, scratch copies of `data/demo.sqlite` (never `data/budget.sqlite`): `empty` (no goals), `two` (Vacation 14 nov 2026, Wedding gift 02 sep 2026 archived), `many` (22 reached goals), `baked` (New laptop reaches its target through `POST /goals/4/allocate`).

| Scenario | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|----------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| empty, two, many, baked | 1440 | light, dark | false | 0 | 0 | 0 | 0 |
| empty, two, many, baked | 1024 | light, dark | false | 0 | 0 | 0 | 0 |
| empty, two, many, baked | 375 | light, dark | false | 0 | 0 | 0 | 0 |

24 runs, all clean. Counts read from the page: empty `0 loaves`, two `2 loaves` on 1 shelf, many `22 loaves` on 2 shelves (11 each, wrapping at 375), baked `3 loaves`; toast text `New laptop reached. Loaf baked.` with link `see the shelf`.
Screenshots viewed: scratchpad `T-GS19/shots/` (baked mid-animation light 1440 with the toast, many dark 375, two tip hover).

## Step 3b
1. No arithmetic or `float` in the templates: dates and counts come from `web/shelf_view.py`, shapes from `domain.shelf.loaf_shape`.
2. Values equal the services: `tests/unit/web/test_goals_shelf.py` asserts `2 loaves`, `14 nov 2026`, `02 sep 2026`, 22 loaves on 2 shelves, the exact toast payload.
3. A failing allocation keeps its dialog error path (unchanged); the toast only replaces the success flash.
4. No inline style or script; one external module `shelf.js`.

## Design deviations
- State classes are BEM modifiers `rd-shelf__loaf--new` and `rd-shelf__loaf--tip` (stylelint forbids `.is-*`); loaf art classes are `rd-shelf__body|crust|score|r0..r3`.
- `--shelf-ghost` (the empty shelf outline, the handoff `--starter-wall`) and `--shelf-ink` are added next to `--shelf-plank` and `--shelf-leg`; size tokens use the `--shelf-` family because new `--size-` tokens belong to the design system.
- A goal without a colour gets a neutral loaf (`--color-ink-muted`).
- `is-new` is shown for 10 seconds after the reach (server clock), not per request, so the post-allocation refetch shows it once.
- The toast is the existing toast contract, not the handoff `rd-gtoast`; its link goes to `/plan?tab=goals#shelf-h`.
- Loaves are listed newest reach first, as in the handoff seed.

## UI review
Pending: the ui-reviewer fills this section.
