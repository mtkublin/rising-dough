# Goals and starter — handoff spec

- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg ("Rising Dough · Goals & Starter", live version reviewed `1797017673-084f` (180 boards, 43 stems = 148 + the 32 T-GS30 boards; `1797010353-58b0` is the version named in the run charter and in `goal-allocation-edit.md`, same 180-board set); R1 = goals, R2 = starter; every board has a light twin, dark is the default). Boards are named by the vendored page stems below; the 32 T-GS30 boards are named in `docs/design/specs/goal-allocation-edit.md`.
- Design system: Rising Dough — Sourdough (`docs/design/system/`)
- Brief: `docs/design/gamification-brief.md` · text inputs: `docs/design/rising-dough-goals-starter/COPY-DECK.md`, `MOTION-SPEC.md` (vendored 2026-11-19, ADR-0129, historical: the HTML there is NOT the build input, see Builder rules)
- Package: `docs/design/goals-starter/` (kind: extension, base: `rising-dough-frontend`)
- Issue: #313 (T-GS31, plan #163) · Requirements: `docs/requirements.md` §12 (§12.1 goals G1.1-G1.13 (G1.13 bakery shelf), §12.2 starter S1.x)
- Agreed with the operator: canvas R1 and R2 agreed 2026-11-19 (ADR-0129); T-GS30 boards 2026-12-11. Approval of this spec: the reviewer agent against the agreed canvas (T-MT32 #513, R1). A board the canvas does not draw goes to the designer as a change request, not to the builder.

Where this spec and the canvas disagree, the canvas wins and the builder records a deviation ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2). The spec author worked from the vendored folder (text-identical copy of the canvas boards), so the builder reads the canvas itself for geometry.

## Decisions the package must reflect

1. **Afford figure (G1.10, ADR-0129 §6; operator).** The warning uses the total free balance of asset accounts in base currency, not the handoff's "cash after planned payments minus goals". Copy is the canvas sentence: `▲ Over the budget by 12,200.19, and it would dip into 383.47 set aside for goals.` with X = amount − total free asset balance. The fits case reads `Fits the budget. Goals stay untouched.` This is deviation 2 below.
2. **Default starter name Levi** (S1.9); renaming lives in Settings → Preferences only.
3. **Badge in the header**, not the rail: desktop left of `[ new entry ]`, phone top header left of settings. It shows the state and opens the Levi drawer; label `Levi is rising. Open starter`.
4. **Starter detail is a drawer** (`starter/drawer`).
5. **Shelf (G1.13)**: one loaf per goal with `first_reached_at`; shape `crc32("rd:" + goal.id) % 4` over boule, batard, baguette, tin; goal colour; kept on archive; a deleted goal's loaf leaves (see `goal-delete`).
6. **Parity strict 0.1 %** (operator): `just check-handoff docs/design/goals-starter --render --parity <refs>` runs at 0.1 %; the one exception is handoff deviation 4 (item 5 below; operator approval 2026-12-12).
7. Nothing in this package changes balances, budget or analytics (G1.11); allocations are earmarks.

## Builder rules

- **Extension, no chrome copy.** Pages link the base `rising-dough-frontend` by relative path (`../../../rising-dough-frontend/static/css/main.css` and its pages for header, tabs, dialog, buttons, fields, toast, `rd-menu`, `rd-check`). The vendored `css/base.css` and its header mirror are not copied. Only goals and starter CSS (`goals.css`, `starter.css`, `starter-motion.css`, `shelf.css`) are ported, as `static/css/*.css` in `@layer components`.
- **One markup per page.** Light and dark come from the tokens (`[data-theme]`); no `.light.html` twin, no second copy of any page.
- **Tokens only.** No colour literals in CSS, HTML or SVG fills. New tokens go in the extension `static/css/tokens.css` (section Tokens): `--starter-*`, `--shelf-*`, `--bar-save`. No base token is redefined.
- **Art inline.** Levi (5 states, card and badge variants, layer names `starter`, `jar`, `jar-glass`, `lid`, `dough`, `dough-surface`, `flow`, `trails`, `pops`, `face`, `sleep-bubble`, `bubbles`) and the four loaves are inline SVG with `fill="var(--starter-…)"` / `var(--shelf-…)` (or `currentColor`), not `<img>` files, so both themes work. Source shapes: vendored `assets/starter/*.svg`, `assets/shelf/*.svg`.
- **Vendored fonts only** (ADR-0113): the base package's `static/fonts`; no Google Fonts link, no external URL.
- **Every control wired or inert.** Controls link to the page named in Behaviour; a control the canvas draws as a sample or disabled carries `data-handoff-inert="<reason>"`.
- **Reference pages are samples**: specimen groups carry `data-handoff-inert="specimen"`.
- Idle loops are opacity-only cell blinking (MOTION-SPEC); `prefers-reduced-motion` shows the stills as drawn.
- Pages are 1440 and 390 (and 320 for stems `plan-goals`, `goal-laptop`, `goal-new`, `goal-allocate`, `accounts`, `today`, `starter-drawer`, `settings-preferences` (each `.p320.dc.html` and `.p320.light.dc.html`, 16 boards), each held by its package page at 1440, 390 and 320); no horizontal scroll at 320. Breakpoint 768 px (menus and dialogs become sheets below).

