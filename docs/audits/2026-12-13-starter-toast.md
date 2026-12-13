# Visual audit: starter milestone toasts (T-GS18c, #299)

Skill frontend-visual-audit at 2f18dc36. Scratch copy of demo.sqlite (migrated, login user set), uvicorn on a free port per run, Chromium via Playwright, run under the heavy lock. 8 runs, each on a fresh DB copy: 1440, 1024, 375 x light, dark, plus two reduced-motion runs (1440 light, 375 dark).

Routes: `/accounts` (first reconciliation, drawer link, second reconciliation, forced failures) and `/today` (check-in). Fixture note: a full page only reads the starter (D-BADGE); the launch (silent, retroactive stamps) happens on the first badge sync, so each run first does `GET /starter/badge` with `HX-Request`, then loads `/accounts`. A user whose very first starter event is the reconcile itself gets it stamped retroactive at launch and no toast (S1.6, by design; observed on the first attempt of this audit).

States per run: /accounts loaded (no toast), reconcile dialog open, first reconcile (toast), click "milestones", Escape, second reconcile after a reload (no toast), forced 404/409/500 on the reconcile POST, /today, /today after a check-in.

| Route | 1440 | 1024 | 375 |
|-------|------|------|-----|
| /accounts, 6 states | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today, 2 states | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark and in both reduced-motion runs (65 diagnostic snapshots, all clean). Duplicate ids were measured after the toast, after the drawer swap and after the check-in. Exception: the forced 404/409/500 answers each log one Chrome "Failed to load resource" console line (3 per run), excluded as provoked.

Step 3b (122 checks, 0 failed):
- Toast: after the first reconcile exactly one `.rd-toast` (role status) in `#toast-root` with "Balanced. First reconciliation, Levi's fed." and one action link "milestones", `href="/starter"`. `#toast-root` and `#modal-root` each match exactly 1 element before and after the swap.
- Clicking "milestones" opens the starter drawer as a `dialog[open]` in `#modal-root`, the URL stays `/accounts` (no full-page navigation), the toast is removed; Escape closes the drawer.
- Second reconcile (after a reload): no toast after 1.8 s (badge refetch answered); DB has `first_reconciliation` announced exactly once. Launch on first look: no toast.
- /today check-in: "today's covered" appears, no toast, the header badge keeps `data-fed` (state bubbly).
- Failing saves are visible: a forced 404, 409 and 500 on `POST /accounts/1/reconcile` each show the in-dialog alert ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side...") and leave the dialog open (not left looking saved).
- No `float`, `/ 100`, `* 100` or `{% set %}` in the lines this item adds to templates (`git diff 860a98f2..HEAD -- templates`, rg); no money is printed by the toast or the drawer. The toast text and link come from the `HX-Trigger` payload built in `web/starter_view.py`; the page text equals that payload.
- HX-Trigger: `toast` (emitter `badge_response`) has the listener in `app-toast.js`; `starter-changed` (emitted by the reconcile `saved_response`) has the badge refetch listener. No new events.
- Money formatting by currency (item 4) does not apply: no amounts in the touched templates.

Motion:
- Normal motion: the toast entry is `rd-pop-in`, keyframes `translateY(-4px)` to `none` with opacity 0 to 1 (measured with `getAnimations()` on the live element at all viewports).
- Reduced motion: the global `prefers-reduced-motion` rule shortens every animation to 1 ms; the toast therefore appears without visible motion (at 1440 the animation had already finished when sampled; at 375 the 1 ms keyframes were still listed). The brief asks for fade only; observed is an instant appearance, which satisfies "no translate" but is not a visible fade.

