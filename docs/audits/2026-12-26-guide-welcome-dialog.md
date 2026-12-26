# Visual audit: the one welcome dialog (#781)

Skeleton written by the implementer; the `visual-auditor` fills the diagnostics and the UI review lines. Design-Ref: `docs/design/specs/guide-rework.md` D7, boards `docs/design/guide-rework/pages/entry/welcome.html` and `welcome-plain.html`, copy `docs/design/specs/guide-rework-copy.md`.

## Routes and diagnostics
| Route / state | Widths x themes | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /today, first visit of a fresh user: one welcome open, starter shown (`Hi, I'm Levi.`) | 1440, 1024, 375 x light, dark | pending | pending | pending | pending | pending |
| /today, first visit, starter hidden (`Welcome.`, no starter lines, no name field) | 1440, 1024, 375 x light, dark | pending | pending | pending | pending | pending |
| /today after later (✕, Esc or backdrop): dialog gone, `later` notice, no reopen on reload | 1440, 1024, 375 x light, dark | pending | pending | pending | pending | pending |
| Bad starter name: `▲ Name must be 1–24 characters.` under the field, nothing stored | 1440, 1024, 375 x light, dark | pending | pending | pending | pending | pending |

## Behaviour
- One dialog, no `#starter-welcome-loader`. `start the guide` and `later` store `welcome_seen_at` and `starter_welcomed` in one POST; ✕, Esc and the backdrop post `later` without the typed name.
- `start the guide` lands on /accounts with step 1's card. `hide Levi` hides the starter and the dialog returns without the starter lines.
- The theme switch is the Preferences one (`theme-switch.js`, localStorage): the page changes as you pick.

## Step 3b
- Template: no arithmetic or `float`; every string comes from `guide_copy.WELCOME_*`.
- HTMX: close and `hide` post to `/guide/welcome` with `hx-swap="none"` and answer `HX-Refresh`; a failed save shows the error flash or the 422 dialog.

## Design deviations
1. `.rd-welcome__*` rules in `starter-welcome.css` instead of the package-only `.gr-welcome*`, `.gr-chapters`, `.gr-yours*`: same grid, tokens and look. The chapters are pills in a `<ol>`; the segmented theme control is the app's `rd-segmented` with `aria-pressed` (the board uses `role=switch`).
2. The hide link is an `rd-btn--quiet` button (no `b-link` component in the app).

## UI review
pending
