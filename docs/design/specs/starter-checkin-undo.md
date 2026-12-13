# Starter check-in undo — handoff spec

- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg ("Rising Dough · Goals & Starter", version `1797018415-8412`, 8 new artboards; existing boards unchanged)
- Design system: Rising Dough — Sourdough (`docs/design/system/`)
- Package: `docs/design/goals-starter/` (kind: extension, base: rising-dough-frontend), delta built by T-GS37 #594 in the starter release (3.8.0)
- Issue: #593 (T-GS36) · Requirements: `docs/requirements.md` §12.2 S1.3 ("Check-ins can be undone"; undo is a soft delete, audited). No change request: undo is already in scope.
- Agreed with the operator: 2026-12-11 (feature pre-work for 3.8.0; direction A, inline undo; "looks good, approve")

These boards belong to the starter release. They are not part of the goals package slices T-GS32..T-GS35 or the inventory in `docs/design/specs/goals-starter.md`. A goals-run builder that sees them on the canvas leaves them for T-GS37.

## Screens and states

| Page (package path) | Artboards (dark, light) | Viewports | Notes |
|---|---|---|---|
| `pages/today/checkin-undo.html` | `today-checkin-undo.dc.html`, `today-checkin-undo.light.dc.html`, `today-checkin-undo.p390.dc.html`, `today-checkin-undo.p390.light.dc.html` | 1440, 390 | today checked in by hand: `✓ today's covered · undo` |
| `pages/today/checkin-undo--earlier.html` | `today-checkin-undo-earlier.dc.html`, `today-checkin-undo-earlier.light.dc.html`, `today-checkin-undo-earlier.p390.dc.html`, `today-checkin-undo-earlier.p390.light.dc.html` | 1440, 390 | an earlier day checked in, today still open: `[ nothing to log today ]  ✓ monday's covered · undo` |

Both pages are the covered Today page (`today-covered`, package `pages/today/covered.html`) with only the Levi card's check-in line changed.

`today-covered` stays as drawn. In the app, the bare `✓ today's covered` pill with no undo is used only when the day has no manual check-in to undo. Per the copy deck, a day covered by a ledger entry shows `✓ today's covered · Logged, Levi's fed.`.

## Components

No new component, class or token. The line reuses:

- `rd-levi__check` (flex row, wrap, gap 4px 8px), the container of the open check-in controls;
- `rd-levi__done` (pill, `role="status"`), the covered state for today;
- `rd-muted` text, the covered state for an earlier day, next to the still-open today button;
- `rd-btn rd-btn--link`, the `undo` control, the same as `nothing on monday?` and the Ledger upcoming-row `undo`.

## Behaviour (wiring)

| Control | Shown when | Does | Package wiring |
|---|---|---|---|
| `undo` after `✓ today's covered` | today has a live manual check-in (`starter_checkins` row for today) | undoes today's check-in (soft delete, audited; T-GS15 #179) and swaps the card back to `[ nothing to log today ]` + `nothing on monday?` (board `today`) | link to the Today main page |
| `undo` after `✓ monday's covered` | an earlier day was just checked in from the card (`nothing on monday?`) | undoes that day's check-in; the line goes back to `[ nothing to log today ]` + `nothing on monday?` | link to the Today main page |
| `[ nothing to log today ]` (earlier page) | today not covered | checks in today | link to `checkin-undo.html` |

Rules for the app (T-GS17 #181):

- A dormant starter shows no check-in controls (S1.3); its primary action is `[ log something ]`, which opens the new-entry dialog (D-DORMANT).
- No undo when the day is covered by a ledger entry and has no manual check-in. Undo removes only the manual check-in, never the entry.
- The card shows undo only for the day the card last checked in. Older check-ins are not listed on the card; the drawer has no undo (not drawn).
- Undo sends `HX-Trigger: starter-changed` like the check-in itself (T-GS15c #294); it never toasts (S1.8: routine feeds do not toast).
- The control keeps focus order: after undo, focus moves to `[ nothing to log today ]`.

## Copy

| Element | String |
|---|---|
| control | `undo` |
| accessible name, today | `Undo today's check-in` |
| accessible name, earlier day | `Undo monday's check-in` (weekday name of the day, lower case as on the board) |
| covered, earlier day | `✓ monday's covered` |

T-GS37 adds these to the copy deck section "Check-in" of the delivered package.

## Motion

None new. The swap back to the open controls uses the existing state crossfade of `MOTION-SPEC.md`; with reduced motion the swap is instant.

## Tokens

None.

## Data the app must provide

- Whether the day shown has a live manual check-in (`starter_checkins`), separate from being covered by a ledger entry: `services.starter.view` exposes it for the card (T-GS14b #291 / T-GS17 #181).
- The weekday of the earlier day that was checked in (display only, formatted by the existing date helpers).

## Open questions

None.
