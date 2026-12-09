# Frontend audit: Ledger > Upcoming "paid by existing..." picker, link and unlink (T-LU19, issue #495)

Date 2026-12-09. Branch wi/ledger-upcoming-ui/T-LU19 (sweep at e382e3d1). Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a freshly migrated and seeded scratch DB, never data/budget.sqlite). Seed: planned items (overdue Annual insurance 412.00, Tax refund, Gym, promoted Dentist, JPY "Tokyo rent" 80,000, EUR "Hosting" 19.99), recurring rules (Salary, Flat with override, skipped Streaming, promoted Cloud storage, formula Income tax), candidate transactions (Allianz transfer 412.00 same amount, Insurance co. instalment 410.00, Gym card, Zakupy, Employer payout 8,000.00, Year bonus, Urzad skarbowy, Landlord JPY 79,000, Hetzner EUR 20.50). Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/shots/<light|dark>-<1440|1024|375>-<state>.png` (states: list, picker-default, picker-search, picker-empty, picker-recurring, picker-picked, linked-toast, linked, linked-menu, unlinked-toast), `C-<theme>-<w>-*.png` (picker-error, link-500, unlink-500, salary-linked, picker-jpy, picker-eur, jpy-linked, eur-linked), `P-*.png` (link button dim, empty-state click). Scripts: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/audit.py`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/probe.py`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/seed.py`; raw results `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/out.json`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19aud/probe.json`.

## Routes and states (each x 1440 / 1024 / 375, light and dark)

/ledger?view=upcoming: list; row menu > "paid by existing..." on an unpromoted planned row (Annual insurance, overdue) and an unpromoted recurring row (Salary); picker default, search narrowing ("insur"), empty ("zzzz"), candidate picked; link; linked row with unlink menu; unlink; toasts. Extra at 1440 light, 375 light and 1440 dark: refused candidate (422 in the dialog), forced 404/409/500 on link and on unlink, unlink toast undo, link toast undo (1440 light), recurring link and unlink (Salary), JPY and EUR pickers and links (1440 light). 60 captures.

## Diagnostics

| Sweep | Rows (route x viewport x theme x state) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| list, picker default/search/empty/recurring, linked, linked menu, unlinked, at 1440 / 1024 / 375 x light / dark | 48 | false x 48 | 0 | 0 | 0 | 0 |
| picker error, forced 404/409/500, JPY/EUR pickers, salary link, end state (1440 light, 375 light, 1440 dark) | 12 | false x 12 | 0 | 0 | see note | 0 (1 aborted request, see note) |

Note: the only console entries in the second sweep are the browser's "Failed to load resource" lines for the responses I forced (one real 422 from the stale candidate, forced 404, 409, 500); no pageerror, no other message. One requestfailed in the 1440 light run follows a page.reload with a toast request in flight (aborted by the reload); a separate probe run of link, undo, picker and empty-state click (1440 light and dark) gave requestFailures=0 and consoleErrors only the intended 422.

## Behaviour (read from the DOM and the scratch DB)

- Menu: planned and recurring unpromoted rows offer "paid by existing..." (recurring: override, skip, paid by existing, edit rule, open in rules; planned: edit, paid by existing, delete). A linked row offers "view transaction", "unlink" (recurring also "edit rule").
- Picker default: hero "paid by existing . Annual insurance", sign, 412.00 PLN, note "due sun 06 dec . Main . planned . overdue 3 days"; context "Main . expense . 21 nov - 21 dec (+-15 days) . not linked yet . closest amount first"; 4 candidates, closest amount first, each with date, description, "Rent . Main", amount and diff text ("same amount", "2.00 less", "362.00 less", "367.00 less"); no radio picked. Recurring Salary: income candidates, "same amount", "6,800.00 less", "6,879.55 less".
- Search "insur": "1 of 4 in the window match "insur" . Main . expense . 21 nov - 21 dec", one candidate. "zzzz": "0 of 4 ...", empty state "No transaction matches "zzzz"." with "promote instead".
- Dialog width: 520 at 1440 and 1024; 375: x 0, width 375 (bottom sheet, full width), no horizontal scroll. Date moves under the description on the phone.
- [ link ] dimmed by CSS until a radio is picked: computed opacity 0.5 unpicked and in the empty state, 1 once picked, in both themes; not disabled (disabled=false, no aria-disabled). Clicking it with nothing picked: visible "Pick the payment to link." alert in the dialog (422), dialog stays open.
- Link Annual insurance <- Allianz transfer: dialog closes, toast "Annual insurance . linked to sun 06 dec . -412.00 PLN" with undo; DB transactions id 2 promoted_from_planned_id 1, planned 1 promoted_to_txn_id 2. Row data-state promoted, text "paid by Allianz transfer, sun 06 dec . -412.00", "linked . view". Its own day group "SUN 06 DEC NET -412.00" replaces "OVERDUE . 1".
- Unlink: toast "Annual insurance . unlinked . pending again" with undo; DB back to null/null; row overdue again, "promote" button back. Hero, notes and day nets identical to the start in all 6 sweeps. Undo of the unlink re-links (row promoted, planned 1 promoted_to_txn_id 2). Undo of the link unlinks (row overdue, txn 2 promoted_from_planned_id null).
- Recurring: Salary 10 dec <- Employer payout (tue 08 dec): row "paid by Employer payout, tue 08 dec . +8,000.00", promoted, DB txn 6 rule 1 date 2026-12-10; unlink clears it, row to_come with "promote".
- JPY (zero-decimal) and EUR: picker hero "80,000 JPY" / "19.99 EUR", candidates "-79,000 JPY 1,000 less" / "-20.50 EUR 0.51 more"; linked rows "paid by Landlord JPY, fri 11 dec . -79,000" and "paid by Hetzner, mon 14 dec . -20.50".
- Final DB links: only the two seeded promotions (txn 1 planned 4, txn 11 rule 4); every link made by the audit was unlinked.

## Step 3b

- Swap targets: every hx-target id on the page (#modal-root, #ledger-table, #upcoming-p-*-row, #formula-...-slot) matches exactly 1 element after link; #paid-by-results is 1 in the dialog before and after the search swap; duplicateIds 0 after every swap (list, search, link, unlink).
- Templates (dialogs/paid-by-picker.html, dialogs/paid-by-results.html; no row/menu template changes): rg for float, / 100, * 100, set blocks, arithmetic, round: no hits. Texts (diff, "N of M", ctx, linked sub) come from web/upcoming_link_view.py and web/ledger_upcoming_view.py.
- Rendered = service (build_upcoming on the same scratch DB, same range and today): hero net +6,169.45 = 616945; in +9,120.45, out -2,951.00, still to come +6,790.45 = 679045, counts to_come 6, due_today 1, overdue 1, promoted 2, skipped 1 -> after the link overdue 0, promoted 3, net and in/out unchanged (a linked row counts like a promoted row at the plan amount); day nets after the link: 06 dec -412.00 (service -41200), today +1,091.45 (109145), 10 dec +8,000.00, 11 dec -180.00, 13 dec -50.00, 20 dec -680.00, 28 dec -1,600.00 all equal to the service. Salary linked: still to come -1,209.55 = service -120955, counts promoted 3, to_come 5. Hero note says "some rates missing" because the JPY and EUR rows have no rate on the scratch DB; the service reports fx_incomplete true as well, and the hero net excludes them in both.
- Money formatting by currency: PLN, EUR (2 decimals) and JPY (0 decimals) printed as above.
- Failing saves (forced on the link POST at 1440 light, 375 light, 1440 dark): real 422 (candidate linked to Gym meanwhile) shows "That payment was linked to another item a moment ago, or no longer matches. Pick another payment." in the dialog, the list re-rendered without the taken candidate, nothing linked; forced 404, 409, 500 each show a flash ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side. Try again.") inside the open dialog, DB unchanged. Forced 404/409/500 on the unlink POST: the same flashes, the row stays linked (promoted), DB unchanged.
- Listeners: the link success emits ledger, forecast, budget and today stale events; the page refreshed the table and hero in place (rows and hero read after the swap). No console error, no JS error.

## Declared deviations (checked in the pages)

- Search placeholder "search description" (package: different wording): present, matches the Upcoming filter field.
- [ link ] dimmed by CSS (opacity 0.5) plus required radios instead of the disabled attribute: as declared. In the dark theme the dimmed lime reads close to the enabled one (P-dark-picked / P-dark-empty-click); see findings.
- Base dialog width 520 (the package draws ~540).

## Findings

1. Low, A11y surface/Layout (dark): the dimmed [ link ] (opacity 0.5 of lime on near-black) is hard to tell from the enabled one; in the empty state it still looks actionable, and a click gives "Pick the payment to link." Suggest the dim also lowers saturation or adds cursor: not-allowed, or sets aria-disabled while no radio is checked (src/budget_planner/web/static/rd/css/pages/ledger.css:844). Not blocking (declared deviation; the click is handled and shows an error).
2. Observation: the toast of an "undo" (link and unlink) is not followed by a confirming toast; the row simply changes. Matches the package (toasts--upcoming). No action.

No blocking finding.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (brief's handoff: boards UpcomingPaidBy, UpcomingLinked, UpcomingPhoneLink; T-LU04 pages overlays/paid-by*, toasts--upcoming, ledger/upcoming--linked; spec upcoming-and-rules.md)
CHECK-UI: PASS (HINTs .rd-up-* and the two paid-by templates are drawn in the handoff)
ROUTES: /ledger?view=upcoming[picker default, picked, search keeps pick, search-empty, link (410 for a 412 plan), JPY link, linked rows, unlink], step=1[window-empty] x 1440/1024/375 x light/dark at 2d0019f9 (36 captures; earlier pass at 17b214f8: list, menus, base promote, toasts, phone sheet, 48 captures). Shots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/a02706cc-f4d1-453f-9694-5503d981e44d/scratchpad/lu19rev/shots/R-<theme>-<w>-<state>.png; script rev3.py, data out3.json.
Re-review of 2d0019f9:
- Closed (amount): a linked row shows the payment amount, sub "paid by Insurance co. instalment, mon 07 dec · planned −412.00" (375: "… · ✓ linked"); JPY "−79,000 JPY", "planned −80,000". Hero +6,171.45, out −2,949.00 and SUN 06 DEC net −410.00 equal build_upcoming (617145, 294900, −41000); unlink restores +6,169.45 (R-light-1440-linked-full.png). Matches F3.12k and the package.
- Closed: window-empty picker hides the search (context line stays, harmless); a search keeps the picked radio while it is in the results ([ link ] stays enabled) and clears it otherwise ([ link ] disabled).
- Still fine: [ link ] aria-disabled with the base disabled button until a pick, both themes, all widths; 0 horizontalScroll, overflow, duplicateIds, requestFailures.
FINDINGS:
  - RETURN behaviour /ledger?view=upcoming[picker search with nothing picked] @ 1440/1024/375 light+dark: every search with no checked radio logs the htmx console error 'The selector "this, #paid-by-list input[name=txn_id]:checked" on hx-include returned no matches!' (2 or 3 per page in all 36 captures after a search; out3.json). consoleErrors must be 0. Fix: hx-include="closest form" (sends q and the checked radio, no error when none). (R-light-1440-picker-search-empty.png, src/budget_planner/web/templates/fragments/dialogs/paid-by-picker.html:24)
Declared deviations (accepted): placeholder "search description"; base dialog width 520; full-bleed phone sheet.
SUGGESTIONS:
  - Move .rd-up-cand* into the design system (package README).
  - The base toast covers the just-linked row at 1024 and 375 for 8 s.
VERDICT: RETURN
