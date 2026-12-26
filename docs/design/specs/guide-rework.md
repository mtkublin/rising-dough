# Guide rework (3.10.0) — handoff spec

- Canvas: https://claude.ai/artifact/LhTpjjqgEk8DBrHhGUGRD5 (`Rising Dough · Guide rework`, 92 artboards + `Main`)
- Design system: Rising Dough — Sourdough (docs/design/system/)
- Package: docs/design/guide-rework/ (kind: extension, base: rising-dough-frontend, links_to: guide, goals-starter)
- Issue: #769 (parent #768, milestone 3.10.0) · Requirements: delta in #770 (§19 User guide)
- Inputs: the approved v2 script (order B+, 15 steps), wording v2 with its review conditions ("copy per wording doc final"), the 3.9.0 UI report (43 findings, RC1 to RC5) and the bug issues #755 to #766
- Agreed: 2026-12-25, no-stop run. Where the designer skill asks the operator, the recommended option was applied and is recorded under Decisions.

Everything this spec does not name stays as `docs/design/specs/guide.md` and `guide-tours.md` and the `guide` package draw it.

## Decisions

| # | Decision | Why (finding) | Boards |
|---|---|---|---|
| D1 | **Placement.** The card takes the corner (br, bl, tr, tl, in that order) that covers neither the active point's hole nor the control the step asks for, measured on open, resize, scroll end and point change. If no corner is clear, the page scrolls the active hole into view with `--guide-clear` (16 px) between hole and card. Only the active point is spelled out in the card; the others keep one line, so the card stays short. Pressing a point line (or ‹ ›) makes it active and re-runs the placement. The card may cover page content that is not a point. | RC1: the card covered points 1, 2 and 5 of the accounts tour (#755) | Place-accounts 1440, 1024 |
| D2 | **Phone (< 768 px).** The card is a peek bar above the tab bar: count (`2 of 15 · point 1 of 4`), the active point's lead line, ‹ › and expand. Collapsed it is at most `--guide-peek-h` (64 px) plus padding; expanded it is at most `--guide-peek-max` (50 %) of the screen and scrolls inside, with the actions sticky at its foot (85 % while "how it works" is open). The page scrolls the active hole above the bar. **Short screens** (height < 500 px: landscape phone, 200 % zoom) dock the card as a `--guide-rail-w` (300 px) rail on the right; the page keeps the rest. | RC1 on phone; never reviewed narrow | Place-accounts 390, -open 390, -short 667 × 375 |
| D3 | **Holes and badges.** Hole padding `--guide-hole-pad` (6 px). Two points closer than 12 px share one hole and one badge (`3·4`). A target nested in another lit target gets its ring only, no second hole. Badges sit outside the hole at its top-left corner, flipping to top-right or bottom-left when that corner would cover text or leave the viewport. The active badge takes `--ring`; the others stay ink. | 1, 2, 5 outlines overlapped; planned 3 and 4 on one spot (#783) | Geometry-planned 1440, 390 |
| D4 | **A step's dialog open.** From 1200 px the step card sits beside the dialog (left, 340 px, top layer above the backdrop, never dimmed, never over the dialog). Below 1200 px the step's instruction is a strip at the top of the dialog body (`guide · n of 15 · <step>`, the instruction, pause); the card hides until the dialog closes. The pill is not used for dialogs. A dialog's own overlay tour stacks over the step card and gives it back on close (#766). | The card was dimmed behind the account dialog (#780) | Dialog-pay 1440, 1024, 390; Budget-dialog 1440, 390 |
| D5 | **The asked-for control is always lit**, even when it is not a point (the kind tab in new entry, set budget, the default scope). | #765 | Dialog-pay, Budget-do, Budget-dialog |
| D6 | **Forward only.** A done card's primary action names where it goes: `next: Categories`. On arrival the card shows `now on Settings › categories`. A user who wanders off gets `continue: Categories` (and pause). No "take me back" anywhere. | "Take me back" read as going backwards (#777) | Follow-done, -arrive, -off |
| D7 | **One welcome.** A single dialog: hello (Levi art and two lines; the plain variant drops the art and the dough words), the six chapters as chips, "Skip any step…", **Make it yours** (theme segmented with live preview, the starter's name field, hide Levi), actions later / start the guide. Later, ✕ or Esc leave the quiet Today notice. Meet Levi and the old welcome are retired. | Two dialogs in a row; "make it yours" vague (#781, #758) | Welcome 1440, 390; Welcome-plain; Today-later |
| D8 | **Starter categories are optional.** Step 3's card offers `starter categories` beside new category. The dialog lists Salary (income) and Rent, Groceries, Eating out, Transport (expense) pre-ticked, Bills unticked; every name is editable in place; add these creates the ticked ones as the user's own. The card shows live ticks `income ✓ · expense –`; the step's tour waits for one of each. | Categories were forced; tour fired after any one (#772) | Starter-dialog, Starter-done, tour-starter-dialog |
| D9 | **Step 7 "how it works".** The card shows the user's real window (`On payday: 1 dec – 27 dec, then 28 dec – 27 jan`, `Calendar months: 1 dec – 31 dec`) and a collapsed `how it works` disclosure that holds the full income-anchor rule, including the 1st-of-month and one-month cases. Accepted by the coordinator; no hint-line fallback. | Anchor text vague (wording review) | Anchor, Anchor-how 1440, 390 |
| D10 | **Budget walkthrough.** Step 11 rings set budget on the user's own expense line; the dialog preselects and rings `every month (default)`; done shows period, bar and ⋮ as points. Step 12 opens the ⋮ menu with edit budget lit and explains the three scopes on the card. "Set aside" replaces "allocated" everywhere. **Pause:** the pill shows on every page (bottom-right; phone: above the tab bar); Esc on the card collapses it to the pill; focus moves to the card title on step change and to the pill on collapse; the live region is the step line only (#763, #761). | No budget walkthrough; pause lost the guide | Budget-*, State-paused |
| D11 | **First-visit tours.** A page's tour opens by itself on the first visit (`tour · plan › year · first visit`, got it, `don't open tours by themselves`). Settings › preferences › Guide gets the guide progress with resume, the switch `page tours on first visit` (on by default) and `tours seen · n of N` with reset tours (confirmation line in place). | Pages without a guide step had no explanation (#784) | Tour-first-visit, Settings-guide |
| D12 | **Empty or deferred points.** A point with nothing to show is dropped and the rest renumbered. A user item outside the shown range: the card says where it is (`…after this period ends, so Upcoming now shows that period`) with one forward action. A gap left by a skipped step: its own card with `add {x}` that creates it and returns. Phone row ⋮ targets: the point is on the ⋮; its line opens the menu (the base's bottom sheet) and rings the item; the peek rides above the sheet. | Points 2 and 3 pointed at nothing; promote hidden (#779, #786) | State-out-of-range, State-prerequisite, Geometry-planned-menu, Budget-month 390 |
| D13 | **Safe areas.** The peek bar adds `env(safe-area-inset-bottom)`, the rail `env(safe-area-inset-right)`; pages use `viewport-fit=cover`. | Phone notch and home bar | Place-accounts 390, -short |

## Screens and states

| Page (package path) | Artboards (light, dark) | Viewports | Notes |
|---|---|---|---|
| pages/entry/welcome.html | Welcome | 1440, 390 | D7 |
| pages/entry/welcome-plain.html | Welcome-plain | 1440 | Levi hidden |
| pages/entry/today-later.html | Today-later | 1440 | after later, ✕, Esc |
| pages/tours/accounts.html | Place-accounts | 1440, 1024, 390 | D1, D2 collapsed |
| pages/tours/accounts--open.html | Place-accounts-open | 390 | peek expanded |
| pages/tours/accounts--short.html | Place-accounts-short | 667 × 375 | rail |
| pages/tours/planned.html | Geometry-planned | 1440, 390 | merged hole 3·4 |
| pages/tours/planned--menu.html | Geometry-planned-menu | 390 | row menu sheet, item ringed |
| pages/steps/06-pay--dialog.html | Dialog-pay | 1440, 1024, 390 | beside / strip / sheet strip |
| pages/steps/02-accounts-done.html | Follow-done | 1440 | `next: Categories →` |
| pages/steps/03-categories.html | Follow-arrive | 1440, 390 | `now on …`, ticks |
| pages/states/off-path.html | Follow-off | 1440, 390 | `continue: Categories` |
| pages/steps/03-starter-dialog.html | Starter-dialog | 1440, 390 | new overlay (adds = overlay) |
| pages/tours/starter-dialog.html | tour-starter-dialog | 1440, 390 | its tour board (G38) |
| pages/steps/03-categories-done.html | Starter-done | 1440 | three groups as points |
| pages/steps/07-anchor.html, 07-anchor--how.html | Anchor, Anchor-how | 1440, 390 | D9 closed / open |
| pages/steps/11-budget.html | Budget-do | 1440 | set budget ringed |
| pages/steps/11-budget--dialog.html | Budget-dialog | 1440, 390 | default scope ringed |
| pages/steps/11-budget-done.html | Budget-done | 1440, 390 | period, bar, ⋮ |
| pages/steps/12-one-month.html | Budget-month | 1440, 390 | menu open, edit budget lit |
| pages/states/out-of-range.html | State-out-of-range | 1440, 390 | D12 |
| pages/states/prerequisite.html | State-prerequisite | 1440, 390 | D12 |
| pages/states/paused.html | State-paused | 1440, 390 | pill |
| pages/tours/plan-year--first.html | Tour-first-visit | 1440, 390 | D11 |
| pages/settings/guide.html | Settings-guide | 1440, 390 | D11 |

### States not drawn (the drawn board's rule applies)

- The welcome at 320 px (390 rule); Budget-do and Starter-done at 390 (the peek-open card of Follow-arrive); Follow-done at 390 (peek with the forward action).
- Every other tour with the D1 to D3 rules (the accounts and planned boards are the pattern); the starter dialog at 1024 (the strip rule of D4 does not apply, the dialog has no step card beside it below 1200 px: the card hides).
- Reduced motion: no movement, the card appears in its corner.

## Components

All in `static/css/guide-rework.css`, on the canvas sheet `components.html`.

| Component | Class | Variants and states |
|---|---|---|
| Card placement | `.g-card.gr-at-br|bl|tr|tl` | the corner D1 picks |
| Point list | `.gr-pins li[aria-current]` | active (ground, `--ring` pin), other (one line) |
| Point stepper | `.gr-stepper` | ‹ n of N ›; count hidden in the collapsed peek |
| Lit target | `.gr-lit`, `--on`, `--bake`, `--ground`; `.gr-act`; `.gr-dim` | hole, active ring, asked-for control |
| Badge | `.gr-badge--tl|tr|bl`, `--on`; merged text `3·4` | outside the hole |
| Peek bar | `.g-card.gr-peek`, `--open`, `--over-sheet` | collapsed, open, above a menu sheet |
| Rail | `.g-card.gr-rail` | short screens |
| Dialog strip | `.gr-dstrip` | below 1200 px |
| Beside card | `.g-card.gr-beside` | from 1200 px |
| Asked-for tab ring | `.gr-kind-ring` | in a dialog |
| Forward action | `.gr-next`; arrival line `.gr-card__where` | D6 |
| Welcome | `.gr-welcome`, `__hello(--plain)`, `.gr-chapters`, `.gr-yours` | Levi, plain |
| Starter checklist | `.gr-checklist`, `.gr-check`, `__box[role=checkbox]`, `__name`, `__kind` | ticked, unticked |
| Ticks | `.gr-ticks`, `.gr-ok` | – / ✓ |
| How it works | `details.gr-how`; window `.gr-window` | closed, open |
| Alert line | `.gr-alert` | out of range (→), prerequisite (▲) |
| Settings switch | `.gr-switch[role=switch][aria-checked]`; `.gr-done-line` | on, off; reset done |
| Pause pill | `.g-pill.gr-pill` | desktop, phone |
| Row menu from a point | `.t-menu.gr-menu-at(--start)`; phone `.t-menu.gr-menu-sheet` | dropdown, sheet |

## Behaviour (wiring)

| Control | Does |
|---|---|
| ‹ › (stepper) | moves the active point; the badge follows; the card re-places (D1) |
| point line | makes that point active (same as ‹ ›) |
| expand ⌃ (peek) | opens or closes the peek (`aria-expanded`) |
| pause, Esc | collapse the card to the pill; focus to the pill |
| pill | resumes at the current step; focus to the card title |
| next: {page} / continue: {page} | navigates to the step's page and opens its card there |
| starter categories | opens the starter dialog; add these creates the ticked ones; cancel / ✕ closes |
| checkbox (starter) | ticks or unticks a row |
| how it works | opens or closes the disclosure |
| keep calendar months / start on payday | sets the anchor and moves to step 8 |
| add {x} (prerequisite) | opens what creates it, then returns to this step |
| show {range} (out of range) | moves Upcoming to that period; the points appear |
| got it (tour) | closes the tour, marks it seen |
| don't open tours by themselves | turns the switch off (Settings › Guide) |
| page tours on first visit | switch, stored per user |
| reset tours | clears seen tours; shows the done line |
| resume at step n | resumes the guide |
| later / start the guide / hide Levi / theme | as D7; theme applies live |

## Acceptance criteria (design-derived, per area)

1. **Placement (#776):** at 1440, 1024 and 390 the active hole and the asked-for control never intersect the card's box; when no corner is clear the page scrolls so 16 px separate them; inactive points are one line.
2. **Phone (#776):** under 768 px the collapsed peek is ≤ 64 px plus padding and sits above the tab bar plus the safe-area inset; open, it is ≤ 50 % of the viewport and its actions stay visible; under 500 px tall the card is a 300 px rail.
3. **Geometry (#783):** no two badges overlap; holes closer than 12 px merge with a joint badge; no badge covers text of its target.
4. **Dialogs (#780, #766):** with a step's dialog open the card is never below the backdrop; ≥ 1200 px it does not intersect the dialog; < 1200 px the strip is the first thing in the dialog body; closing a dialog tour restores the step card.
5. **Follow (#777):** no "take me back" string; every done card's primary action names its target page; the arrival line names the page.
6. **Welcome (#781, #758):** one dialog on first login; later/✕/Esc show the notice once and never reopen the welcome over a running guide.
7. **Starter (#772):** nothing is created without add these; names edited in the list are the names created; the categories tour waits for one income and one expense category.
8. **Step 7:** the window shows the user's real dates; how it works is closed by default and holds the full rule.
9. **Budget (#782, #774):** set budget and the default scope are lit; done shows three points on the user's own line; no "allocated" string remains.
10. **Tours (#784):** a page tour opens once per page per user when the switch is on; reset tours makes each open again.
11. **Pause and focus (#761, #763):** the pill shows on every page while paused; Esc collapses; focus never drops to body; only the step line is a live region.
12. **Empty points (#779, #786):** no point targets an absent element; a deferred item names where it is.

## Copy

Per wording doc final (wording v2 with the review conditions). The boards' strings are that copy; sample data: today 18 dec, Salary on the 28th, first period 1 dec – 27 dec, Everyday account 4,240.00 PLN, Birthday dinner 22 dec −180.00, Eating out budget 1,000.00.

## Motion

Unchanged from the guide (`../guide/MOTION-SPEC.md`). A corner change cross-fades the card (160 ms); reduced motion: no fade, no scroll animation.

## Tokens

New, layout only (no colour): `--guide-peek-h` 64px, `--guide-peek-max` 50%, `--guide-rail-w` 300px, `--guide-clear` 16px, `--guide-hole-pad` 6px (`docs/design/guide-rework/static/css/tokens.css`). Same in both themes.

## Data the app must provide

- The user's first period window and next window for step 7 (GuideFacts, #771).
- Which corner is clear (client measurement, D1) and whether a target exists in the DOM (D12).
- Tours seen per user and the first-visit switch (#784).

## Designer change requests

None beyond #770 (requirements delta: GU1.1 to GU1.14, S1.6, the optional starter set). The package copies `../guide/pages/steps/board.css` to `static/css/board.css` (README deviation 1); moving it to the guide package's `static/` is a follow-up for the guide package, not this release.

## Open questions

None open: each was decided in the table above.
