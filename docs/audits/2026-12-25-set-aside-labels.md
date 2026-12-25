# Visual audit: allocate labels renamed to set aside (#774)

Scratch copy of `data/demo.sqlite` (migrated, password set on the copy), uvicorn on 127.0.0.1:8124, Chromium. Labels only: ids, routes and field names unchanged.

## Routes and diagnostics
| Route | Viewports | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /accounts | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 set aside dialog | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 dialog, failing save | 1440, 1024, 375 | 0 | 0 | 0 | 1 (the 422) | 0 |

## Observed labels
- /accounts: column `SET ASIDE FOR GOALS`; rows `13,800.00 set aside · 3,191.29 free`.
- /goals/2: actions `[ set aside ]`, `release`, `edit`, `archive`; heading `History`; event `+ set aside`.
- Dialog title `set aside · Vacation`, submit `[ set aside ]`. Amount 999999999 shows `▲ Only 85.94 PLN is free in Cash Wallet.` at all three viewports; 375 screenshot viewed.

## Step 3b
No arithmetic in the templates; rendered numbers are the service values. Not verified: dark theme.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (reference: guide-rework wording, docs/design/specs/guide-rework.md D10 "Set aside replaces allocated everywhere", AC 9 "no 'allocated' string remains")
CHECK-UI: PASS
ROUTES: /accounts[over notice: Cash Wallet 500.00 set aside on 85.94], /plan?tab=goals[list, over status, empty goal, card menu open], /goals/2[detail, history row menu, set aside dialog, failing save 422, success toast, edit dialog, edit save toast, delete toast], /goals/4[over], /goals/7[empty history, long name] x 1440/1024/375 x light/dark
Scratch copy of data/demo.sqlite (migrated, password set on the copy, one allocation and one goal added), uvicorn 127.0.0.1:8036, Playwright Chromium color_scheme light/dark. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/ and /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots2/ (<state>__<width>__<theme>.png).
Diagnostics, all 96 captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0; consoleErrors 0 except 1 on each failing-save capture (the intended 422). The failing save shows "▲ Only 3,685.81 PLN is free in Checking." under the amount at every width and theme; the dialog stays open.
No visible "allocat" in page text, aria-label, title or placeholder on any page or dialog capture. "set aside" is 9 characters like "allocated", so the column, row and button widths are unchanged; no truncation from the rename.
FINDINGS:
  - RETURN base-ui/copy /goals/2[set aside success toast] @ 1440/1024/375 light+dark: toast reads "Allocated 1.00 PLN to Vacation from Checking" (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots2/goal2-setaside-toast__1440__light.png, src/budget_planner/web/goal_forms.py:490)
  - RETURN base-ui/copy /goals/2[edit save toast] @ 1440/1024/375 light+dark: toast reads "Allocation saved" (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots2/goal2-edit-toast__1440__light.png, src/budget_planner/web/goal_allocation_edit.py:178)
  - RETURN base-ui/copy /goals/2[history row delete toast] @ 1440/1024/375 light+dark: toast reads "Allocation deleted · +1.00 PLN, Checking." (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots2/goal2-delete-toast__375__dark.png, src/budget_planner/web/goal_forms.py:506)
SUGGESTIONS:
  - Service errors "A net-worth goal cannot hold allocations" / "An archived goal cannot hold allocations" (src/budget_planner/services/goal_allocations.py:43,45) still say allocations; not reached in the UI here, rename with the toasts for consistency.
  - Edit dialog title "edit set aside · Vacation" reads like an instruction; consider "edit · set aside · Vacation" or "edit money set aside · Vacation" (src/budget_planner/web/goal_allocation_edit.py:77).
  - /accounts over notice: "Cash Wallet has 414.06 PLN more set aside than it holds." is now followed by "Goals hold more than the account has." (pages/accounts/index.html:48), which repeats it; the muted line could say what to do instead.
  - /plan?tab=goals status of an over goal now wraps to 2 lines at 1440 and 3 at 1024 ("Cash Wallet has 414.06 more set aside than it holds · release or top up"); acceptable, other rows wrap at 1024 too.
  - Pre-existing, not from this change: /accounts @ 1024 the SET ASIDE FOR GOALS cell clips ("3,191.2") and the reconcile and row-menu columns are cut off (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/shots/accounts__1024__dark.png); follow-up for the accounts table at tablet width.
  - The multi-account over text ("N accounts have more set aside than they hold") was not rendered (one over account seeded); unit-tested only.
VERDICT: RETURN
