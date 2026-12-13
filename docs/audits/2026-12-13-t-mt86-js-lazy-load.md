# Visual audit: lazy JS modules (T-MT86, #697)

Skill frontend-visual-audit at b79dba0c (includes the implementer's "feedback dialog survives a failed module load" fix). Scratch copy of demo.sqlite (migrated, login user), uvicorn, Chromium via Playwright, run under the heavy lock (plan orch-feat-starter-followups). Light and dark, 1440, 1024 and 375: 66 captured states, every one 0/0/0/0/0.

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures.

| Route and state | 1440 | 1024 | 375 |
|-----------------|------|------|-----|
| /today first paint | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today feedback dialog via menu, empty submit (validation error) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today feedback dialog via f key, empty submit | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today new-entry dialog (htmx), category combobox open, amount, repeats tab with formula (add component) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /add?when=happened (combobox at first paint) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger, /settings, /settings/security | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Network (script requests recorded per page, every width and theme):
- /today, /ledger, /settings, /settings/security at first paint: lazy.js only; feedback.js, feedback-snapshot.js, combobox.js, formula.js are not requested.
- Feedback opened by the menu row and by the f key: feedback.js loads on that open, the title is focused (fb-title), an empty send shows "Add a short title." and the details error, the URL stays /today (no native POST).
- Opening the new-entry dialog by htmx swap (at 375 the topbar button is hidden, the same GET is issued with htmx.ajax): combobox.js loads; opening the repeats tab and choosing the formula source loads formula.js; "+ add component" goes from 1 to 2 components. The picker opens, lists 22 options, Enter picks (button shows "Bank Fees #18").
- /add?when=happened (combobox in the first-paint DOM): combobox.js loads with lazy.js, formula.js does not.
- /settings/security: passkeys.js still loaded (1 script tag), passkey controls present.

Step 3b:
- Swap targets: #modal-root matches exactly one element before and after the swap; no duplicate ids after the swap or after the dialogs open (0 at every state).
- Failing save: the feedback dialog's invalid submit shows a visible error in every width and theme (12 of 12, menu and f key); nothing is posted. Forced 404/409/500 on the feedback POST not forced: this item changes no server response.
- Template diff against the merge base (rg): no float, / 100, * 100 or {% set %}. No money is printed by touched templates; the /today figures are unchanged. Money by currency and service-number equality do not apply (no amounts touched).
- HX-Trigger: none added.

Observations (not findings): typing 12+3 in the amount field leaves it empty (the field accepts numbers only; the formula amount is the percent-component group), unchanged by this item.

Screenshots viewed (scratch): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86/out/375-dark-today-feedback-error.png (dialog, both validation errors, no overflow), /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86/out/1440-light-today-formula.png (captured during the dialog fade-in, hence translucent; the components and add button render in place).

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[feedback via menu, via f key; empty send], /settings/feedback[feedback via page link; empty send], /today[new-entry dialog: category picker, repeats tab formula] x 1440/375 x light/dark, each also under Slow 3G (CDP: 2000 ms latency, 50 kB/s) after first paint. 1024 covered by the audit above.
FINDINGS:
  - RETURN base-ui /today[new-entry dialog, Slow 3G] @ 1440 and 375, light and dark: the dialog renders complete, but combobox.js is only requested once it is in the DOM, so for about 1.9 to 2.4 s the "search all 22 categories" button ignores taps (aria-expanded stays false, no panel) and the tap is not replayed when the module arrives; a second tap works. The same holds for the repeats tab formula: "+ add component" and "pick categories" do nothing for about 2 s after the formula source is shown (1 component before and after the tap; 2 after the module loads). On the base ref both modules load with the page, so the dialog works as soon as it appears. Unthrottled, both are wired by the time the dialog shows (no flash). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out/375-light-entry-slow-firstclick.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out/1440-dark-entry-slow-firstclick.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out/375-dark-entry-slow-formula.png; src/budget_planner/web/static/rd/js/lazy.js:31). Fix options: start the import when the request that brings the picker starts (htmx:beforeRequest) or at idle after first paint, or replay or hold the first activation until the module is wired.
  - Feedback dialog (menu, f key, settings link), unthrottled, at every width and theme: title focused from the first frame, empty send shows "Add a short title." and "Tell us what happened.", URL unchanged (no native post), no console errors or failed requests. Under Slow 3G the dialog opens at once, fully styled; no finding.
SUGGESTIONS:
  - /settings/feedback link under Slow 3G: the link is href="#feedback", so the fragment navigation puts focus on the dialog element, not the title, until feedback.js loads and moves it (title then focused). Unthrottled the title is focused at once. Calling preventDefault in the help-menu handler, or href to a non-fragment, would keep the focus on the title from the first frame. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out/375-dark-fb-settings-slow-sendduring.png)
  - Feedback [ send ] pressed while feedback.js is still loading (Slow 3G) does nothing, with no message (lazy.js hold). Only reachable in the first seconds, before a title is typed; a pending state on the button would make it visible.
  - Tab from [ send ] leaves the modal to the page (native dialog behaviour, unchanged by this item).
VERDICT: RETURN
