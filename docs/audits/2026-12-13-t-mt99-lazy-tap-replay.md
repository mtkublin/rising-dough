# Visual audit: lazy.js holds and replays a first tap on an unwired picker or formula control (T-MT99, #727)

Skill frontend-visual-audit at c7d493e7. Scratch DB only (migrated, login user, accounts, categories; never data/budget.sqlite), one uvicorn, Chromium via Playwright, under the heavy lock. Change: JS only (combobox.js, formula.js set data-ready; lazy.js holds a click/Enter/Space on an unwired [data-js=combobox|formula] control, loads the module, replays the tap once, swallows the Space keyup of a held tap). No template or CSS change.

Routes: /today (new-entry dialog: category picker; repeats tab, formula amount, + add component).

## Tap replay (combobox.js delayed 1.5 s via page.route, 1440, click right after the dialog opens)
- a. Branch code, mouse click on the picker: data-ready count 0 at the click; query combobox opened 1.68 s later (after the module arrived), focused, still visible 1500 ms later, exactly 1 query element, aria-expanded=true (a double toggle would have closed it), no console errors. PASS.
- b. Same run with the two holdTap capture listeners in lazy.js commented out (uncommitted, restored with git checkout; git status clean afterwards): the query combobox was not open within 5 s while the module was requested and wired (data-ready=1 after). Tap lost, so the held-tap code is what fixes it. PASS (negative control).
- c. Keyboard: unwired picker focused, Space pressed: query opened after 1.80 s, focused, still open 1500 ms later, exactly 1 query element, aria-expanded=true (Space keyup did not toggle it back). PASS.

## Sweep (five signals: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures)
| Route / state | 1440 light | 1440 dark | 1024 light | 1024 dark | 375 light | 375 dark |
|---|---|---|---|---|---|---|
| /today new-entry dialog, category picker opened | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today repeats tab, formula, + add component (component row added in every run) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

## Step 3b
- Templates and CSS: none touched, so template arithmetic/float, money formatting and rendered-number checks are n/a (no money rendered by this change); no HX-Trigger or hx-target added or changed.
- Failing saves: no form or request change; n/a.
- IDs: no duplicate ids after the swap that opens the picker or adds a formula component (duplicateIds 0 in all 12 captures).

## Findings
None.

Screenshots (viewed 375 dark formula; all captures checked by the diagnostics): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT99/out2/ (<width>-<theme>-<dialog|formula>.png), proof shots /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/T-MT99/out/proof-a.png and proof-b.png.