## Screens and states

Package path `pages/<area>/<screen>[--<state>].html`. "Canvas stem" is the vendored page name (dark `<stem>.html`, light `<stem>.light.html`). Canvas boards are 1440 and 390, plus 320 for the 8 stems listed in Builder rules. 31 screens.

### Slice T-GS32 — goals list and detail (#314)

| Page | Canvas stem | Notes |
|---|---|---|
| `pages/goals/list.html` | `plan-goals` | Plan → Goals, order, reached and behind states |
| `pages/goals/list--empty.html` | `plan-goals-empty` | no goals, invitation |
| `pages/goals/list--one.html` | `plan-goals-one` | one goal |
| `pages/goals/list--many.html` | `plan-goals-many` | 10+ goals, archived group |
| `pages/goals/detail--envelope.html` | `goal-vacation` | Vacation: allocations per account, history, ⋮ per row |
| `pages/goals/detail--networth.html` | `goal-networth` | net worth goal, forecast vs target, no allocate/release |
| `pages/goals/detail--behind.html` | `goal-laptop` | envelope behind, monthly gap |
| `pages/goals/detail--no-deadline.html` | `goal-emergency` | ETA from pace |

### Slice T-GS33 — goal dialogs and accounts (#315)

| Page | Canvas stem | Notes |
|---|---|---|
| `pages/goals/new.html` | `goal-new` | new goal dialog |
| `pages/goals/new--errors.html` | `goal-new-errors` | field errors |
| `pages/goals/edit.html` | `goal-edit` | target, deadline, name, colour, note editable; currency fixed |
| `pages/goals/allocate.html` | `goal-allocate` | allocate dialog, live result line |
| `pages/goals/allocate--error.html` | `goal-allocate-error` | `▲ Only X is free in <account>.` + quick fix |
| `pages/goals/allocate--eur.html` | `goal-allocate-eur` | foreign-currency account, converted line |
| `pages/goals/release.html` | `goal-release` | release dialog |
| `pages/goals/archive--reached.html` | `goal-archive-reached` | archive, reached goal |
| `pages/goals/archive--open.html` | `goal-archive-open` | archive, states the remainder released per account |
| `pages/accounts/accounts.html` | `accounts` | allocated / free columns once anything is allocated |
| `pages/accounts/accounts--over-allocated.html` | `accounts-over-allocated` | `over-allocated by X`, goals flagged unbacked |

T-GS30 boards (canvas versions `1797017673-084f` live, `1797010353-58b0` in the charter; spec `docs/design/specs/goal-allocation-edit.md`; all slice T-GS33; 8 stems x 4 files = 32 boards: `<stem>.dc.html`, `.light.dc.html`, `.p390.dc.html`, `.p390.light.dc.html`; each package page holds dark and light, 1440 and 390):

| Page | Artboard stem |
|---|---|
| `pages/goals/detail--history-menu.html` | `goal-history-menu` |
| `pages/goals/allocation-edit.html` | `goal-allocation-edit` |
| `pages/goals/allocation-edit--error.html` | `goal-allocation-edit-error` |
| `pages/goals/detail--allocation-deleted.html` | `goal-allocation-deleted` |
| `pages/goals/list--menu.html` | `plan-goals-menu` |
| `pages/goals/delete.html` | `goal-delete` |
| `pages/goals/list--archived-menu.html` | `plan-goals-archived-menu` |
| `pages/goals/release--error.html` | `goal-release-error` |

### Slice T-GS34 — Today, starter and settings

Starter pages stay in this slice (operator).

