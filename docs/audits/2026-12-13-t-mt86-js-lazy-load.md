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
ROUTES: /today[feedback via menu; new-entry picker; repeats formula], /settings/feedback[feedback via page link] x 1440/375 x light/dark, whole page under Slow 3G (CDP 2000 ms, 50 kB/s): warm (opened 8 s after load) and race (opened at load)
FINDINGS:
  - Closed (360bbad4): the RETURN of the first pass (picker and formula dead for about 2 s after the dialog appeared). Race: the dialog takes 3.1 to 3.4 s, combobox.js and formula.js are ready by then, the first tap opens the picker, "+ add component" goes 1 to 2, "pick categories" expands. Warm: the same with every module loaded before the tap. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out3/375-light-entry-race-firsttap.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out3/375-dark-entry-race-formula.png)
  - First paint: no lazy module starts before the load event (all start within 2 ms after it), at every width and theme.
  - Feedback: title focused 100 ms after open on every opener (settings link included, URL keeps no #feedback); in race the send button shows aria-disabled and aria-busy (the button's disabled style) until feedback.js is ready (about 3.4 s); empty send shows both errors; no native post, no console errors, no failed requests. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out2/1440-light-fb-settings-race-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/mt86-uir/out2/375-dark-fb-settings-race-send.png)
SUGGESTIONS:
  - Tab from [ send ] leaves the modal for the page (native dialog behaviour, unchanged).
VERDICT: PASS

History: first pass at 3ae818d3 recorded RETURN (base-ui, /today new-entry on Slow 3G: combobox.js and formula.js fetched only after the swap, first tap lost for 1.9 to 2.4 s; lazy.js:31) with suggestions on the settings-link focus and a silent send while loading; all three addressed in 360bbad4.
