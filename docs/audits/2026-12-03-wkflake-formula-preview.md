# WKFLAKE frontend audit: formula preview hx-sync (2026-12-03)

Item WKFLAKE (T-PR13), branch `wi/docs/post-v3.3.0-handoff/WKFLAKE`, audited at `de5e82bc`. Change: `hx-sync="closest form:replace"` on `#formula-slot` in `fragments/dialogs/edit-recurring.html` and `pages/entries/new-entry.html`.

Setup: scratch DB (migrated copy of the UR103 demo scratch, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/wk.sqlite`, never `data/budget.sqlite`), uvicorn 127.0.0.1:8766 (item) and, for comparison, 8767 serving `de5e82bc~1` templates (MAIN side, own DB copy). Playwright/Chromium driver `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/wkaudit.py`; screenshots `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/shots_item/<width>_<state>.png` (MAIN: `shots_base`), raw results `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/results_item.json` / `results_base.json`.

Note: the formula editor is percent-of-categories components, not arithmetic ("12+3" does not exist). The valid formula used is "N% of Salary"; invalid is percent "abc".

## Routes

- `/ledger?view=recurring` -> edit-recurring dialog (rule 7, `/recurring/7/edit`) at 1440, 1024, 375.
- `/today` -> new-entry dialog, repeats tab (`/add?when=repeats`, form posts `/recurring`) at 1440, 1024, 375.

## Diagnostics (every state, each width)

| route | width | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| edit-recurring dialog | 1440 | false | 0 | 0 | see below | see below |
| edit-recurring dialog | 1024 | false | 0 | 0 | see below | see below |
| edit-recurring dialog | 375 | false | 0 | 0 | see below | see below |
| new-entry (repeats) | 1440 | false | 0 | 0 | see below | see below |
| new-entry (repeats) | 1024 | false | 0 | 0 | see below | see below |
| new-entry (repeats) | 375 | false | 0 | 0 | see below | see below |

States: open, valid preview, invalid preview, Save invalid, Save valid, type-and-Save at once, preview held at the network then Save (edit only), forced 404/409/500 on Save.

Console/request signals per width (identical at all three widths), item vs MAIN:
- Intentional `Failed to load resource` lines for the 422 previews/saves and the forced 404/409/500: 16 on both.
- Pre-existing, unchanged: 3 `htmx:afterRequest` + `htmx:sendAbort` console pairs on `div#hero-refresh` and 3 matching aborted `/add?...hero=1` requestFailures (hero refresh `queue last` aborted when the dialog closes/re-renders). Same 3 on MAIN.
- Removed by the fix: on MAIN the held-preview + Save run logs `htmx:oobErrorNoTarget` for `.rd-formula__live` and `#field-formula-error` (twice per width, seen by a document listener and in the console); item: 0.
- New on item, 1 per width: in the held-preview + Save run, htmx aborts the in-flight preview when Save submits (`htmx:sendAbort` console error on the `output.rd-formula__result`, 1 requestFailure `/recurring/formula/preview`, ERR_ABORTED). It is the intended replace behaviour but counts as 1 consoleError + 1 requestFailure in the strict signals. Only occurs when Save is clicked while a preview is in flight.

## Step 3b

- Preview updates while typing: yes. Edit: 20% -> 200 `→ next amount 2,835.76 PLN`; new entry 10% -> 200 `→ next amount 1,417.88 PLN`, at all widths.
- Invalid formula: preview answers 422 and the visible error is the result line `▲ coefficient must be a decimal number` (`.rd-formula__result > span.rd-field__error`). `#field-formula-error` stays hidden and empty on a preview: the preview only clears it out of band (`formula-result.html`); it is filled by a save answer. The brief's "error in #field-formula-error" does not match the template contract; no regression.
- Save with invalid formula (edit and new): dialog stays open, one visible error line, DB unchanged (rule 7 bps 3500, rule count unchanged).
- Save with valid formula: edit 25% stored `[2500]`, status 200, dialog closed; new entry 10% -> rule count +1, dialog closed. No target errors.
- Type and immediately Save: edit "30" stored `[3000]`, new entry +1 rule, dialog closed, 0 htmx target errors (listeners for oobErrorNoTarget, targetError, swapError, responseError, sendError).
- Preview held at the network, then Save (edit): item - rule stays `[3000]` and dialog stays open until the preview is released, then stores `[3500]` and closes, no oobErrorNoTarget. MAIN - rule already `[3500]` and dialog closed before release, then `htmx:oobErrorNoTarget` x2 on release (bug reproduced, fixed by the change).
- Failing saves visible: forced 404/409/500 on `POST /recurring/7` and `POST /recurring` each show a visible error line, dialog stays open, no rows created.
- Swap targets: `#modal-root`, `#formula-slot`, `#formula-slot .rd-formula__result`, `#modal-root .rd-dialog__hero` each match exactly 1 element in every open state; duplicate ids 0 after every swap.
- Template logic: the diff adds one attribute per template, no arithmetic, `float`, or literals. Rendered numbers are the preview's service values (`format_money`); new entry preview 1,417.88 equals the later saved rows' 1,417.88 on `/today`.
- HX-Trigger listeners: unchanged by this diff.

## Findings

1. Behavior (minor, triage): Save pressed while a preview is in flight aborts that preview (1 console error `htmx:sendAbort` + 1 aborted request per run). Intended by `:replace`; no user-visible effect. If strict zero is wanted, the e2e/audit allowlist should name it, or use `hx-sync="closest form:drop"`-style alternatives; implementer to decide.
2. Contract note: the brief expected the invalid-preview error in `#field-formula-error`; it is shown in `.rd-formula__result` (by design).

Screenshots viewed: `shots_item/375_E2_invalid.png` (edit dialog, "abc" in the percent field, no overflow) and `shots_item/1440_N3_save_invalid.png` (new-entry, error line `▲ coefficient must be a decimal number` visible under the formula row; capture is mid dialog animation).
