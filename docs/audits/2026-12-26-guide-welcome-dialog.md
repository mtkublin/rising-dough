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
LAYERS design-system=on: base-ui=on handoff=none (check-ui finds no Design-Ref trailer; reviewed against the brief's handoff: the boards above and the copy spec)
CHECK-UI: PASS
ROUTES: /today[starter welcome, plain welcome after hide, bad name 422, closed by x/Esc/backdrop, later, notice after later], /accounts[after start] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /today[starter welcome] @ 1440, 1024 light and dark: the starter art covers the title and the intro text. The template uses the large card art (`rd-starter--card` with `art-bubbly`) in a 3.5rem grid column. The board uses the 50px badge art in that column. This is not a listed deviation. (A_starter_1440_light.png, A_starter_1440_dark.png, K_focus_1440_light.png, A_starter_1024_light.png; src/budget_planner/web/templates/fragments/guide/welcome.html:43, src/budget_planner/web/static/rd/css/components/starter-welcome.css:70)
  - RETURN UX /today[bad name] @ all widths and themes: submitting a 25+ character name (a pasted name, or with maxlength bypassed) navigates the whole page to POST /guide/welcome. The browser gets the bare 422 dialog fragment, which renders closed, so the user sees a blank white page. The error text is in the DOM but hidden. The form is a plain POST, so `invalid_dialog_response` never swaps into `#modal-root`. Nothing is saved. (B_invalid_1440_light.png, B_invalid_1440_dark.png; welcome.html:18, src/budget_planner/web/routers/guide.py:229)
  - RETURN UX /today[starter welcome] @ 1440, 1024 and 375, both themes: the dialog opens scrolled to its bottom. Autofocus on `start the guide` scrolls the body (scrollHeight 941 against 720 at 1024, and 1237 against 788 at 375). The band, the close button and "Hi, I'm Levi." start out of view, and the user first sees the middle of the text. The board opens on the hello row. (A_starter_1024_light.png, A_starter_375_light.png, A_starter_1440_dark.png; welcome.html:117)
  - The two listed deviations keep the intent (same controls, tokens and look; `rd-segmented` with aria-pressed and the quiet button are the system's components). Accepted.
SUGGESTIONS:
  - The commit has no `Design-Ref:` trailer, so check-ui reports handoff=none. Add one.
  - At 375, "hide Levi" sits beside the name field with a large gap and the field label wraps ("optional" on its own line). Stacking the row would read better.
  - The "theme" caption sits inside the segmented's row padding (A_starter_1440_light.png). The board puts the caption apart from the control.
  - After close, focus lands on `body` once the page refreshes. Consider focusing the later notice's `start the guide`.
VERDICT: RETURN
