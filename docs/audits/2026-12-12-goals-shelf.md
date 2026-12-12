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
- A goal without a colour gets a neutral loaf (a mix of `--color-ink` and `--color-ground`, readable on both themes).
- `is-new` is shown for 10 seconds after the reach (server clock), not per request, so the post-allocation refetch shows it once.
- The toast is the existing toast contract, not the handoff `rd-gtoast`; its link goes to `/plan?tab=goals#shelf-h`.
- Loaves are listed newest reach first, as in the handoff seed.

## UI review
Round 2, on 6f933c8e. Round 1 (370e9e05) returned two findings: the tip ran off screen at 375 for long names, and the empty count differed from the handoff.
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/goals/list--loaf-baked.html
CHECK-UI: PASS (colours, lengths, tokens; `--cat` neutral is a `color-mix` of `--color-ink` and `--color-ground`, no literal)
ROUTES: /plan?tab=goals[empty, 22 loaves with 61-char names on first and last-in-row loaves (hover, tap, focus on every loaf), colourless seed] x 1440/1024/375 x light/dark. Shots: scratchpad `uir-gs19/r2/`.
FINDINGS:
  - closed: tip stays inside the viewport for every loaf, 8 px edge (375: 8..248 first, 127..367 last in row), wraps at 240 px, scrollWidth equals the viewport, no console errors (`tip-0-light-375.png`, `tip-10-dark-375.png`).
  - closed: empty count reads `nothing baked yet` at 1440/1024/375, both themes (`empty-light-1024.png`).
SUGGESTIONS:
  - Colourless loaves now read clearly in dark, a mid grey against the plank (`seed-shelf-dark.png`); no further action.
  - A three-line tip keeps the pill radius and looks like a blob; a smaller radius for wrapped tips would look cleaner.
  - The toast still covers the shelf heading (listed deviation).
ROUND 3 (32a5caee, tip flips via `data-align` instead of a CSSOM shift): long names on the first and last loaf of a row, hover/focus/tap on all 22 loaves at 1440/1024/375 light and dark: every tip inside the viewport (375: 44..284 start, 68..308 end; 1024: 60..300 start), anchored to the loaf edge, inside the panel, scrollWidth equals the viewport, no console errors (scratchpad `uir-gs19/r3/tip-10-dark-375.png`, `tip-0-light-1024.png`).
VERDICT: PASS

## Round 2 (fixes after the UI review)
- Tip: wraps at `--shelf-tip-max` (240 px) and `shelf.js` shifts it inside the viewport (8 px edge, `data-align` flip); loaf buttons start with `aria-expanded="false"`.
- Empty shelf count reads `nothing baked yet` (exact test in `test_goals_shelf.py`).
- Colourless loaves use a mix of `--color-ink` and `--color-ground`.
- Re-audit on scratch DBs: empty at 1440/1024/375 light and dark, and a two-loaf shelf with a 60-character goal name on the first loaf, hovering each loaf: tip left edge 8 px and right edge 248 px at 375 and 1024 (viewport 375 and 1024), 54..294 at 1440; second loaf 106..318 at 375. No horizontal scroll, duplicate ids or console errors in 12 runs.
- UI review round 2 is left for the ui-reviewer.
