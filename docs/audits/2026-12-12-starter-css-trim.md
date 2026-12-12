# Visual audit: starter CSS out of the app bundle (T-MT75, #662)

`starter-motion.css` (idle loops, card sizes, pops; wrapped in `@layer components`) left `app.bundle.css` (stylesheet budget); `/dev/components`, the only page that draws an animated Levi, links it from `head_extra`. `starter.css` (badge, cell bands, flashes) stays in the bundle. Skill frontend-visual-audit, scratch copy of demo.sqlite, Playwright, light and dark.

| Route | Viewports | Result |
|-------|-----------|--------|
| /dev/components | 1440, 1024, 375 | horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; 10 `.rd-starter`, card 200px, badge 30px, pops opacity 0, dough fill rgb(239, 194, 127) light and rgb(244, 228, 193) dark, 251 running animations (same as the T-GS17a audit) |
| /today, /settings | 1440, 1024, 375 | the five diagnostics all 0; no `.rd-starter` drawn, no CSS change expected |

Screenshots: scratchpad `T-MT75/comp-{light,dark}-{1440,1024,375}.png`.

Gzip -9 of `app.bundle.css`: 39223 B before T-GS17a, 41596 B at the start of this item, 40167 B now (starter.css 840 B and the tokens remain); starter-motion.css 1496 B. Step 3b: no template logic changed beyond two `<link>` tags.

Findings: none.
