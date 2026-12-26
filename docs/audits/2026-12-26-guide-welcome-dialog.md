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
Round 2 at 8667f427 (round 1 at 819fdec9: RETURN, 3 findings). Fresh scratch DB (migrated, one login user, rows cleared before each state); shots `<scratchpad>/r2/shots/<state>_<width>_<theme>.png`, all viewed.

| Round 2 state | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| open, Esc, close, backdrop, later, start, hide (each 1440/1024/375 x light/dark) | false | 0 | 0 | 0 | 0 |
| bad name start / later (each width x theme) | false | 0 | 0 | 1 (the 422 itself) | 0 |

LAYERS design-system=on: base-ui=on handoff=docs/design/guide-rework/pages/entry/welcome.html
CHECK-UI: PASS
ROUTES: /today[starter welcome, bad name 422 via start and later, Esc, close, backdrop, later with a name, hide then plain welcome], /accounts[after start], /today[no JS] x 1440/1024/375 x light/dark
FINDINGS:
  - Round 1 finding 1 (art covers the title) fixed at 1440 and 1024: badge art 56x67 in the 3.5rem column, title at x+72, nothing covered, both themes (A_open_1440_light.png, A_open_1024_dark.png).
  - Round 1 finding 2 (bad name blank page) fixed: the form hx-posts, the 422 swaps the open dialog into #modal-root (1 dialog, no duplicate ids), `▲ Name must be 1–24 characters.` visible, `aria-invalid`, nothing stored; a valid name then lands on /accounts, Esc after the 422 still posts later. No JS: Today never loads the dialog without JS (loader only, 0 dialogs), so the 303 to /today only answers a hand-built post; accepted.
  - Round 1 finding 3 (opens scrolled) fixed: focus on `guide-welcome-title`, window and dialog scroll 0 at 1440, 1024 and 375; Tab reaches system, light, dark, name, hide Levi, later, start the guide, close (trapped).
  - Regression check passes: Esc, close and backdrop store later without the typed name; later with Bob stores the name; start opens /accounts with step 1's card; hide opens the plain dialog without badge; header badge `sleepy` after each answer.
  - RETURN handoff /today[starter welcome] @ 375 light and dark: the badge art stretches to 327x392 px and pushes "Hi, I'm Levi." to y=532 (dialog scrollHeight 1355 against 764). `width: 100%` on the badge fills the single column the grid falls back to under 48rem; the board's phone variant keeps the badge at 50px. (A_open_375_light.png, A_open_375_dark.png, B_badname_375_dark_full.png; src/budget_planner/web/static/rd/css/components/starter-welcome.css:75, :129)
  - RETURN UX /today[bad name] @ 1024 and 375, light and dark: after the 422 the re-rendered dialog focuses the title and opens at its top, so the field error is out of view (error top 789 against dialog bottom 696 at 1024; 1233 against 788 at 375). The user pressed a button at the bottom and sees the dialog jump back with no visible feedback. At 1440 it is in view. Focus the invalid name field on the error render instead of the title. (B_err_view_1024.png, B_err_view_375.png; src/budget_planner/web/templates/fragments/guide/welcome.html:55, :96)
SUGGESTIONS:
  - The 422 render clears the typed name; keep the value so the user can shorten it.
  - The focused title shows a focus outline on open (A_open_1440_light.png); a quieter style for the tabindex -1 heading would read less like a field.
  - Round 1 suggestions still open: the 375 name and hide row, the "theme" caption inside the segmented's padding, focus on body after close.
VERDICT: RETURN