| Page | Canvas stem | Notes |
|---|---|---|
| `pages/today/today.html` | `today` | period, afford check, net worth, Levi and top-3 goals, Upcoming |
| `pages/today/today--afford-goals.html` | `today-afford-goals` | afford dips into goals; copy per Decision 1 |
| `pages/today/today--no-goals.html` | `today-no-goals` | goals slot invites creating one |
| `pages/today/today--covered.html` | `today-covered` | check-in done |
| `pages/today/today--dormant.html` | `today-dormant` | Levi dormant, wake up |
| `pages/today/today--starter-hidden.html` | `today-starter-hidden` | `show_starter` off: no card, badge or toasts |
| `pages/today/today--milestone-toast.html` | `today-milestone-toast` | milestone toast |
| `pages/starter/drawer.html` | `starter-drawer` | Levi drawer: large starter, recent feeds, milestones |
| `pages/today/today--welcome.html` | `today-welcome` | welcome dialog, meet Levi |
| `pages/goals/list--loaf-baked.html` | `goals-loaf-baked` | shelf with the new loaf (R2, G1.13); in this slice because it needs the starter and shelf art, although its base is the goals list from T-GS32 |
| `pages/settings/preferences.html` | `settings-preferences` | show-starter toggle, starter name |
| `pages/settings/preferences--starter-off.html` | `settings-preferences-off` | Levi hidden |

### Slice T-GS35 — references

| Page | Canvas board | Notes |
|---|---|---|
| `pages/reference/components.html` | `Ref-components` (vendored `components.html`) | specimens, all `data-handoff-inert="specimen"` |
| `pages/reference/motion.html` | `Ref-motion` (vendored `motion.html`) | MOTION-SPEC table live |
| `pages/reference/copy.html` | `Ref-copy` (vendored `copy.html`) | copy deck |
| `pages/reference/starter-directions.html` | `StarterDirections` | the starter art directions board; reference only, not wired into the app |

### Coverage

31 screen stems = 8 (T-GS32) + 11 (T-GS33) + 12 (T-GS34). Plus 4 reference boards (T-GS35) and the 8 T-GS30 stems (T-GS33). No board is unmapped; a canvas board that is not in a table above is a defect of this spec: the builder reports it in `LEFT` and the designer decides.

## Components

New classes in `@layer components`, in the extension CSS; base components reused as they are (`rd-btn`, `rd-menu`, `rd-toast`, `rd-check`, dialog and sheet, combobox from Allocate, `rd-title`, `rd-caption`).

| Group | What it is | Source |
|---|---|---|
| goals | goal row, progress bar (`--bar-save`), status flags (reached, behind, unbacked), allocation history row, result line, quick-fix button | vendored `goals.css` |
| starter | `rd-starter` card, badge, swap (two stills crossfade), drawer, feeds list, milestones, welcome dialog | `starter.css`, `starter-motion.css` |
| shelf | `rd-loaf` (4 shapes), shelf plank, hover/focus/tap label | `shelf.css` |

Each control in `Ref-components` is listed once on `pages/reference/components.html`. T-GS30 adds no component (see its spec).

## Behaviour (wiring)

- Header badge → `starter/drawer`; `[ new entry ]` and rail items link to the base pages.
- Plan tabs → Goals list; goal row → detail; `[ new goal ]` → `new`; goal row ⋮ and history ⋮ → menus per `goal-allocation-edit.md`.
- Detail: `allocate`, `release`, `edit`, `archive` open the matching dialog over the detail; dialogs close back to it (`cancel`, ✕). Net-worth goals have no allocate or release.
- Dialog error states show their `▲` line and disable the primary until valid; the quick fix fills the permitted amount.
- Accounts: allocated / free appear only once anything is allocated; over-allocated links to the affected goals.
- Today: goals card top 3 → detail; empty slot → `new`; afford check shows the Decision 1 sentence; Levi card → drawer; wake up and check-in play the fed motion and the covered state.
- Milestone toast: auto-dismiss, `view` opens the drawer. Welcome: closes and shows the card.
- Preferences: toggle off → `preferences--off` and `today/starter-hidden`; the name field is the only rename path.
- Archived rows, `bring back`, delete, undo: per `goal-allocation-edit.md`.
- Anything drawn only as a sample or disabled: `data-handoff-inert`.

## Copy

Source: canvas `Ref-copy`, vendored `COPY-DECK.md` (sections voice, name and states, recent feeds, check-in, milestones, moments, preferences, goals release 1, words kept apart), used as text input; T-GS30 strings in `goal-allocation-edit.md`. Strings on the pages equal the canvas; the afford sentence is Decision 1.

## Motion

Source: canvas `Ref-motion`, vendored `MOTION-SPEC.md`. Summary: idle loops opacity-only (dormant 7 s … overflowing 2.8 s), fed flash 700 ms, state change crossfade 300 ms, wake up 1100 ms, welcome 240 ms + 700 ms, milestone toast 200 ms in and out, loaf baked 400 ms in four row bands, loaf label 150 ms. Reduced motion: stills as drawn, instant swaps, fade only for dialogs and toasts.

