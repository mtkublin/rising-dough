# Visual audit: guide card keyboard and screen reader (#763)

Branch `wi/feat/guide-rework/763`, base `origin/feat/guide-rework` (ae8afc19). No visible change: the card looks the same in both themes at 1440, 1024 and 375. What changes is focus, Esc and the announcement. No new design (no new token, component or pattern).

## What changed
- Announcement: the `<aside class="rd-guide-card">` no longer carries `aria-live`. One `role="status"` region `#guide-live` (visually hidden, `fragments/guide/live.html`) sits next to `#guide-root`, outside the swapped node, and holds only the step line and the title, for example `1 of 15 · <chapter>. <title>`. Every card response carries it out of band (`hx-swap-oob`).
- Focus: after a card swap (`next`, `back`, `skip`) and after a step page loads, the card title (`tabindex="-1"`) takes focus when the focus was lost to `<body>` (guide.js). After Enter on `tour this page` (help-menu.js sets the pending key) focus goes into the card when it arrives: the title at 1440, the peek toggle below 48rem (the phone peek closes and hides the title). The ⋮ sheet's arrows now move through its rows like the desktop menu. A first-visit tour card does not take focus.
- Esc inside the card: a guide step card pauses (posts `/guide/pause`, the resume pill takes focus), an overlay tour card closes like its `close`, a page tour card goes like its `got it`; focus goes to the header menu button. Esc inside an open `<dialog>` is not handled by the card (the dialog keeps its own).
- Card tab position: unchanged (first after the skip link). The rework spec has no tab-position rule: its D9 is the step 7 "how it works" disclosure, so there was nothing to follow.

## Routes and states checked (contract tests and e2e, keyboard only)
- `GET /guide/card` (HX): the aside has no `aria-live`; `#guide-live` has `hx-swap-oob="true"`, `role="status"` and text `{top line}. {title}` (`tests/contract/test_guide_live_region.py`).
- `GET /today` with a running guide: one `#guide-live`, outside `#guide-root`, same text; title `tabindex="-1"`.
- `/accounts` at 1440: ⋮, Enter, `tour this page`, Enter: the title is focused; Esc removes the card, the ⋮ is focused, no guide state written (`tests/e2e/test_guide_keyboard.py`).
- `/settings?tab=categories` at 1440 in a run: the title is focused on load; `skip` then `back` by Enter: the title of the new card is focused and `#guide-live` changed; Esc on the title pauses (status `paused`).

## Step 3b
- No template arithmetic, `float` or currency literal added.
- No failing save involved; the swap and the pause answer are unchanged.
- Console errors and request failures: the e2e fixture fails a test on a CSP violation or a console error; none.

## Design deviations
none

## Diagnostics (skill run, scratch DB, reviewer)
Scratch DB primed with migrations and the e2e login user, server on 127.0.0.1:8763 at ad2945ba. Routes: `/accounts` [first-visit tour], `/settings?tab=categories` [guide step 3] and [after `skip` + `back` by Enter]. Every row in light and dark.

| Route [state] | Width | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /accounts [first-visit tour] | 1440 | false | 0 | 0 | 0 | 0 |
| /accounts [first-visit tour] | 1024 | false | 0 | 0 | 0 | 0 |
| /accounts [first-visit tour] | 375 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [step 3] | 1440 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [step 3] | 1024 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [step 3] | 375 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [after swap] | 1440 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [after swap] | 1024 | false | 0 | 0 | 0 | 0 |
| /settings?tab=categories [after swap] | 375 | false | 0 | 0 | 0 | 0 |

Every `hx-target` id matches one element before and after the swap; one `#guide-live` on every page and after every swap.

Screenshots (viewed: card, focus ring, theme legibility): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/sig-<w>-<theme>-*.png` (full page), keyboard states `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/<w>-<theme>-{firstvisit,A0-menu-open,A-tour-focused,A2-tour,B-tour-esc,C0-step-load,C-skip,C-back,dialog-esc,B0-title-focus,B-step-esc-pill}.png`. Raw: `keyboard.json`, `signals.json` in the same folder.

## Keyboard checks (1440 and 375, light and dark)
| Check | 1440 | 375 |
|---|---|---|
| A: Enter on `tour this page` | `h2#guide-card-title`, `:focus-visible`, 2px ink outline (base `:focus-visible`) | `<body>`: the title takes focus, then the phone peek closes (`data-guide-peek="closed"`) and hides it |
| B: Esc in a page tour card | card removed, focus on the ⋮ (`rd-topbar__help`), ring shown | not reachable (focus is on body after A) |
| B: Esc on a step card title | `/guide/pause`, status `paused`, focus on the resume pill, ring shown | same |
| C: step page load | title focused, ring shown | title focused, ring shown |
| C: `skip`, then `back` (Enter) | title of the new card focused; `#guide-live` `3 of 15 · give it a shape. Your categories` > `4 of 15 · log what happened. Something that happened` > `3 of 15 · give it a shape. You skipped this step.` | same |
| First-visit tour card | focus stays on body; first Tab goes to the skip link | same |
| Esc inside an open dialog (shortcuts) | dialog closes; card stays; status unchanged (`in_progress`) | same |
| `#guide-live` | one node, `role="status"`, outside `#guide-root`, 1x1 px, `position: absolute`, `clip-path: inset(50%)`; no `aria-live` on the aside | same |
| Layout shift across the swaps | CLS 0.00005 (the card's own content) | CLS 0.0004 to 0.0008 |
| ⋮ menu opens with the keyboard | focus on `tour this page`; Down moves | focus on the sheet's close button; Down does nothing |

Dark: the title ring is `rgb(237 237 230)` on the dark card, legible; pins and resume pill legible. Not exercised: Meet Levi's `say hi` (AC C); the overlay tour's Esc.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS (HINT new-template: fragments/guide/live.html, a visually hidden live region with no visible design: not new design)
ROUTES: /accounts[first-visit tour, tour this page, Esc], /settings?tab=categories[step load, skip, back, Esc pause, dialog Esc] x 1440/1024/375 x light/dark (keyboard at 1440 and 375)
FINDINGS:
  - RETURN UX (AC A) /accounts[tour this page from the sheet] @ 375 light and dark: after Enter on `tour this page` `document.activeElement` is `<body>`. guide.js focuses the title, then guide-spotlight.js closes the phone peek and the title is hidden, so focus drops; the fallback to the peek toggle never runs because the title held focus for a moment. Esc then does nothing (focus is outside the card). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/375-light-A2-tour.png, 375-dark-A2-tour.png; src/budget_planner/web/static/rd/js/guide.js:236-241, guide-spotlight.js:159)
  - RETURN UX (issue comment folded in by the owner) /accounts[⋮ sheet open] @ 375 light and dark: the sheet opens with focus on its close button and Down does not enter the rows (Tab does). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/375-light-A0-menu-open.png; src/budget_planner/web/static/rd/js/help-menu.js:47,91)
  - RETURN record: "What changed" says the title takes focus after `tour this page` on the sheet at 375; it does not (see the first finding).
SUGGESTIONS:
  - Esc on a page tour card removes it without the `got it` navigation; it matches what the user sees, but a short check after the rework moves the card is worth it.
  - Add a 375 keyboard e2e for A (the e2e covers 1440 only, which is why the first finding passed).
VERDICT: RETURN
