# UR103 frontend audit: Can-I-afford input (2026-12-03)

Item UR103 (T-UR103), branch `wi/docs/post-v3.3.0-handoff/UR103` at `dd3def43`. Scratch DB: migrated copy of `data/demo.sqlite` at `/tmp/ur103-audit.sqlite` (never `data/budget.sqlite`), uvicorn on 127.0.0.1:8765, logged in through the password form. Driver: `/tmp/ur103-scripts/run.py` (Playwright, Chromium); screenshots `/tmp/ur103-shots/<width>_<n>_<state>.png`, raw results `/tmp/ur103-shots/results.json`.

Changed: `routers/today.py` (afford), `today_data.py` (afford_panel), `fragments/today/afford-result.html`, new `fragments/today/afford-input.html` (also sent out of band on every afford response), `pages/today/index.html`.

## Routes and states

`/today` at 1440, 1024, 375. States: (1) valid "20" -> 200, result renders; (2) "abc" (set by script, since `amount-input.js` blocks letters on typing) -> 422, value kept, one `#afford-error`, `aria-invalid="true"`, `aria-describedby="afford-error"`; (3) empty submit -> 422 with error; (4) `/today?amount=abc` full page -> exactly one `#afford-error`, value `abc` kept; (5) fast typing with a 400 ms slowed endpoint ("123456789", 120 ms/key); (6) type "1234", pause past the debounce, type "5678"; (7) caret edit; (8) forced 404/409/500 on `/today/afford`.

## Diagnostics (all states per width)

| route | width | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /today | 1440 | false | 0 | 0 | 0 | 0 |
| /today | 1024 | false | 0 | 0 | 0 | 0 |
| /today | 375 | false | 1 (`pre.rd-hero__loaf`, hero ASCII art, present in the initial load before any afford action; not in changed files) | 0 | 0 | 0 |

consoleErrors excludes the browser's "Failed to load resource" lines for the intentional 422 (and forced 404/409/500) responses. Single `#afford-field` and `#afford-result` after every swap. Layout: error state keeps the form height equal to the initial state at 1440/1024 (65 px) and at 375 (error 125 vs valid 125); the 1024 valid result wraps to a second line (65 -> 97 px), a result, not the error.

## Step 3b

- Failing save visible: yes. 422 shows `▲ Enter an amount, like 250.00` next to the input; forced 404/409/500 each show one `rd-flash--error` flash.
- Template logic: `rg` over the diff of the touched templates finds no arithmetic, `float`, `/ 100`, `* 100` or `set` blocks.
- Rendered number equals service value: "20" renders `per day becomes −19.38 · 20.00 over`, produced by `today_service.afford` through `afford_panel`; templates only print view-model strings.
- Swap targets: `#afford-result` and `#afford-field` each match exactly one element before and after.

## Findings

1. Behavior, blocking: after an afford response the OOB-swapped field is re-focused by htmx and `amount-input.js` (`focusin` -> `input.select()`) selects the whole value (`selectionStart/End = 0..len` after every response). Typing "1234", pausing past the 250 ms debounce, then typing "5678" leaves `5678` (expected `12345678`); the earlier digits are lost. Seen at 1440, 1024 and 375. Focus itself is kept (`activeElement = #afford`). Fast continuous typing with a slow endpoint ("123456789") ended correct at all widths. Before this change the field was not swapped, so this is a regression. Fix direction: do not swap the field when the answer is 200 (only on 422), or preserve selection/skip the select-on-focus for an htmx refocus.
2. Note (not blocking, environment): right after page load under heavy machine load the first keystroke can be replaced by the select-on-focus (typed "20" gave "0"); not reproduced with a 300 ms wait after focus.

Overflowing element at 375 (`pre.rd-hero__loaf`) was not checked on `<MAIN>`; no horizontal scroll results and it is outside this change.

Screenshots viewed: `/tmp/ur103-shots/375_2_invalid.png` (error visible under the field, "abc" kept and selected, no overlap), plus the 1440/1024/375 valid, empty and full-page captures' diagnostics.

## Re-audit after fix (item branch at `b405cb10`)

Fix under test: only a 422 sends the field out of band (with `data-keep-caret`, so `amount-input.js` skips select-all and puts the caret at the end); a 200 sends no field; an `htmx:afterRequest` handler in `amount-input.js` clears `aria-invalid`, `aria-describedby` and `data-keep-caret` on 200. Same scratch DB `/tmp/ur103-audit.sqlite`, uvicorn on 127.0.0.1:8765, Playwright driver `/tmp/ur103-scripts/run2.py`, screenshots and raw results in `/tmp/ur103-shots2/` (`<width>_<n>_<state>.png`, `results.json`). Route `/today` at 1440, 1024, 375.

| check | 1440 | 1024 | 375 |
|---|---|---|---|
| (1) "1234", pause 1.2 s, "5678" | value `12345678`, focus on `#afford`, caret 8/8, result `12,345,678.00 over` | same | same |
| (2) "123456789" at 120 ms/key, endpoint slowed 400 ms | `123456789`, focus kept, result renders | same | same |
| (3) "abc" set by JS + input event | 422, value `abc` kept, one visible `#afford-error` ("Enter an amount, like 250.00"), `aria-invalid=true`, `aria-describedby=afford-error`, caret 3/3, `data-keep-caret` present; next keystroke "1" gives `abc1` (appends) | same | same |
| (4) then valid "20" | 200, error removed, `aria-invalid` and `aria-describedby` cleared, `data-keep-caret` gone, input kept `20` (not replaced), result `per day becomes −19.38 · 20.00 over` | same | same |
| (5) empty submit (Enter) | 422, one visible `#afford-error`, `aria-invalid=true` | same | same |
| (6) `/today?amount=abc` full page | one `#afford-error`, value `abc` kept, `aria-invalid=true` | same | same |

Regression from the first audit (finding 1, lost keystrokes after a pause) is fixed at all three widths.

### Diagnostics (all states per width)

| route | width | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /today | 1440 | false | 0 | 0 | 0 | 0 |
| /today | 1024 | false | 0 | 0 | 0 | 0 |
| /today | 375 | false | 1 (`pre.rd-hero__loaf`, known pre-existing hero ASCII art, present on initial load, no horizontal scroll; not blocking) | 0 | 0 | 0 |

consoleErrors excludes the browser's "Failed to load resource ... 422" lines for the intentional 422 responses (5 per width, all of that single message). `#afford-field` and `#afford-result` match exactly one element in every state.

### Step 3b

ok. Failing save (422) is visible next to the input; the forced 404/409/500 flash check and the template-logic `rg` from the first audit are unchanged by this fix (no template change in the fix besides `data-keep-caret` on the OOB field). Rendered number `−19.38 · 20.00 over` equals the service value from the first audit.

Screenshots viewed: `/tmp/ur103-shots2/375_3_invalid.png` (error visible under the kept "abc", no overlap).

Result: CLEAN.
