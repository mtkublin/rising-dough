# Frontend audit 2026-12-11: T-FB31 feedback dialog parity with the design package

Item T-FB31 (#574), branch `wi/fix/feedback-ui/T-FB31`. Design-Ref: `docs/design/feedback/pages/feedback/*.html`,
`docs/design/specs/feedback.md`.

## Parity method

A Playwright harness (Chromium, device scale 1) opens each package page from `docs/design/feedback/pages/feedback/` (`?theme=`)
and the matching app state on a migrated scratch copy of `data/demo.sqlite` (`BUDGET_FEEDBACK_ENABLED=true`, one stored login),
same viewport and colour scheme: 1440x900, 390x844, 320x640, light and dark. Boards: bug-empty, bug-filled, feature,
where-open, errors, sending, sent, send-failed, discard, snapshot at 1440 and 390; bug-empty, bug-filled, where-open at 320
(the handoff board list). 46 pairs. App states are driven by the user's clicks: `f`, typing, tick, send against a held,
500 or 201 response, Esc. The page behind the dialog is demo data, so the comparison is the dialog element (`#feedback`,
`#fb-where-sheet` on phone where-open, `#fb-discard`, the sent toast). The fields area is scrolled to the top before the shot
(the boards are drawn unscrolled).

For each pair: an element screenshot of each side, a pixel diff (a pixel counts when the grey difference is above 24 of 255),
and a computed-style diff of 60 elements (box, head, close, type pills, labels, inputs, caret, list, group, option, mark,
textarea, notice, attach row, tick, hint, alert, foot, button, where sheet parts, confirm parts, toast parts): position and
size relative to the dialog (tolerance 1 px) and 40 properties (type, colours, borders, radius, padding, margin, gap, opacity,
shadow, overflow, max-height, placeholder, text).

## Deviations before (148 unique rows; the causes)

| Element | Property | App | Package | Boards |
|---|---|---|---|---|
| textarea | height | 132px | 140px | all 1440 boards (moved the notice, attach, hint, foot and button 8 px up) |
| dialog (>= 768) | layout | flex column, head and foot pinned, fields scroll, max-height 836px | block, the whole dialog scrolls, max-height 852px | all 1440 boards |
| fields | background | scroll-cue gradients | none | all boards |
| where list (desktop) | position, shadow, max-height | absolute over the fields, menu shadow, 360px with its own scroll | in the flow, no shadow, no cap | where-open@1440 (dialog 758 vs 852 high, details hidden under the list) |
| title | placeholder (phone) | e.g. Budget bar is stuck / e.g. Split one payment | e.g. Budget bar doesn’t move after an edit / e.g. Split one payment across two categories | all 390 and 320 boards |
| attach tick | margin | 0 12px 0 0 | 13px 12px 13px 0 | all boards |
| hint | margin-left | 32px | 30px | all boards (hint 2 px right) |
| sending dots | letter-spacing | 0.06em | 0.1em | sending@1440, @390 |
| where sheet body | max-height | none | 620px | where-open@390, @320 |
| where sheet list | max-height | 50dvh (320px at 320) | none | where-open@320 (last option cut, sheet 502 vs 522 high) |
| discard confirm (>= 768) | margin-top | centred (357px) | 200px (`rd-fb-confirm--desk`) | discard@1440 |
| sent toast | class, place, action | `rd-toast`, bottom-left, filled `view` pill 36px | `rd-toast rd-toast--action`, centred 32 px above the foot (96 px on phone), outlined `view` 44px | sent@1440, @390 |
| title, where, details, where search | font-size (phone) | 16px | 14px | all 390 and 320 boards |
| alert | height (390) | 98px | 57px | send-failed@390 |

## Deviations after (0 rows)

The first pass left 6 rows (3 causes: phone fields at 16px from the T-UR61 rule in `rd/app/overrides.css`, the send-failed
alert kept unshrunk at 390, the where-sheet list scrolling). Operator decision 2026-12-11: "match the design exactly, in all
three cases"; the iOS focus zoom is accepted for the feedback fields only. So:

| Element | Was | Now (package) |
|---|---|---|
| title, where, details, where search below 768 px | 16px (T-UR61) | 14px: scoped exception `.rd-fb-dialog .rd-input__control, .rd-fb-dialog .rd-fb-textarea, .rd-fb-wheresheet .rd-input__control` in `overrides.css`; other forms stay 16px |
| send-failed alert at 390 | `flex-shrink: 0`, 98px | shrinks in the scrolling fields as drawn, 57px |
| where sheet list | `overflow-y: auto` | `overflow: hidden` |

Pixels after (grey threshold 24/255, geometry tolerance 1px), per phone board, light / dark: bug-empty 390 0.0 / 0.003 %,
bug-filled 390 0.0 / 0.003 %, feature 390 0.0 / 0.003 %, where-open 390 0.003 / 0.003 %, errors 390 0.0 / 0.0 %, sending 390
0.0 / 0.003 %, sent 390 0.0 / 0.005 %, send-failed 390 0.0 / 0.0 %, discard 390 0.0 / 0.0 %, snapshot 390 0.0 / 0.003 %;
bug-empty 320 0.010 / 0.009 %, bug-filled 320 0.010 / 0.009 %, where-open 320 0.0 / 0.0 %. Every 1440 pair (20) differs only in
the 32 px corner squares, where the rounded box shows the different page behind (0.009 to 0.065 % of the box). 0 computed-style
deviations on all 46 pairs. 1024 has no board: the dialog follows the 1440 board (same rules from 768 px).

Screenshot pairs (package left, app right; `-diff.png` marks differing pixels red): before
`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb31/before/<state>-<width>-<theme>-pair.png`,
after `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb31/after3/<state>-<width>-<theme>-pair.png`;
reports `report.json` next to them.

## Review round 1 (RETURN) fixes

- where-open at 390: with the where sheet open on phone, the form behind stands at full height (top 24px, as the board),
  and its where field shows the query, `▴` and the ink border (aria-expanded). Cancel restores the label. Behind-the-sheet
  crop (y 24 to the sheet top) against the board: 0.0 % at 390 light and dark, 0.06 / 0.013 % at 320.
- Unfiltered where sheet: cancel keeps 48px (`flex: none`) at 390, 375 and 320 (sheet 620 / 620 / 616px); e2e asserts >= 44px
  at 375. Screenshots `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb31/cancel-all-<width>.png`.
- Full harness re-run (`after5/`): unchanged numbers on all 46 pairs, 0 style deviations outside the form behind the sheet
  (where the package's form holds a filled list hidden under the sheet).

## Audit result (frontend-visual-audit skill diagnostics)

`scripts/audit_frontend.DIAGNOSTIC_JS` on /ledger and /today x 1440/1024/375/320 x light/dark x 6 states (dialog open, where list
or where sheet, filled with long details and attach ticked, send failed 503, discard confirm, sent toast): 96 captures.
horizontalScroll=0 overflowingElements=0 duplicateIds=0 requestFailures=0 brokenImages=0. consoleErrors=16: exactly the browser's
"Failed to load resource: 503" line of the 16 forced-503 captures (the stubbed response itself); none elsewhere. Dialog scrollWidth
equals clientWidth in every capture. Screenshots:
`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fb31/audit/<theme>_<width>_<route>_<state>.png`.

## Step 3b

- Template logic: the only template change is the confirm's `rd-fb-confirm--desk` class; no arithmetic, no `float`.
- Failing save: the 503 state shows "▲ Couldn’t send. Your report is still here." with retry at every width; the text stays.
- Behaviour (T-FB23) kept: `tests/e2e/journeys/test_feedback.py` 29 passed (one POST, no retry on 422/413, focus on title,
  Esc and discard, where sheet on click, ArrowDown, Enter, Space).
- Scratch data only.

## UI review

LAYERS design-system=on: base-ui=on handoff=docs/design/specs/feedback.md
CHECK-UI: PASS
ROUTES: /ledger and /today with the feedback dialog [bug-empty, bug-filled, feature, where-open, errors, sending, sent, send-failed, discard, snapshot] x 1440/1024/390/375/320 x light/dark (100 pairs), plus /ledger[tab order, long content, where list unfiltered, no match, Esc] x 1440/1024/375/320 x light/dark

Reviewer's own harness (not the implementer's): each package page and the app state at the same viewport, `color_scheme` only (the app's
system theme, no `data-theme` override), full-viewport shots of both, the root element cropped from them, grey threshold 10/255, form
values read from the package page and typed or picked in the app. Pairs (package, app, diff) and full viewports:
`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/uir31/out/<state>-<width>-<theme>-{pair,pkgvp,appvp}.png`
(`out-reset/` for the 1024 and 320 reruns with the fields scrolled to the top; the first run's 12-20 % there was Playwright scrolling to
the clicked control). Result: box position and size equal on all 100; the dialog, sheet, confirm and toast differ only in the rounded
corner pixels (page behind). Checked element by element: box, band, close, type pills, labels, fields and placeholders, where combobox,
list, marks and sheet, notice, attach row, hint, alert, foot, button states, toast, confirm, error lines.

FINDINGS:
  - RETURN handoff /ledger[where-open @ 390 light, dark]: the board draws the form sheet behind the where sheet at full height (band at
    y 24, where field showing `rec` with its focus border above the sheet); the app leaves it at its own height (band at y 99, where
    field hidden), so the band, pills and title row sit 75 px lower. Not in the deviations. Match it or list it for the operator.
    (`uir31/out/where-open-390-light-vp-pair.png`, `where-open-390-dark-vp-pair.png`; 320 matches because the form is already full height)
  - RETURN UX /ledger[where sheet as it opens, unfiltered @ 390, 375, 320 light, dark]: the sheet body is capped at 620px and the
    list no longer shrinks, so `cancel` is squeezed to 22 px tall (48 px when filtered), under the 44 px touch target. No board draws
    this state, so `flex: none` on the cancel changes no board. The package stand-in does the same.
    (`uir31/ux/app-wheresheet-all-375x812.png`, `pkg-wheresheet-all-375x812.png`; `feedback-report.css:412-438`)
  - Closed by the operator 2026-12-11 (brief): phone fields at 14px, the send-failed alert at 390 squeezed, the where-sheet list
    overflow hidden. Closed by the package: the confirm over the form (README deviation 4); the page behind dimmed by the shipped
    scrim, not the board's 35 % fade (deviation 1, spec open question 2).
SUGGESTIONS:
  - Desktop where list: unfiltered it is 1636 px in the flow (dialog scrolls to 2412 px). The package does the same; a cap is a designer question.
  - `max-height: 620px` on the where sheet body is a raw length (the package's); a token or a comment naming the board would help.
  - 1024x768: the dialog (720 px) scrolls and `[ send ]` sits on its bottom edge, as the package does at that size.
VERDICT: RETURN