Stylesheet transfer on /today (Lighthouse budget 51200 bytes, `tests/perf/lighthouserc.json`), gzip level 6 of the three stylesheets the page loads: app.bundle.css 198181 raw / 37297, overrides.css 9297 / 3553, starter-motion.css 10867 / 2363, total 43213. At gzip level 9 the total is 42597 (the brief's 42645 came from another compressor). Unchanged by T-GS18c: identical at 0c745fd1 (T-GS18b) and HEAD; 77 bytes above main's 860a98f2 (43136), from T-GS18 and T-GS18b. 7987 bytes under the budget. The drawer sheet is prefetched, not part of the page load.

## Design deviations
1. The shared `.rd-toast` entry animates from `translateY(-4px)` (design-system `--offset-enter-sm`) while MOTION-SPEC says 8px. Kept by orchestrator decision; global toast motion is out of scope for this item.
2. The handoff mockup (`today--milestone-toast.html`, `.rd-gtoast--milestone`) draws the Levi badge art before the text; the app uses the shared `.rd-toast` with the text and the "milestones" action only. Same words and link. Triage in the UI review.
3. The brief names `pages/today/milestone-toast.html`; only `today--milestone-toast.html` exists in the handoff.

Findings:
- No layout, overflow, duplicate-id, console, request or failing-save findings.
- Reduced motion is an instant appearance, not a fade (see Motion); informational, follows the global rule.
- At 375 the toast text wraps to three lines and the "milestones" action stays on one line inside the pill; it sits above the tab bar.

Screenshots (viewed: 1440-light-3-toast.png, 1024-dark-4-drawer.png, 375-dark-3-toast.png, 375-light-4-drawer.png): scratchpad `T-GS18c/out`, named `<width>-<theme>[-reduced]-<n>-<state>.png`, 8 runs. The toast is a dark pill (light theme) and a light pill (dark theme) with the action in a contrasting pill; the drawer is a right-hand sheet at 1024 and a full-width sheet at 375, both themes legible.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/today/milestone-toast.html,docs/design/goals-starter/pages/today/today--milestone-toast.html
CHECK-UI: PASS (base origin/wi/feat/starter/T-GS18b; colours, lengths, tokens; no HINT lines)
ROUTES: /accounts[first reconcile -> toast], /accounts[toast action focused], /accounts[milestones -> drawer dialog], /accounts[drawer closed] x 1440/1024/375 x light/dark; handoff today--milestone-toast at the same widths and themes; toast auto-dismiss timing at 1440 light
Scope: what this branch adds over T-GS18b (the toast's "milestones" action, `action_target` in `web/htmx.py`, the htmx click handler in `app-toast.js`). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uireview/out/<width>-<theme>-{toast-viewport,toast-clip,toast-focus,drawer}.png`, `handoff-<width>-<theme>-{viewport,toast-clip}.png`.
Observed: one toast "Balanced. First reconciliation, Levi's fed." with the action "milestones" in every run. Light theme: ink pill, white action. Dark theme: light pill, dark action. Both legible. At 1440/1024 it sits bottom-left at 487x48. At 375 it is 343x72 and ends 16 px above the tab bar (y 652-724, tab bar from 740), with the text on 3 lines and the action on one line. The action is 110x36 at every width. Tab reaches the action (focus ring 2 px solid in the contrasting colour). Enter or click opens the starter drawer as a dialog in #modal-root: the URL stays /accounts, focus goes to the drawer's close button and the toast is removed. Escape closes the drawer. The toast leaves after 7.9 s and pauses on hover or focus (toast.js). No console errors.
Handoff comparison: same copy (COPY-DECK Milestones "Balanced"), same action label and destination (the drawer), and the same flow (the toast's link opens the drawer). Differences:
  1. Entry offset 4 px (design-system `--offset-enter-sm`) instead of MOTION-SPEC's 8 px: listed, an orchestrator decision, intent kept. Accepted.
  2. No Levi badge art in the pill, and a filled action instead of an outlined one (the base `rd-toast`). Listed for the art. Accepted as a deviation: what the user sees first (the milestone line), what they can do (open milestones) and the flow are unchanged. Levi stays visible in the header badge, which this change refreshes at the same moment. Adding an icon slot would mean changing the shared design-system `rd-toast` component, and every app toast uses it. That needs a design-system proposal through /designer, not an in-branch restyle. The filled versus outlined action is the base toast's look, the same as on every other toast; the handoff README deviation 6 names the base filled-action toast.
  3. Placement bottom-left (base `rd-toast-root`) versus centred in the mockup: this is the base toast region, not changed here, and consistent with the app's other toasts.
  4. Reduced motion: the toast appears at once (the global 1 ms rule) instead of fading. It meets "no translate", and the global reduced-motion policy owns it. Accepted.
FINDINGS:
  - none
SUGGESTIONS:
  - The toast is the last item in tab order: 26 Tabs at 1440, 21 at 375 from the top of /accounts. It pauses on focus, but a keyboard user rarely reaches it within 8 s. Acceptable because the header badge opens the same drawer. A shared-toast follow-up could offer a skip shortcut or announce the shortcut.
  - After the drawer closes, focus falls to `main` because the toast that opened it is gone. A follow-up could return focus to the header badge, which is the same destination (`app-toast.js` click handler).
  - The toast action is 36 px tall at 375, under 44 px. This is the base `rd-toast__action` size, the same on every toast, so it belongs in a design-system follow-up and not in this branch.
  - A design-system follow-up via /designer: an optional leading icon or art slot on `rd-toast`, so milestone toasts can carry the Levi badge as drawn (handoff `.rd-gtoast--milestone`).
VERDICT: PASS
