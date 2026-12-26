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
1. The switch is the app's `rd-segmented` on/off pair (as the Starter show/hide), not the board's `role=switch` button: no switch component exists in the app. Its label and note are plain text and `rd-caption`, as the board.
2. The readiness check is built: a page tour opens when its page has its own data fact and at least half of the points have their `needs` fact. Today, forecast and the Settings pages are always ready, except categories, which needs an own category.

## Signals (frontend-visual-audit, 2026-12-26, ui-reviewer)
Fresh scratch DB (migrations + one login user, welcome pending), app on 127.0.0.1:8784; Playwright chromium, `color_scheme` light and dark. Screenshots under the session scratchpad `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/<width>-<theme>-<state>.png` (viewed; not committed).

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| /today [welcome pending, after later, revisit, reload, after reset] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /accounts [empty, one account] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings?tab=prefs [first visit, switch on/off, after reset] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /plan?tab=forecast [first visit, off focused, after off] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings?tab=fx [switch off] | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| forced 500 on /guide/tours/auto, /off, /reset | 0/0/0/1/0 | 0/0/0/1/0 | 0/0/0/1/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, the same in light and dark. The one console error per forced 500 is the intercepted response itself.

Behaviour seen (every width and theme): welcome pending opens no tour and marks nothing; after `later` Today opens `tour · today · first visit` once, revisit and reload open none; empty /accounts opens none and stays unseen, with one account it opens; the card's `don't open tours by themselves` closes the card and stores `guide_tours_auto=false`, then /settings?tab=fx opens none and the radio reads `off`; `reset tours` swaps in `tours seen · 0 of 22` plus the done line and deletes the rows; switch back on, /today reopens. Readiness on empty facts: Today, forecast and every Settings page except categories (own category, as the run decision on #784 says) are ready.

Step 3b: a forced 500 on the switch, the card's off action and reset each shows the app flash `Something went wrong on our side. Try again.`; the card stays open on a failed off, the counter row stays as it was on a failed reset. Swap targets `#guide-tours-seen` and `#guide-card` match one element before and after. No arithmetic or literals in `tours-seen-row.html` or the new block of `preferences-section.html`.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (check-ui reads no Design-Ref trailer; the brief names `docs/design/guide-rework/` boards tours/plan-year--first and settings/guide plus `docs/design/specs/guide-rework-copy.md`, judged as the handoff layer)
CHECK-UI: PASS (HINT new-template: fragments/guide/tours-seen-row.html, covered by the settings/guide board)
ROUTES: /today[welcome,first,reload,reset], /accounts[empty,data], /settings?tab=prefs[first,on,off,reset], /plan?tab=forecast[first,off], /settings?tab=fx[off], forced-500 x3 x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /accounts[data], /plan?tab=forecast[first] @ 1440 and 375 light/dark: on the first-visit card `don't open tours by themselves` is a quiet button on its own row under the stepper and `got it`; board tours/plan-year--first puts it as an `rd-btn--link` in `g-card__nav` next to `got it`. Not listed under Design deviations (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/1440-light-accounts-with-account.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/375-dark-forecast-peek-open.png; web/guide_view.py page_tour_card actions, fragments/guide/card.html:139-148). Fix: list it with its reason (the card's existing secondary-action row) or match the board.
  - RETURN handoff record: Design deviation 2 ("no readiness predicate is built ... every page tour opens on the first visit") is false at 74884596: `_tour_ready` (web/guide_page.py) and `guide_tours.page_has_data` gate the open, and empty /accounts opens none (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/1440-light-accounts-empty.png). Fix: rewrite or drop deviation 2. Deviation 1 also covers the label style: the switch label is the uppercase `rd-field__label` of the Starter rows, the board's is plain text like `tours seen`; say so in the deviation.
  - Deviation 1 accepted: the `rd-segmented` on/off pair keeps the board's intent (one binary control beside label and note, on by default, applied at once) and matches the Starter `shown/hidden` row on the same page (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/1440-light-prefs-switch-off.png).
SUGGESTIONS:
  - Settings › Guide alignment: the switch hint sits 4px left of its own label and both are inset 16-20px from `tours seen` and the chapter rows (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/1440-light-prefs-after-reset.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/375-dark-prefs-switch-off.png).
  - 375: the collapsed peek cuts the top line to `tour · today · first …` and hides the off action until expanded; the board's phone artboard shows the peek open (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots/375-light-today-after-later.png). The peek leaves Today and Settings scrollable and covers no control for good.
  - After the off action the card just vanishes; a one-line flash naming Settings › Guide as the way back would close the loop.
  - A failed switch post leaves the radio on the unsaved value beside the error flash; reverting it would make the failure plainer.
  - 1440/1024 /accounts: the bottom-left tour card covers the only account's name column (card placement predates this change).
ROUND 2 (50bef360, 1440/375 x light/dark, fresh scratch DB; check-ui PASS; five signals 0 on every state, 1 console error only on each forced 500): both round-1 findings closed. The off action is an underlined `rd-btn--link` beside `got it` (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/1440-light-today-after-later.png), the deviations are rewritten, the off action shows the info toast `Tours won't open by themselves. Turn them back on in Settings › Guide.` (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/1440-dark-forecast-after-off.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/375-light-forecast-after-off.png), and the switch label and note are flush with `tours seen`. Welcome, Today once, empty /accounts, reset and forced-500 flashes behave as in round 1.
  - RETURN handoff /settings?tab=prefs[guide] @ 1440 and 375 light/dark: the note `Each page explains itself the first time you open it.` now runs inline after the label (`page tours on first visit Each page ...` on one line at 1440, wrapped into the label line at 375). Board settings/guide stacks label over caption (`b-setting__text` column), and deviation 1 says "as the board" (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/1440-light-prefs-after-reset.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/375-dark-prefs-after-reset.png; fragments/guide/preferences-section.html:56-58, two inline spans in a plain `div`). Fix: stack them, e.g. the same column wrapper the Starter row uses.
  - Suggestion: at 375 the nav row wraps, so `got it` drops to its own left-aligned line under the link and the pin list gets less room (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a784/shots2/375-light-forecast-peek-open.png). The board's phone card clips `got it` at the right edge instead, so the intent holds; right-aligning the wrapped `got it` would keep it the focal action.
  - Suggestion: the `Tours reset.` done line still sits 16px right of `tours seen` (`rd-field__hint` padding); the toast copy uses a straight `won't` where the card label uses `don’t`.
VERDICT: RETURN
