# Rising Dough · Goals and starter (extension package)

Static HTML and CSS for Plan › goals, goal detail and the bakery shelf. It extends the base package
`../rising-dough-frontend/` and links its `static/` by relative path; it copies none of it. Open **`index.html`**
from disk (theme switch: system · light · dark); **`components.html`** shows the new pieces.

This is the second slice (T-GS33, #315) of the package, on top of the goals list and detail (T-GS32, #314): the goal
dialogs, the row menus, the allocation edit pages and the accounts pages. Today, the starter and settings (T-GS34)
extend `handoff.toml` and `static/` in a later slice.

## Source
- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg (*Rising Dough · Goals & Starter*, live version `1797017673-084f`; R1 = goals, R2 = starter; agreed with the operator 2026-11-19, T-GS30 boards 2026-12-11).
- Spec: `docs/design/specs/goals-starter.md` (slice T-GS32); issue #314, plan #163.
- Design system: Rising Dough · Sourdough (`docs/design/system/`). Delivered 2026-12-11.

## What changed
- **New pages (9):** `goals/list` (+ `--empty`, `--one`, `--many`, `--loaf-baked`) and `goals/detail--envelope` (Vacation, reached), `--networth` (100k net worth, forecast against target, no allocate or release), `--behind` (New laptop), `--no-deadline` (Emergency fund, ETA from pace). Each page is held at 1440, 390 and, for `list` and `detail--behind`, 320, in light and dark: 40 `[[board]]` rows. `list--loaf-baked` is listed in the issue for this slice although the spec puts it in T-GS34; it is built here because it is the goals list plus the shelf and a toast.
- **Feature stylesheets, tokens only:** `static/css/goals.css` (set-aside hero, goal list and rows, block bar, status line, goal tag, empty state, goal detail, history, net-worth chart, toast; phone block below 768 px), `static/css/shelf.css` (`rd-shelf`, four loaf shapes, plank, legs, label on hover or focus), `static/css/starter.css` (the header badge only; the card, drawer and motion are T-GS34).
- **New tokens** in `static/css/tokens.css` (light in `:root`, dark in both dark selectors): `--starter-*`, `--shelf-*`, `--bar-save`, the sixteen `--goal-<name>` preset hues and the `--goal-edge-mix`, `--goal-edge-with`, `--goal-tint-mix` theme switches. No base token is redefined.
- **Art is inline SVG** with no `fill` attribute: the badge cells take `--starter-*` and the loaf cells take the goal colour (`--cat` from `data-goal-color`) through CSS classes.
- Example figures are the canvas's, page by page (hero 25,000.00 = 14,500.00 + 9,300.00 + 1,200.00 = 25,000.00; net worth 71,400.00).

- **Slice 2 (T-GS33), 19 new pages, 82 new `[[board]]` rows (1440, 390 and, for `goals/new`, `goals/allocate` and `accounts/accounts`, 320; light and dark):**
  - dialogs over the goal pages: `goals/new`, `new--errors`, `edit`, `allocate` (account list open), `allocate--error`, `allocate--eur`, `release`, `release--error`, `archive--reached`, `archive--open`, `delete`, `allocation-edit`, `allocation-edit--error`;
  - menus and a toast: `goals/list--menu`, `list--archived-menu`, `detail--history-menu`, `detail--allocation-deleted` (undo toast);
  - `accounts/accounts` (allocated and free columns) and `accounts/accounts--over-allocated` (notice, flagged row).
- **A dialog is a page.** The trigger on the goal pages links to the dialog page; `cancel`, the x, `keep it` and the primary go back to the goal page or on to the page the canvas names. The page behind a dialog is the goal page dimmed to 35 % (the delete confirm sits over the undimmed list, like the canvas). Below 768 px a dialog is a bottom sheet and a row menu an action sheet with a scrim; the markup is the same.
- **Wiring.** The Vacation row menu on `goals/list`, the Road bike row on `list--many` and the 14 NOV history row on `detail--envelope` open the drawn menus; the other row menus stay inert samples (the canvas draws one menu per list). `static/js/goals.js` is a stand-in for the server (delete it when the templates are wired): the quick fix fills the permitted amount and enables the primary; typing above it brings the `▲` line back and disables the primary; the new goal's primary goes to `new--errors` when the name is empty; account options, colour swatches and the default colour toggle.
- **New CSS** in `static/css/goals.css`: `rd-goverlay`, `rd-gdialog*`, `rd-gfield*`, `rd-gfields`, `rd-gfieldset*`, `rd-gchoice*`, `rd-glistbox`, `rd-goption`, `rd-gcolour*`, `rd-gswatch*`, `rd-gmenu*`, `rd-gsheet-scrim`, `rd-gacct*`, `rd-gnotice`, `rd-gpanel-top`, `rd-gspark`, `rd-gover*`, `rd-btn--ink`, the stage (`rd-gstage`, `rd-gbackdrop`); all on `components.html`. **New tokens** (`tokens.css`): `--goal-backdrop` (the canvas scrim colour) and `--goal-rule-strong` (dashed colour preview rule).

## Deviations
Numbered like the `[[deviation]]` rows in `handoff.toml`. Only deviation 4 widens a parity tolerance (0.11 %, operator approval 2026-12-11); the rest stay at 0.1 %.

1. **Base chrome, one markup per page.** The canvas boards carry a vendored copy of the old chrome (`rd-header`, `rd-bake`, `rd-panel`, `rd-tab`, `rd-btn` variants). The pages use the base's top bar, hero, panel, tabs, tab bar and buttons instead, with the differences in `goals.css` (14 px page text, outlined buttons, the canvas `rd-btn--primary` border, caption caps). Where the base owns a class name the canvas class is renamed: `rd-bar`, `rd-status`, `rd-row`, `rd-stats`, `rd-chart`, `rd-loaf`, `rd-toast` are `rd-gbar`, `rd-gstatus`, `rd-grow`, `rd-gstats`, `rd-gchart`, `rd-shelf__loaf`, `rd-gtoast`. The rendered text equals the canvas text.
2. **Fonts and tokens from the base package** (ADR-0113): no Google Fonts link; goal presets are `--goal-*` tokens (the canvas used literals in `[data-color]`), and the loaf cell colours come from tokens instead of `fill` attributes.
3. **Header and tab targets go to base pages.** Brand, nav, `[ new entry ]`, settings, sign out and the plan tabs (budget, year, forecast, analytics) lead to the base package pages; the plan tabs are the canvas's five, without the base's `rules` tab.
4. **Shelf labels do not overflow the page** (`pages/goals/list--many.html`, 390 px, light and dark). The canvas board's goal-list and shelf rows have fixed min-widths that overflow its 390 px root to 402 px. The page does not scroll sideways, so parity compares the 390 px frame of the board (region [0, 0, 390, 3528]); the measured 0.1070 % (dark) and 0.1081 % (light) come from tab-bar and shelf sub-pixel anti-aliasing. Tolerance 0.11 % on this page (the checker sets it per page; only the two 390 boards need it, the 1440 boards pass at 0.1 %); operator approval 2026-12-11, goals run. The board is to be fixed in a later designer round. Operator approved 2026-12-12: ratio 0.11 % and cluster 300 px (largest differing region 285 px dark, 281 px light, the plus circle edge). Both are per page, so they also cover the page's 1440 boards, which measure 0.0113 % / 22 px (dark) and 0.0137 % / 29 px (light) against the strict limits (0.1 % / 52 px). Root cause: the canvas board overflows 390 to 402 px (plan-goals-many.p390.dc.html:591); the designer fix follows under #186 (#604, designer fix).
5. **Phone tab bar is sticky at the end of the page** instead of the canvas's absolute bar at the bottom of the board. It sits where the canvas draws it and stays on screen while scrolling. `detail--behind` and `detail--networth` set `--page-min-height` so a fractional content height keeps its fraction (the bar lands on the same pixel row as on the canvas).
6. **Toast:** the loaf-baked toast is `rd-gtoast` (ink pill with an outlined action, canvas design); the base `rd-toast` has a filled action pill. It is `position: fixed`, centred, 24 px (88 px on phone) above the bottom edge.
7. **Starter badge is a still.** The header badge draws Levi's `rising` still; the idle loops and the other states are T-GS34.

8. **Dialog, menu and accounts classes are `rd-g*`** (T-GS33). The canvas names (`rd-overlay`, `rd-dialog`, `rd-field`, `rd-menu`, `rd-acct`, `rd-swatch` and so on) are taken by the base with other sizes, so the canvas CSS is ported under new names instead of reusing the base components. The T-GS30 spec names the base `rd-menu`; the base menu is 1 px taller per row than the canvas piece, which the strict parity rules out. No visual change.
9. **Two new tokens**, `--goal-backdrop` (#3a3530 light, #050504 dark) and `--goal-rule-strong`: the canvas scrim and dashed preview rule are not the base `--color-scrim` or `--color-annotation`. The spec lists no token for them.
10. **Dialog states are pages and the server is a stand-in** (`static/js/goals.js`): see What changed. Where the canvas draws a link the page links; the error pages (`new--errors`, `allocate--error`, `release--error`, `allocation-edit--error`) are also reached from `index.html`.
11. **Browser defaults the canvas keeps.** The placeholder colour is the browser's (`revert`), the disabled primary is the canvas's plain outlined text, and on the phone sheet the glyphs the vendored font lacks (`≈`) take the system font in the canvas (the stack `"Geist Mono", Menlo, …`; no effect off macOS). Pages: `goals/allocate--eur`, `allocation-edit`.
12. **Account pages are named `accounts/accounts` and `accounts/accounts--over-allocated`** (task #315); the spec table said `allocated` and `over-allocated` and is updated.
13. **`goals/list--archived-menu` at 390 px compares the 390 px frame** (region [0, 0, 390, 3528]): the canvas board overflows its root to 402 px, like `plan-goals-many.p390` (deviation 4, same cause). The page itself does not scroll sideways. The region is the only change: the board passes the strict 0.1 % and 52 px limits, no tolerance is widened.

## Not in this package
- **Row menus for the other goals and history rows:** the canvas draws one menu per list; the other row menus are inert samples. The reorder handles are inert too (no drag state is drawn). `bring back` and its toast (`Road bike is back`) and the delete toast are described in the T-GS30 spec but have no board.
- **Today, starter card, drawer, welcome, milestone toast, preferences (T-GS34):** the badge in the header is inert until the Levi drawer exists; Levi motion (MOTION-SPEC) and the reduced-motion stills are T-GS34.
- **Reference boards and the starter directions board (T-GS35).**
- **320 px boards of the other stems:** only `plan-goals` and `goal-laptop` have 320 boards in this slice; the other pages use their 390 board at 320 and do not scroll sideways.
- The base package pages, scripts, fonts and icons: used from `../rising-dough-frontend/`.
