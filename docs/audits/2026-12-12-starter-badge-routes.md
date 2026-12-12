# Visual audit: starter badge and drawer fragments (T-GS15b, #293)

Skill frontend-visual-audit at 1115e2ab, fresh migrated scratch DB per run (login user seeded, never `data/budget.sqlite`), dev server, Chromium, light and dark. Not wired into the header yet (T-GS18) and badge-btn / drawer CSS not ported (T-GS18/T-GS18b): unstyled is expected. The badge is mounted into `/today` (`htmx.ajax GET /starter/badge` into a div) and the drawer is opened by clicking it.

Routes: `GET /starter/badge` (-> `#starter-badge`, refetch on `starter-changed`, OOB toasts into `#toast-root`, 204 hidden), `GET /starter` (-> `#modal-root`, 404 hidden, sends `starter-changed`).

States per viewport and theme: sleepy fresh (fed, no toast), milestone toast (first account), second fetch (no toast), rising + fed (reached goal), drawer open, focus trap, Esc, close button, 500 on the drawer, hidden (204 / 404).

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | before c115c1cb: FINDINGS (2); at c115c1cb: finding 2 fixed, finding 1 partly fixed, toast never dismisses (see UI review) | same as light |

Diagnostics (24 captures: sleepy, rising, drawer open, hidden x 6 runs): horizontalScroll=false, overflowingElements=0, duplicateIds=0 in all 24. consoleErrors: 3 per run, all "Failed to load resource" for the 500 and two 404 I forced; none else. requestFailures=0.

## Findings (blocking)

Re-verified by the UI review at c115c1cb, 1440/1024/375 x light/dark (6 runs, one fresh user each, no workaround).

1. Toast. Fixed in part: the wrapper now lands a `.rd-toast` card with `role="status"` and `data-js="toast"` in `#toast-root` (`aria-live="polite"`), pill card in both themes, no bare span. Still open: the toast is never armed (`data-ready` unset) and is still there after 15 s; toast.js `init(e.target)` runs `querySelectorAll` on the inserted `.rd-toast`, which never matches the root. Base toasts (HX-Trigger `toast`, app-toast.js calls `RD.toast.arm`) dismiss after 8 s on the same page.
2. Drawer. Fixed: `dialog_response` wraps the dialog; it opens from the badge (Enter) into `#modal-root` with no workaround, focus on Close inside it, Tab and Shift+Tab stay inside, Esc and Close close it and focus returns to `#starter-badge`.

## Step 3b

- Swap targets: `#starter-badge-slot`, `#starter-badge`, `#modal-root`, `#toast-root` each match exactly 1 element after every swap; duplicate ids 0.
- Rendered = service: badge `aria-label` "Levi is rising. Open starter" equals `starter.view` name and state; drawer name Levi, state rising, feed rows 5, done milestones 3 of 14 equal `starter.drawer` on the same DB. No money on these fragments.
- Toast once: first badge fetch after the account lands carries it (text "Jar on the counter. First account, Levi's fed."), second fetch has 0 `rd-toast`; fresh launch has none (retroactive).
- Drawer opening clears `data-fed` (badge refetched through `starter-changed`).
- Behaviour with the workaround: focus lands inside the dialog, Tab and Shift+Tab stay inside, Esc and the close button close it and focus returns to `#starter-badge`.
- Failing paths visible: a forced 500 on `GET /starter` shows the flash "Something went wrong on our side. Try again."; hidden: badge 204 and drawer 404, the 404 flash "Starter not found" is shown.
- Note: after hide, the 204 refetch leaves the already rendered badge in place until reload (no swap on 204); decide in T-GS18 whether the settings change should remove it.
- Templates: no `float`, `/ 100`, `* 100`, `set` or literals in `badge.html` and `drawer.html`. `starter-changed` is emitted by the drawer, the check-in mutations and listened to by the badge slot and the check-in control.
- Screenshots viewed (scratchpad `shots/{1440,1024,375}-{light,dark}-{sleepy,toast,rising,drawer-not-open,drawer,hidden}.png`): badge fits at 375 in both themes, drawer content (hero, feeds, setup, milestones) present; unstyled, it overlays the page at 375 (CSS pending T-GS18b); badge itself no overflow.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/starter/drawer.html,docs/design/specs/goals-starter.md
CHECK-UI: PASS (HINT new-template badge.html, drawer.html: covered by the goals-starter handoff)
ROUTES: /starter/badge[sleepy, milestone toast, second fetch, fed, hidden 204], /starter[open, Tab trap, Esc, close, 500, hidden 404] mounted in /today x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN base-ui /starter/badge[milestone toast] @ 1440/1024/375 light+dark: the toast never auto-dismisses; `data-ready` unset, still shown after 15 s, stays over the drawer and stacks; base toasts dismiss after 8 s (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uir-gs15b/shots/1440-light-toast.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/04200268-02fc-4d6a-96c0-998213d3c976/scratchpad/uir-gs15b/shots/375-dark-hidden.png; src/budget_planner/web/templates/fragments/starter/badge.html:24, src/budget_planner/web/static/rd/js/toast.js:33,44). Fix: send it the base way (HX-Trigger `toast`, app-toast.js arms it) or arm it after the oob swap.
SUGGESTIONS:
  - After hiding the starter the 204 refetch leaves the old badge in place until reload (T-GS18).
  - The badge `href="/starter"` without JS opens the bare fragment; a full-page fallback could come with T-GS18.
  - Drawer shell, badge-btn CSS and named feed copy: T-GS18 / T-GS18b, as scoped.
VERDICT: RETURN
