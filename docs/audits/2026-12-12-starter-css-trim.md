# Visual audit: starter CSS out of the app bundle (T-MT75, #662)

`starter-motion.css` (idle loops, card sizes, pops; wrapped in `@layer components`) left `app.bundle.css` (stylesheet budget); `/dev/components`, the only page that draws an animated Levi, links it from `head_extra`. `starter.css` (badge, cell bands, flashes) stays in the bundle. Skill frontend-visual-audit, scratch copy of demo.sqlite, Playwright, light and dark.

| Route | Viewports | Result |
|-------|-----------|--------|
| /dev/components | 1440, 1024, 375 | horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; 10 `.rd-starter`, card 200px, badge 30px, pops opacity 0, dough fill rgb(239, 194, 127) light and rgb(244, 228, 193) dark, 251 running animations (same as the T-GS17a audit) |
| /today, /settings | 1440, 1024, 375 | the five diagnostics all 0; no `.rd-starter` drawn, no CSS change expected |

Screenshots: scratchpad `T-MT75/comp-{light,dark}-{1440,1024,375}.png`.

Gzip -9 of `app.bundle.css`: 39223 B before T-GS17a, 41596 B at the start of this item, 40167 B now (starter.css 840 B and the tokens remain); starter-motion.css 1496 B. Step 3b: no template logic changed beyond two `<link>` tags.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (Levi motion reference: docs/design/goals-starter/MOTION-SPEC.md)
CHECK-UI: PASS (HINT new-property `--k` at starter.css:76 is a move from starter-motion.css, not a new token)
ROUTES: /dev/components[idle, reduced-motion, fed, waking], /today, /settings x 1440/1024/375 x light/dark; branch 12e68493 against feat/starter 94402f3f, two servers on scratch copies of demo.sqlite
Evidence: five diagnostics 0 on every row; /today and /settings pixel-identical to base at all widths and themes; Levi section pixel-identical with animations paused at 1234 ms (idle and reduced-motion); computed width, height, fill, animation and transition of all 580 `.rd-starter` nodes equal except opacity mid-animation; 251 animations both sides. Shots: scratchpad `uir75/`.
FINDINGS:
  - RETURN design-system (Levi motion) /dev/components[fed, waking] @ 1440 light+dark (all widths): the card's fed and wake flash no longer play. `.rd-starter[data-state].rd-starter--fed .rd-starter__sheen path` (starter.css:84, :85 waking) and the card idle-sheen rule `.rd-starter[data-state]:not(.rd-starter--badge, .rd-starter--badge-sm) .rd-starter__sheen path` (starter-motion.css:118) are both (0,4,1); the page-scoped sheet now comes later in layer components, so the idle sheen wins. With `.rd-starter--fed` on the bubbly card the sheen runs `rd-starter-rise` (branch) instead of `rd-starter-flash` (base); badges unaffected. MOTION-SPEC "fed: card and badge". The header comment "the cascade equals the bundled one" (starter-motion.css:3) is false. Not reachable in the app today (no JS adds the classes yet), but T-GS17/T-GS18 inherit it. Fix: keep the card one-shots after the idle rules (move the two sheen rules back into starter-motion.css too, or scope the starter.css ones to the badge). (scratchpad `uir75/fed-branch-light-1440.png` vs `uir75/fed-base-light-1440.png`, dark likewise)
SUGGESTIONS:
  - Convention for T-GS17/T-GS18 (note): `head_extra` + header comments is sound for page-only CSS, but (a) a page-scoped sheet appended to a layer sorts after every bundled rule of that layer, so equal-specificity overrides flip (the finding above): say so in the header and keep each override in the same file as what it overrides; (b) `test_starter_css_link.py` looks for `fragments/starter/art-` in `pages/*.html` only: a card included via a fragment, or the drawer in a layout (MOTION-SPEC: Today, drawer and goals pages run idle loops), slips past it; key the test on `rd-starter--card`/`--compact` in any rendered template, or render the pages; (c) if the drawer is on every page, the motion sheet will be on every page anyway: decide in T-GS18 whether page-scoping still pays.
VERDICT: RETURN

## Card fed and waking (UI review return)

Only the sheen flash crossed files at equal specificity. The card's fed and waking flashes now sit in `starter-motion.css` after the idle rule; `starter.css` scopes its two to the badge. Nothing else crosses (`--k`, colours, sizes have no counterpart in the other file; the reduced-motion blocks set the same values). The link test keys on `rd-starter--card`/`--compact` in any template.

Computed `animation-name` on the sheen path of the rising card, /dev/components (1440 light and 375 dark, same both): idle `rd-starter-rise`; `--fed` `rd-starter-flash`; `--waking` `rd-starter-flash`; idle again after removal. Badge: idle none, fed and waking `rd-starter-flash`. 251 animations as before.
