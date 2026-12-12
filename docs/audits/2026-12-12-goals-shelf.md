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
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/goals/list--loaf-baked.html
CHECK-UI: PASS (HINTs new-component, new-template, `--shelf-*` properties: covered by the handoff layer)
ROUTES: /plan?tab=goals[empty, seed 2 loaves, two coloured, 22 loaves, loaf baked + toast, tip on hover/focus/tap, reduced motion] x 1440/1024/375 x light/dark. Shots: scratchpad `uir-gs19/shots/`, handoff renders `uir-gs19/ref/`. 30 captures: no horizontal scroll, overflow, duplicate ids, console errors or failed requests at rest.
FINDINGS:
  - RETURN UX `/plan?tab=goals[22 loaves, tip open] @ 375 light`: the loaf tip is centred on its loaf with `white-space: nowrap`, so a long goal name runs off both screen edges and the page scrolls sideways (tip -60..404 px, scrollWidth 404 for `Emergency fund for the whole family and the dog`); even `Goal 22 · 02 nov 2026` on the first loaf touches x=0. Goal names have no length limit. Keep the tip inside the viewport (clamp or wrap) (`tap-long-light-375.png`, `tap-first-dark-375.png`; `components/shelf.css:117-121`).
  - RETURN handoff `/plan?tab=goals[empty] @ 1440/1024/375 light+dark`: the count reads `0 loaves`; `list--empty` shows `nothing baked yet`. Not a listed deviation (`empty-dark-375.png` vs `ref/list--empty-dark-390.png`; `web/shelf_view.py:61`).
SUGGESTIONS:
  - Colourless goals (all demo-seed goals) get `--color-ink-muted` loaves; in dark the crust mixes towards `--shelf-ink` and the baguette nearly merges into the plank (`seed-crop-dark.png`).
  - The app toast sits bottom-left over the `Bakery shelf` heading it links to (listed deviation; `baked-toast-light-1440.png`).
  - The tip sits over the heading for first-row loaves (same as the handoff CSS).
  - Loaf buttons have no initial `aria-expanded`; `shelf.js` sets it only after the first toggle.
Checked and fine: shelf, plank, legs, loaf shapes and colours match `list--loaf-baked` and `list--many` at 1440 and 390 in both themes; 11 per shelf, wrapping at 375; Tab reaches both loaves after the archived summary with a 2 px focus ring and the tip; Enter toggles, Escape and an outside tap close; tap targets 64 px tall, at least 64 px wide; bands animate 0/100/200 ms and `prefers-reduced-motion` removes the animation (opacity 1); `--new` gone after 10 s; toast `New laptop reached. Loaf baked.` + `see the shelf`.
VERDICT: RETURN

## Round 2 (fixes after the UI review)
- Tip: wraps at `--shelf-tip-max` (240 px) and `shelf.js` shifts it inside the viewport (8 px edge, `--tip-shift`); loaf buttons start with `aria-expanded="false"`.
- Empty shelf count reads `nothing baked yet` (exact test in `test_goals_shelf.py`).
- Colourless loaves use a mix of `--color-ink` and `--color-ground`.
- Re-audit on scratch DBs: empty at 1440/1024/375 light and dark, and a two-loaf shelf with a 60-character goal name on the first loaf, hovering each loaf: tip left edge 8 px and right edge 248 px at 375 and 1024 (viewport 375 and 1024), 54..294 at 1440; second loaf 106..318 at 375. No horizontal scroll, duplicate ids or console errors in 12 runs.
- UI review round 2 is left for the ui-reviewer.
