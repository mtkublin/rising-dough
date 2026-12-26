# Visual audit: first-visit page tours, Settings switch and reset (#784)

Branch `wi/feat/guide-rework/784`, base `origin/feat/guide-rework`. Design-Ref: `docs/design/specs/guide-rework.md` D11, `docs/design/specs/guide-tours.md`, boards `docs/design/guide-rework/pages/tours/plan-year--first.html` and `pages/settings/guide.html`, copy `docs/design/specs/guide-rework-copy.md`.

No new component, class or token: the tour card is the existing card (top line gains ` · first visit`, one more quiet action), the Settings rows are `rd-setting-line` with the app's `rd-segmented`, `rd-field__hint` and `rd-btn--quiet` (as the Starter form).

## Routes and behaviour (implementer checks; the visual sweep is the auditor's)
- `/accounts`, `/plan?tab=year`, `/plan?tab=analytics`, `/today`, `/settings?tab=prefs`: first visit renders the tour card with `tour · <where> · first visit`; the second visit renders none (contract tests, exact `guide_tours_seen` rows and one audit row per create).
- Switch off (`POST /guide/tours/auto`): nothing opens and nothing is marked; the Settings radio reads `off`.
- `don't open tours by themselves` on the card (`POST /guide/tours/off`): switch off, the card closes (empty answer to the outerHTML swap), the page's tour stays marked seen.
- `reset tours` (`POST /guide/tours/reset`): the caller's rows deleted (a second user's row stays), one audit delete row each; the answer swaps the counter row to `tours seen · 0 of N` with `Tours reset. Each one opens again on your next visit.`; the next visit opens again.
- Precedence: a pending welcome (Today) blocks and marks nothing; a running or paused guide blocks; a running step card that shows the page's pins marks that page's tour seen.
- e2e (`tests/e2e/test_guide_first_visit_tours.py`): fresh user, `/accounts` opens, reload does not, switch off then `/plan?tab=year` opens none, reset brings it back; chromium at 1440 and 375.

## Step 3b
- Templates: no arithmetic, `float` or currency in `tours-seen-row.html` or the new block of `preferences-section.html`; the counts come from `PreferencesGuide.tours_seen`, strings from `guide_copy.PREFS_TOURS_*`.
- Failing save: the switch posts with `hx-swap="none"`; a failed post leaves the radio as the user set it (the app's error flash covers non-2xx, as for the Starter form).

## Design deviations
1. The switch is the app's `rd-segmented` on/off pair (as the Starter show/hide), not the board's `role=switch` button: no switch component exists in the app.
2. No readiness predicate is built: the catalogue has none yet, so every page tour opens on the first visit.

## UI review
(filled by the ui-reviewer)
