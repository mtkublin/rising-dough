# Frontend visual audit: guide pin holes merge, badges flip off text (#801)

Change: `guide-spotlight.js` merges lit holes closer than 12 px into one hole (testid of its first point) with one
badge (`3·4`); the stepper still lists every point. Since round 5 each badge is a `.rd-guide-badge` span in a fixed
layer beside the spotlight (`data-testid="guide-badge-<n>"`, `data-ns`, `data-at`), placed from the hole's rect (see
round 5). Spec `docs/design/specs/guide-rework.md` D3. Guide JS: see round 5 (limit 8000, 7400 kept for #804).

## Measured

- `test_neighbouring_rings_and_badges_never_overlap` (accounts, budget, upcoming; 1440, 1024 and 375, every point through
  the stepper): 9 of 9 pass on this branch, with the 0.5 px text tolerance added (the three budget cases that failed
  locally on base from a 0.00003 px float touch now pass).
- `test_accounts_badges_stay_off_free_and_net_worth` (1440 and 1024): passes. The seeded accounts have no set-aside, so
  the "free" line is absent there; the check mainly guards "net worth" and the hero note text.

## Round 2 (CI run 51849069832 triage)

Fixed: `place()` uses the active point's merged hole; `covered()` rejects a badge outside its clipping ancestor; holes
carry `data-ns` and tests use the `by_hole(n)` locator; the accounts test seeds one set-aside so `free` renders. JS 7376 B
gzip. Local run: 45 passed, 6 failed (accounts and upcoming overlap at 1440/1024, rules tour). On /plan/rules only holes 1
and 2 draw; pins 3 and 4 draw none, cause unconfirmed, e2e budget spent. Open for pr.yml.

## Round 3

Spec D3 applied: `--guide-hole-pad` 6 px (token in `tokens.css`, read by the script); holes closer than 12 px merge
(`3·4`, ids sorted); the badge default is top-left with top-right and bottom-left flips, the active badge takes
`--ring` (`data-guide-active`); the #783 per-context insets follow (hero stat start corner, heading end inset dropped).
The rules-tour test now seeds a pay rule (pin 3 needs two rules, pin 2 a pay rule) and asserts the spec: one `3·4`
hole at 1440, two holes at 375 where the toggle and the menu are 36 px apart. Local run: 47 of 51 passed, the 4 failures
were stale 12 px test values and the missing pay rule; all overlap cases (1440, 1024, 375) pass.

## Round 4

UI review RETURN fixes. Badge placement tries top-left, top-right, bottom-left and bottom-right, each shifted along its
edge, and picks the least text overlap, with the step card and tab bar as obstacles. The clip test uses the clipping
ancestor's border radius (the rules hero corner). A merged badge is placed from the group's corner
(`--guide-shift`). Holes merge only when the gap is under 12 px. Tests: accounts and forecast at 375 probe hero labels and
the bar; rules tour checks the rounded clip; a merged badge test on accounts at 375.

## Round 5

UI review RETURN fixes 1 and 3. The badges left the slots: the `::after` badge, its per-context insets (tabs, bar
gutter, hero stat and figure, scroll-box top room), the `data-guide-flip` rules and `--guide-shift` are deleted. Each
hole now gets one `.rd-guide-badge` in a fixed, `aria-hidden` layer that the script appends next to the SVG (the open
dialog during a dialog tour); it stays when a click clears the dim. Badge geometry follows the reference
(`.gr-badge--tl`, hole pad + 12 px): its end circle is centred on a corner of the hole. Spots, in order: `tl`, `tr`,
`bl`, `br`, then beside the hole (`l`, `r`, vertically centred) and fully above or below it, aligned to its start or end
(`tL`, `tR`, `bL`, `bR`). The first spot with no cost wins. Cost: 10^6 for leaving the viewport, and 10^6 for each
other hole, earlier badge, step card or tab bar the badge would cover. Then the glyph area it covers, from
`Range.getClientRects` over the page's text nodes plus icon, image and field boxes; text inside its own hole weighs 10^5
per px². A merged badge is placed from the merged hole, never from a slot. While the page scrolls a badge keeps its spot
and follows its hole; at scroll end it is placed again. Active badge: `--ring` with `--color-ink-deep` text (reference
`.gr-badge--on`).

- Finding 3: `test_rules_tour_merges_the_touching_holes_and_clears_the_next_date` asserts the `3·4` badge's end circle
  on a corner of the merged hole within 2 px (the round 4 tolerance was 30 px).
- Finding 1: at 375 the hero figure's hole spans the width, so the badge takes `l`, in the 6 px to 30 px gutter left
  of the hole, clear of "net worth" and "projected balance" (`_UNDER` probe at every point, accounts and forecast).
- Finding 2 (rounded clip) cannot recur: a badge in the fixed layer is never clipped by a slot's ancestor.
- Guide JS: guide.js 2743 B + guide-spotlight.js 4651 B = 7394 B gzip (`gzip -9`; round 4: 7847 B).
- Tests: `by_badge(n)` locator; the geometry probes read the badge boxes; the tab-label and dialog-tour tests read the
  layer instead of `::after`.

## Round 7

UI review round 5 RETURN fixes (the reviewer's record above is unchanged; no verdict here).

- Badges touching: a candidate spot now tests other holes, placed badges, the card and the tab bar inflated by
  `--guide-hole-pad` (6 px), so a badge keeps at least 6 px from another badge or another point's hole when any spot
  allows it. New `test_accounts_badges_keep_4px_from_each_other_and_other_holes_at_1440` walks every point and asserts
  a 4 px gap between visible badges and between a badge and any other hole.
- Half a badge under the card: a badge whose hole is more than half under the step card, phone peek or tab bar is
  hidden (`hidden`), and so is a badge whose chosen spot overlaps the card or the bar at all. A hidden badge reserves no
  room. New `test_upcoming_badges_never_touch_the_card_at_1024` asserts at every point that no visible badge intersects
  the card.
- Guide JS: guide.js 2743 B + guide-spotlight.js 4647 B = 7390 B gzip. Trimmed to fit: the hole box built with
  `grow`/`union` and rounded once in `lit()`, `grow` shared with the card's asked-for target, shorter comments.

## Round 8

UI review round 6 RETURN fix (no verdict here). With reduced motion the first open of the rules tour at 375 left the
row ⋮ hole without a badge until a scroll: nothing redrew after the card, the peek or the page reserve settled.
`guide-spotlight.js` now has one `ResizeObserver` on `body` and on the step card that calls `redraw()`, so holes and
badges are placed again whenever that layout settles, with or without motion. New
`test_rules_tour_first_open_with_reduced_motion_badges_every_visible_hole_at_375`: every hole at least half visible
above the peek has a visible badge. Not yet run locally (agent budget spent); pr.yml is the first run.

Guide JS: guide.js 3034 B + guide-spotlight.js 4715 B = 7749 B gzip, over the 7400 run target and under the 8000 test
limit. The spotlight grew 68 B for the observer; guide.js grew 291 B from #777 (merged from the main work branch).

## Design deviations

- Badge spots beyond D3's "top-left, flipping to top-right or bottom-left": `br`, beside the hole (`l`, `r`) and fully
  above or below it (`tL`, `tR`, `bL`, `bR`). Reason: at 375 the hero figure's hole spans the width, so every D3 corner
  covers the hero label (round 4 finding 1), and on dense rows (accounts 1024, rules 1440) each corner touches another
  hole or text. Order still starts at top-left, so the D3 corners win whenever one is clear.
- A badge whose hole is mostly under the card, peek or tab bar is hidden, as its hole is covered (round 5 finding 2).

## Five-signal sweep (ui-reviewer, f3a8f864)

Scratch DB: migrated copy of `data/demo.sqlite` plus six fresh users (901 to 906), each seeded over HTTP like
`_seed_tours` (two accounts, three categories, entries, two planned, budgets; 901 adds a 500.00 set-aside, 902 a rent
rule and a pay rule; 904 has no budget so step 11 shows its do state), then walked to the step with `/guide/skip`.
Chromium, reduced motion, light and dark (`color_scheme`); every point visited through `Next point`. Screenshots
(viewport per point plus full page) are `<slug>__<width>__<theme>__p<n>.png`, all viewed.

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| /accounts [accounts tour, set-aside] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan/rules [rules tour, 2 rules + pay rule] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=budget [step 11 do] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=budget [step 11 done] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger?view=upcoming [planned tour] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=forecast [step 13] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, same in light and dark.

Geometry per point (badge box from `::after`, holes from the mask):

- Holes: no two overlap, none nested, each equals its slots' union plus 6 px within 1 px (one exception below).
  Merges: rules `3·4` at 1440 and 1024, two holes at 375; upcoming `3·4` at 1440 and 1024 (matches Geometry-planned),
  `4` alone at 375 (promote is in the ⋮ menu, D12); accounts `2·4` at 1024 (12 px gap) and `1·2·5` at 375.
- Badges: no two overlap, none off the left or right edge, none over the card except rules 375 point 1 (below).
  Active badge is `--ring` (orange light, lime dark); others ink; both legible in dark.
- Badges over visible text: accounts 375 badge 6 on "net" of "net worth"; forecast 375 badge 1 on "pro" of
  "projected balance". At 1440 and 1024 both sit against the first glyph without covering it. Other hits were sr-only
  column headers ("Reconcile", "Actions", the budget table caption).
- Card versus active hole: clear everywhere except forecast 1024 point 2 (chart, 3 px overlap).
- Nested targets: none of the lit targets on these five routes sits inside another lit target at any width, so the
  merge-instead-of-ring-only gap shows no doubled badge and no hole around a hole here.

Step 3b: no template changed (CSS and JS only); every `hx-target` on each page matches one element; no form changed,
so no save path to force; no amounts rendered by the change.

## Five-signal sweep, round 5 (ui-reviewer, c9c439e4)

Scratch DB: migrated copy of `data/demo.sqlite`; user 951 seeded over HTTP (two accounts, three categories, entries, two
planned, budgets, a goal with a 500.00 set-aside, a rent rule and a pay rule; guide not started), page tours opened
with the help menu's `tour this page` request; users 952 and 953 walked to step 11 (done and do). Dialog tours: send
feedback and new entry from /today. Chromium, reduced motion, light and dark; every point through `Next point`, then a
click outside the card. Shots `<slug>__<width>__<theme>__p<n>.png` (plus `__full`, `__cleared`), all viewed. The
branch moved to cb14c3f2 during the review (CSP guard entry, ADR-0113 note, #788 copy merge: rules hero label and a
confirm prompt); no change to the badge code, so the sweep stands.

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| /accounts, /plan/rules, /plan?tab=budget, ?tab=forecast, ?tab=year, ?tab=analytics, ?tab=goals [page tours] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /goals/<id>, /ledger, /ledger?view=upcoming, /ledger/recently-deleted, /today [page tours] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings?tab=categories, ?tab=prefs, ?tab=fx, /settings/security, /settings/feedback [page tours] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=budget [step 11 do, step 11 done] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today [feedback dialog tour, new entry dialog tour] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, same in light and dark.

Round 4 findings:

- 1 fixed: at 375 no badge covers a glyph of "net worth" (/accounts badge 6 takes `l` in the gutter) or
  "projected balance" (/plan?tab=forecast badge 1 takes `br`). Glyph rects (`Range.getClientRects`, sr-only skipped):
  zero own-hole hits on every route except /settings?tab=prefs 375 badge 3 (2 px² of "today", not visible).
- 2 fixed: no badge is cut; the /plan/rules hero badge takes `l`, whole.
- 3 fixed: the merged `3·4` (/plan/rules 1440, 1024) and `1·2·5` (/accounts 375) badges have their end circle on the
  merged hole's corner within 2 px.

New behaviour: the `l` badge in the 375 gutter touches its hole and reads as its own; scroll moves badges with their
holes with 0 px drift on every frame (both widths, every page tour and both dialog tours), and they are placed again at
scroll end; dialog tours put the layer inside the dialog; a click outside clears the dim and keeps the badges; no two
badge boxes intersect; active badge contrast 3.81:1 light (`--ring` on `--color-ink-deep`, as the reference
`.gr-badge--on`), 16.5:1 dark; the look (pill, ground ring, ink, `--ring` active) matches `.gr-badge`.

## Five-signal sweep, round 6 (ui-reviewer, 0c1ff69f)

Scratch DB: migrated copy of `data/demo.sqlite`, users seeded over HTTP as in round 5. Same sweep script: 17 page tours,
step 11 do and done, feedback and new entry dialog tours, 1440/1024/375, light and dark, reduced motion, every point,
then a click outside the card (126 rows). Shots `<slug>__<width>__<theme>__p<n>.png` in the reviewer's scratchpad,
viewed: every accounts, upcoming, rules and goal shot, the 375 peeks and the dialog tours.

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| 17 page tours (as round 5) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=budget [step 11 do, step 11 done] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today [feedback dialog tour, new entry dialog tour] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, same in light and dark.

- Round 5 finding 1 fixed: /accounts 1440, every point, both themes: badge 2 at `tR` of set aside (1120-1144 x 195-219),
  badge 4 at `bl` of reconcile (1158-1182 x 263-287), 14 px apart; each sits on its own hole's corner.
- Round 5 finding 2 fixed: /ledger?view=upcoming 1024 points 1-3: hole 6 is wholly under the card and its badge is
  hidden; nothing pokes out beside the card. 375 peeks (accounts, upcoming): no badge under or against the peek or tab
  bar.
- Gaps: badge-to-badge under 4 px: 0 (round 5: 10); badge to another point's hole under 4 px: 2 (round 5: 136), both
  /goals/<id> 375 point 5, badge 4 at `tr` of its hole touching the bottom of hole 3 (the holes are 12 px apart).
- Glyph probe: no badge on its own hole's text; 3 px² of the feedback notice under badge 3 at 1440 (not visible).
  Merged corner within 2 px: all rows. Static drift 0. Dialog-tour badges under the dialog's tour card stay under it
  (z 11 below 30), as in round 5.
- Hidden badges: 76 point rows have a hole in view without a badge; the holes are 51-100 % under the card, or under
  the peek plus tab bar together, except the one below.
- First open vs after a 1 px scroll, every page tour x 3 widths x reduced motion on/off (102 rows): one difference,
  /plan/rules 375 with reduced motion: badge 4 (row ⋮) is hidden at `tL` on open while 36 of its 56 px hole show above
  the peek; a 1 px scroll shows it at `tl`. Without reduced motion it shows on open. The round 5 sweep's full-page
  screenshot redraws first, which hid this.
- Scroll follow (accounts, rules, upcoming, feedback dialog at 1440 and 375): visible badges move with their holes at 0
  px drift; badges hide and show as their holes pass under the card; scroll-end spot flips as in round 5.

## Five-signal sweep, round 7 (ui-reviewer, d493edd1)

Scratch DB: migrated copy of `data/demo.sqlite`, users seeded over HTTP as in round 5. Chromium. The run was cut at the
coordinator's time limit, so the coverage is what is listed here.

- Round 6 finding fixed: first open vs after a 1 px scroll, page tours x 1440/1024/375 x reduced motion on/off: 91 of
  102 rows (all but /settings/security partly and /settings/feedback), zero differences. /plan/rules 375 with reduced
  motion now opens with badge 4 shown at `tl` of the row ⋮ hole, the same as after a scroll
  (`stale-rules__375__reduce.png`, viewed).
- Redraw loop and jitter (draws counted on the spotlight's `replaceChildren`, badge spots sampled every 50 ms):
  /accounts 1440 reduced motion, 4 s idle: 0 redraws, 0 spot flips; three `Next point` clicks: 8 redraws during,
  0 after, 0 flips. Guide steps budget, one month and ripple (1440) and the paused state (1440, 375): 0 redraws in
  2 s idle each; one month (no points) leaves no hole or badge behind, ripple draws its three. No `ResizeObserver loop` error and no console
  error in any of these runs.
- #777 UI: with the run paused the pill shows (1440 1148-1416 x 832-876, 375 83-351 x 688-732) and is the top
  element at its centre; there is no card, so no holes and no badges. Opening a page tour while paused swaps the
  tour card into the guide root (the pill leaves while the tour is open); the accounts tour badges then draw as in
  round 6 (1440: `1 l`, `4 tR`, `5 br`, `6 l`; 375: `1·5 tr`, `6 l`). Now-on reads "now on Budget" on the step card.
- Not covered this round: the five-signal and glyph/gap re-sweep at 1440/375 light and dark, typing in a dialog
  card's inputs, the phone peek toggle, and the chapter-done card (not reached). The change since round 6 is one
  `ResizeObserver` calling the existing `redraw()`; no CSS or template changed in #801 since round 6.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-component `.rd-guide-badge` = reference `.gr-badge`, spec D3; HINT new-property `--guide-hole-pad`, spec D3)
ROUTES: 17 page tours [first open vs 1 px scroll, reduced motion on/off] x 1440/1024/375; /accounts[tour, idle, points] @1440; /plan?tab=budget[guide steps budget, one month, ripple; paused pill] @1440/375; /accounts[paused + page tour] @1440/375; light (rounds 5-6 cover dark)
FINDINGS:
  - Round 6 RETURN (handoff D3, /plan/rules 375 reduced motion first open, badge 4 hidden): fixed; badge 4 shows at `tl` on open, no first-open vs scroll difference in 91 rows (shots/stale-rules__375__reduce.png).
  - Earlier findings: closed as in round 6.
SUGGESTIONS:
  - Not re-run this round (time limit): dark and five-signal re-sweep, dialog-card typing, phone peek toggle, chapter-done card; worth one e2e for the peek toggle redraw.
  - Each `Next point` click costs about three redraws (direct draw plus observer); harmless, could be one.
  - Earlier, still open: as listed in round 6 (active badge contrast, scroll-end spot flips, accounts 1440 badge 6 off screen, dialog `l` spot, dialog-tour active colour, accounts reduced-motion offset, forecast 1024 card over chart, nested targets).
VERDICT: PASS
