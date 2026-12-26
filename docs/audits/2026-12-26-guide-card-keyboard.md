# Visual audit: guide card keyboard and screen reader (#763)

Branch `wi/feat/guide-rework/763`, base `origin/feat/guide-rework` (ae8afc19). No visible change: the card looks the same in both themes at 1440, 1024 and 375. What changes is focus, Esc and the announcement. No new design (no new token, component or pattern).

## What changed
- Announcement: the `<aside class="rd-guide-card">` no longer carries `aria-live`. One `role="status"` region `#guide-live` (visually hidden, `fragments/guide/live.html`) sits next to `#guide-root`, outside the swapped node, and holds only the step line and the title, for example `1 of 15 · <chapter>. <title>`. Every card response carries it out of band (`hx-swap-oob`).
- Focus: after a card swap (`next`, `back`, `skip`) and after a step page loads, the card title (`tabindex="-1"`) takes focus when the focus was lost to `<body>` (guide.js). After Enter on `tour this page` (menu at 1440, sheet at 375) the title takes focus when the tour card arrives (help-menu.js sets the pending key). A first-visit tour card does not take focus.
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

## UI review
Pending (the UI reviewer fills this section).
