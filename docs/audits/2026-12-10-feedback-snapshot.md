# Frontend audit 2026-12-10: T-FB22 snapshot capture (feedback dialog)

Item T-FB22 (issue #262), branch `wi/feat/feedback/T-FB22`, audited at `3b105d8d`.
Change: `fragments/dialogs/feedback.html` includes the module script `rd/js/feedback-snapshot.js` (clone, mask, gzip,
base64 of the page into the hidden `snapshot` field when "attach this page" is ticked; the too-big line
`#fb-attach-err` over 2 MB). Design-Ref: docs/design/feedback/ (snapshot page, errors), docs/design/specs/feedback.md.

Run: `frontend-visual-audit` skill (Playwright Chromium; overflow predicate and duplicate-id check of
`scripts/audit_frontend.py`, `domcontentloaded` plus `main`, a `securitypolicyviolation` listener that logs CSP
violations as console errors), under the heavy lock, on a migrated scratch copy of `data/demo.sqlite` (never
`data/budget.sqlite`), scratch admin login. Themes light and dark (localStorage `rd-theme`). 36 captures (3 routes
x 3 viewports x 2 themes x dialog closed / opened by `showModal()` with "attach this page" ticked), all HTTP 2xx,
zero 4xx/5xx responses. Screenshots: `<scratchpad>/fb22a/shots/<theme>_<width>_<route>_<closed|open>.png` and
`toobig_<theme>_<width>.png`. Viewed: light 1440 /today open, light 375 /today open, too-big light 1440 / light 375 /
dark 1440.

## Routes x viewports (1440, 1024, 375 each; light and dark; closed and open)

| Route | hScroll | overflowing | dupIds | consoleErrors (incl. CSP) | requestFailures |
|-------|---------|-------------|--------|---------------------------|-----------------|
| /today | 0 | 0 | 0 | 0 | 0 |
| /ledger | 0 | 0 | 0 | 0 | 0 |
| /settings | 0 | 0 | 0 | 0 | 0 |

Identical in all 12 combinations per route (36 captures, totals 0/0/0/0/0). Dialog 560 px wide at 1440 and 1024
(scrollWidth = clientWidth), full-width sheet at 375. Hint "Amounts, names and notes are masked. The page layout goes
public with your report." visible under the ticked box; the `snapshot` field stays disabled until send. Exactly one
`#feedback` per page, broken images 0.

## Forced states

- Too big: 120000 filler nodes injected into `main` (about 4.5 MB masked), tick, title typed, [ send ]. The line
  "This page is too big to attach. Untick it to send." shows under the hint (`rd-field__error`, red in both themes;
  box 464-976 px at 1440, 16-359 px at 375, wrapped to two lines inside the sheet, no overflow, one
  `#fb-attach-err`, `aria-describedby="fb-attach-hint fb-attach-err"`). No POST was sent. Captured at 1440 and 1024
  light, 375 light, 1440 dark. Console errors 0, request failures 0. Unticking hides the line; sending then posts
  without a `snapshot` field.
- Normal page, ticked, POST `/feedback` intercepted: one POST with `snapshot` (5134 chars light, 5052 dark base64) and
  `path=/today` (no query); zero console errors, so no CSP violation from the module script or CompressionStream.

## Step 3b

- Template logic: `rg 'float|/ ?100|\* ?100|\{% *set'` over `fragments/dialogs/feedback.html`: no match; the added lines
  of the touched templates (`data-snapshot-keep` attributes) contain no arithmetic or literals. Values come from the
  view model (`fb.*`). Ok.
- Swap targets: every `hx-target` on the 18 page loads matches exactly one element (0 bad). The dialog adds none. Ok.
- Failing saves: the forced too-big case shows a visible error and blocks the send (no POST). Server-side 404/409/500
  of `POST /feedback` belong to the wiring item T-FB23 (the form is still a native submit here); not applicable.
- No money or numbers are printed by the dialog. IDs after the error line is added: one `#fb-attach-err`, no
  duplicates. No `HX-Trigger` involved.

## Findings

None blocking. Polish (not blocking):
1. The too-big line uses `rd-field__error` (inset 16 px, `padding-inline-start: var(--space-4)`) while the hint above it
   and the tick label are inset 32 px (`.rd-fb-hint`, margin-left `--space-8`); at 375 the red line sits flush
   left of the wrapped hint text. `feedback-report.css` already has `.rd-fb-hint--error` (same inset as the hint,
   `--color-over`); using it for the line would align it. Screenshot: shots/toobig_light_375.png.
2. Title placeholder still cut at 375 ("... doesn't move af"), carried over from the T-FB21 audit.

## UI review
LAYERS design-system=on base-ui=on handoff=none (Design-Ref: docs/design/feedback/, docs/design/specs/feedback.md line 164)
CHECK-UI: PASS
ROUTES: /today[dialog open, attach ticked, too-big line forced] x 1440/375 x light/dark (inset and colour measured); closed/open dialog on /today, /ledger, /settings x 1440/1024/375 x light/dark taken from the visual-auditor record (36 captures, diagnostics 0)
FINDINGS:
  - none. Too-big line at 72a7584a: left edge equals the hint (496px at 1440, 48px at 375, both themes), 12px like the hint, colour is the over token (light rgb(163,21,77), dark rgb(255,79,139)), no horizontal scroll, no console errors, aria-describedby lists the hint and the line.
SUGGESTIONS:
  - The error line sits flush under the two-line hint at 375 (both carry margin-top -space-1); a small gap would read easier (feedback-report.css:236).
  - Title placeholder cut at 375: T-FB21 carry-over, as the auditor noted.
  Shots: scratchpad/uir/shots/toobig_{light,dark}_{1440,375}.png
VERDICT: PASS