## Tokens

New in the extension `static/css/tokens.css`: light value in `:root`, dark value in both dark selectors (handoff-template). Values come from the vendored `tokens.css`, which has dark in `:root` and light in `[data-theme="light"]`; the builder moves them to the template layout.

| Token | Dark | Light | Use |
|---|---|---|---|
| `--starter-dough` | `#f4e4c1` | `#efc27f` | dough fill |
| `--starter-light` | `#fbf2dd` | `#f8dcae` | dough highlight |
| `--starter-crust` | `#e3c08a` | `#c98b45` | crust |
| `--starter-caramel` | `#d6a86a` | `#b0702f` | caramel ripple |
| `--starter-crumb` | `#b07a45` | `#8a4f1f` | crumb |
| `--starter-glass` | `#1a1a17` | `#fcfaf7` | jar glass |
| `--starter-glass-hi` | `#3d3d38` | `#ece4d9` | glass highlight |
| `--starter-wall` | `#55554e` | `#7a6d5f` | jar wall |
| `--starter-wall-strong` | `#8a8a80` | `#4f4740` | jar rim |
| `--starter-accent` | `#ff5a1f` | `#ff5a1f` | starter accent |
| `--shelf-plank` | `#3d3d38` | `#d9cfc3` | shelf plank |
| `--shelf-leg` | `#2a2a26` | `#ece6de` | shelf leg |
| `--bar-save` | `#d7ff5c` | `#ff5a1f` | savings progress bar |

Colour literals in the vendored SVG fills become these tokens; the goal colour comes from the goal colour token set (`category-colors`), not a literal. Any other literal is reported to the designer.

## Deviations (known, recorded in the package manifest)

1. One markup per page and extension of the base instead of the vendored chrome mirror (structure; no visual change).
2. Afford warning figure and sentence: G1.10 free asset balance, canvas sentence (Decision 1).
3. Fonts from the base package instead of Google Fonts (ADR-0113).
4. Inline token-filled SVG instead of `<img>` and literal fills.
5. `plan-goals-many` at 390 px (light, dark): The canvas board's goal-list and shelf rows have fixed min-widths that overflow its 390 px root to 402 px. The page does not scroll sideways, so parity compares the 390 px frame of the board (region [0, 0, 390, 3528]); the measured 0.1070 % (dark) and 0.1081 % (light) come from tab-bar and shelf sub-pixel anti-aliasing. Tolerance 0.11 % on this page (the checker sets it per page; only the two 390 boards need it, the 1440 boards pass at 0.1 %); operator approval 2026-12-11, goals run. The board is to be fixed in a later designer round. Operator approved 2026-12-12: ratio 0.11 % and cluster 300 px (largest differing region 285 px dark, 281 px light, the plus circle edge). Both are per page, so they also cover the page's 1440 boards, which measure 0.0113 % / 22 px (dark) and 0.0137 % / 29 px (light) against the strict limits (0.1 % / 52 px). Root cause: the canvas board overflows 390 to 402 px (plan-goals-many.p390.dc.html:591); the designer fix follows under #186 (#604, designer fix).

6. `plan-goals-archived-menu` at 390 px (light, dark): the canvas board overflows its root to 402 px (same cause as item 5); parity compares the 390 px frame (region [0, 0, 390, 3528]) and passes the strict 0.1 % and 52 px limits. Handoff deviation 13.

Slice T-GS34 (#316) names its pages as in the table above (handoff deviation 14; `goals/list--loaf-baked` was built in T-GS32) and adds handoff deviations 15 (base chrome, renamed classes) and 16 (stand-ins for the server); every slice 3 board passes the strict 0.1 % and 52 px.

Only handoff deviation 4 (item 5 above) widens the parity tolerance (0.11 %, `list--many` page; operator approval 2026-12-12).

## Data the app must provide

- Free balance per asset account (balance − Σ allocations) and the total free in base currency for the afford figure.
- Allocation history per goal with account and date; held per (goal, account); progress and projection (G1.6, G1.7).
- Starter state, last fed, recent feeds, milestones, `show_starter`, `starter_name` (default Levi).
- Shelf: goals with `first_reached_at`, goal id for the loaf shape.

## Open questions

- 320 px boards: drawn for stems `plan-goals`, `goal-laptop`, `goal-new`, `goal-allocate`, `accounts`, `today`, `starter-drawer`, `settings-preferences` (each `.p320.dc.html` and `.p320.light.dc.html`, 16 boards). Every other stem uses its 390 board at 320 and must not scroll horizontally.
