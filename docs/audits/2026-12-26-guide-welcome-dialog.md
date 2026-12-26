# Visual audit: the one welcome dialog (#781)

Branch `wi/feat/guide-rework/781` at 819fdec9, base `origin/feat/guide-rework`. Design-Ref: `docs/design/specs/guide-rework.md` D7, boards `docs/design/guide-rework/pages/entry/welcome.html` and `welcome-plain.html`, copy `docs/design/specs/guide-rework-copy.md`.

Run: Playwright (Chromium, `color_scheme` light and dark) against a fresh migrated scratch DB (one login user, markers cleared before each state), never `data/budget.sqlite`. Screenshots: `<scratchpad>/audit/shots/<state>_<width>_<theme>.png` (all viewed).

## Routes and diagnostics
Each row holds for 1440, 1024 and 375, light and dark (6 captures).

| Route / state | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| /today first visit, starter shown (`A_starter`) | false | 0 | 0 | 0 | 0 |
| /today after hide, plain welcome (`C_plain`) | false | 0 | 0 | 0 | 0 |
| /today after Esc (`D_after_later_esc`) and after `later` with a name (`D_after_later_btn`) | false | 0 | 0 | 0 | 0 |
| Bad starter name, 30 characters (`B_invalid`) | false | 0 | 0 | 1 (the 422 itself) | 0 |
| /accounts after `start the guide` (`E_start_accounts`) | false | 0 | 0 | 0 | 0 |

## Behaviour (measured, all 6 width x theme runs)
- One loader (`#guide-welcome-loader`), no `#starter-welcome-loader`; no loader and no reopen after reload once answered.
- Esc, the close button and the backdrop each post `choice=later&starter_name=` (typed name dropped): `starter_welcomed=true`, `guide_later=true`, `welcome_seen_at` set, guide `not_started`, later notice shown.
- `later` with `Bob`: name stored, both markers set, lands on /today.
- `start the guide`: /accounts with step 1's card ("1 of 15 · where the money is", "Your first account"); `starter_welcomed=true`, `welcome_seen_at` set, guide `in_progress`, no `guide_later`.
- `hide Levi`: `show_starter=false`, no marker; the page refreshes and the plain dialog opens ("Welcome.", no art, no name field, no hide); no header badge.
- Header badge after start, later and Esc: `sleepy`, as after Meet Levi's say hi.
- Keyboard: initial focus `start the guide` (autofocus); Tab order close, system, light, dark, name, hide Levi, later, start, then wraps to close (trapped). Esc closes; focus lands on `body` after the refresh.
- Theme control: pressing dark (or light) sets `data-theme`, `localStorage rd-theme` and `aria-pressed` at once.

## Step 3b
- Templates: no arithmetic, `float`, `set` or currency literal in `fragments/guide/welcome.html` or `pages/today/index.html` (rg, 0 hits). Strings come from `guide_copy.WELCOME_*`.
- Failing save: a 25+ character name answers 422 with `▲ Name must be 1–24 characters.` and stores nothing (0 preference rows, no guide row). But the page shows nothing: see finding 2.
- HTMX: the close span and `hide` post with `hx-swap="none"` and get `HX-Refresh`; 0 duplicate ids after each.

## Design deviations
1. `.rd-welcome__*` rules in `starter-welcome.css` instead of the package-only `.gr-welcome*`, `.gr-chapters`, `.gr-yours*`: same grid, tokens and look. The chapters are pills in a `<ol>`; the segmented theme control is the app's `rd-segmented` with `aria-pressed` (the board uses `role=switch`).
2. The hide link is an `rd-btn--quiet` button (no `b-link` component in the app).

## UI review
Round 3 at dfc67eb7 (round 1 at 819fdec9: RETURN, 3 findings, fixed in round 2; round 2 at 8667f427: RETURN, 2 findings). Fresh scratch DB (one login user, starter and guide rows cleared before each state, so each run is a fresh signup); shots `<scratchpad>/r3/shots/<state>_<width>_<theme>.png`, all viewed.

| Round 3 state | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| open, Esc, close, backdrop, later, start, hide (each 1440/1024/375 x light/dark) | false | 0 | 0 | 0 | 0 |
| bad name via start / via later (each width x theme) | false | 0 | 0 | 1 (the 422 itself) | 0 |

LAYERS design-system=on: base-ui=on handoff=docs/design/guide-rework/pages/entry/welcome.html
CHECK-UI: PASS
ROUTES: /today[starter welcome, bad name 422 via start and via later, Esc, close, backdrop, later with a name, hide then plain welcome], /accounts[after start], /today[no JS] x 1440/1024/375 x light/dark
FINDINGS:
  - Round 2 finding 1 (375 badge art) fixed: badge 56x67 at every width and theme, hello grid `56px 255px` at 375 (two columns, as the board's phone variant), title at y 124, inside the dialog's first viewport, focused, window and dialog scroll 0 (A_open_375_light.png, A_open_375_dark.png).
  - Round 2 finding 2 (bad name error out of view) fixed: 25 characters with maxlength removed, then start or later (button scrolled into view first): 422, one dialog, focus on `welcome-starter-name`, the 25 typed characters kept, `aria-invalid="true"`, "▲ Name must be 1–24 characters." inside the dialog and viewport (error 789-809 in 24-876 at 1440, 580-600 in 24-696 at 1024, 596-636 in 24-788 at 375), nothing stored; a valid name then lands on /accounts with step 1's card; Esc after the 422 stores later (B_badname_1024_light.png, B_badname_375_dark.png, B2_badname_later_375_light.png).
  - Regression check passes: art beside the title at 1440 and 1024 (badge x 514-570, title x 586); Tab order system, light, dark, name, hide Levi, later, start the guide, close (trapped); Esc, close and backdrop store later without a typed name; later with Bob stores the name; start opens /accounts with "1 of 15 · where the money is"; hide gives the plain "Welcome." dialog without badge; no-JS Today loads no dialog (loader only) and a hand-built post gets 303 to /today.
SUGGESTIONS:
  - The title's focus ring on open (2px ink box, `:focus-visible` true, A_open_1440_light.png, A_open_375_dark.png) reads like a text field around the headline; it is acceptable (it shows where focus is), but a quieter style for the tabindex -1 heading, or no visible ring on programmatic focus, would keep the headline the focal point.
  - Round 1 suggestions still open: the 375 name and hide row, the "theme" caption inside the segmented's padding, focus on body after close.
VERDICT: PASS
