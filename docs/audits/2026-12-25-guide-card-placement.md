# Frontend visual audit: guide card placement (#776)

Change: `guide-spotlight.js` places the card in the first corner (br, bl, tr, tl) clear of the holes and the ringed
control, and on every placement pass scrolls the least needed to bring the active hole into the band the card leaves
free (16 px from the card, the viewport edge and the phone tab bar). `card.html` renders the board's point stepper
(‹ n of N ›) and the ⌃ expand (`aria-expanded`), shown in the phone peek only. `guide.css`: the collapsed peek is one
row (step line over the active line, ‹ › ⌃, pause), the open peek is at most half the screen, the short-screen rail
is 300 px. The D1/D2 lengths are in `tokens.css`, so the page margin beside the rail resolves. Spec:
`docs/design/specs/guide-rework.md` D1, D2, D13; boards `docs/design/guide-rework/pages/tours/accounts*.html`.

Run through the `frontend-visual-audit` skill (`scripts/audit_frontend.py` DIAGNOSTIC_JS, Playwright Chromium) on a
migrated scratch copy of `data/demo.sqlite` (`/tmp/s776.sqlite`, port 8776), guide started with scope all and advanced
with `POST /guide/skip` to each tour step (the card's `data-guide-step` equals the step in every row).

## Routes x viewports

Routes: `/accounts` (accounts_tour), `/settings?tab=categories` (categories), `/plan?tab=budget` (budget, ripple),
`/ledger` (entry), `/ledger?view=upcoming` (planned), `/plan/rules` (recurring), `/today` (today).
All 32 rows (8 steps x 1440x900, 1024x768, 375x812, 667x375): horizontalScroll=false, overflowingElements=0,
duplicateIds=0, consoleErrors=0, requestFailures=0.

| Viewport | Steps | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| 1440 | all 8 | false | 0 | 0 | 0 | 0 |
| 1024 | all 8 | false | 0 | 0 | 0 | 0 |
| 375 | all 8 | false | 0 | 0 | 0 | 0 |
| 667x375 | all 8 | false | 0 | 0 | 0 | 0 |

## Card vs active hole (AC1, AC2)

Measured card box against the drawn hole (`guide-hole-<n>`) of the active point, after the placement settled.
Intersection area 0 in all 32 measurements:

| Step | 1440x900 | 1024x768 | 375x800 | 667x375 |
|---|---|---|---|---|
| accounts_tour | bl, 0 | bl, 0 | peek, 0 | rail, 0 |
| categories | br, 0 | br, 0 | peek, 0 | rail, 0 |
| budget | br, 0 | tl, 0 | peek, 0 | rail, 0 |
| entry | tr, 0 | tr, 0 | peek, 0 | rail, 0 |
| planned | bl, 0 | bl, 0 | peek, 0 | rail, 0 |
| recurring | bl, 0 | bl, 0 | peek, 0 | rail, 0 |
| ripple | br, 0 | br, 0 | peek, 0 | rail, 0 |
| today | br, 0 | card hidden (Meet Levi dialog), 0 | card hidden, 0 | card hidden, 0 |

1440x700 and 768x1024 (same run): 0 everywhere; on 1440x700 today the page scrolls 22 px so the hero's hole clears
the bottom-left card. Collapsed peek at 375: 66 px tall (64 px plus padding), bottom 8 px above the tab bar. Open
peek: 400 px of 800. Rail at 667x375: 300 x 359 px, top 8, step counter and pause in view.

## Step 3b

`card.html` gained only buttons and an empty count span that the script fills (`1 of 4`): no arithmetic, `float`
or number in the template. No HTMX swap target changed; the card's own swaps (pause) still land in `#guide-card`
(e2e `test_the_overlay_traps_nothing_and_goes_with_the_card` green). Result: ok.

## Screenshots (viewed: 1024 budget, 1024 today, 667x375 planned, 375 accounts collapsed and open, 667x375 accounts)

Rerun after the stepper landed: 32 rows, all five signals 0/false, card vs hole 0 everywhere, collapsed peek 66 px.

`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/776/shots/{1440x900,1024x768,375x812,667x375}_<step>.png`.
Checked: the card sits in a corner clear of every lit point (1024 budget: tl, points 1 to 3 to its right and below);
the peek is one row above the tab bar; the rail keeps the page on the left with the active hole beside it.

## Design deviations

- Pause stays in the collapsed peek (the board leaves it out): AC2 keeps pause reachable on every size.
- The collapsed peek's first line is the step line (`3/12 · where the money is`, one line, ellipsis), not the board's
  `2 of 15 · point 1 of 4`: the point is shown by the active line's numbered pin, and the stepper count (`1 of 4`)
  shows once the peek is open, as the spec hides it while collapsed.
- `check-ui` HINTs `.rd-guide-stepper` and the four `--guide-*` sizes as new: they come from the guide-rework package
  (`gr-stepper`, its `tokens.css`), not the base design system, the same as the shipped `--guide-card-w`.

## Findings

None blocking. Observations, not from this change: on `/today` below 1440 the Meet Levi dialog is open on the demo
user, so the card yields to the pill; on 667x375 the rail's actions are reached by scrolling inside the rail.
