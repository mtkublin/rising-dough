# Frontend audit: What's new routes and view model (#714, T-WN08)

Date: 2027-01-02. Branch wi/feat/whats-new-311/714 at 79908150. Skill: frontend-visual-audit, run under the heavy lock
(Chromium via Playwright, diagnostics from scripts/audit_frontend.py DIAGNOSTIC_JS). Scratch DB: copy of data/demo.sqlite,
migrated, BUDGET_APP_VERSION=v3.11.0, notes = the 3-release sample of tests/contract/test_whats_new_routes.py.
Templates: fragments/dialogs/whats-new.html, whats-new-notes.html, pages/whats-new/index.html (minimal dialog, wn-* classes
unstyled until #715, per the orchestrator decision: layout/overflow/console/HTMX judged, not final styling).

## Rows (each at 1440, 1024 and 375; all 18 rows: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0)

| Route / state | consoleErrors |
|---|---|
| GET /whats-new page, seen_version 3.10.0 (3 pending: 3.11.0 NEW, 3.10.1 NEW, 3.9.0) | 0 |
| GET /whats-new page, seen_version 3.11.0 (nothing pending: no NEW tags) | 0 |
| Dialog via htmx.ajax GET /whats-new into #modal-root, from /today | 0 |
| `got it` on the dialog (#modal-root emptied, 0 children) | 0 |
| `show me` -> /accounts?tour=1, the accounts tour card opens | 0 |
| Failing POST /whats-new/seen (mark_seen forced to raise on that route only) | 1 (the expected 500 resource line) |

The forced-failure row shows the error flash "Couldn't save. Your changes are still in the form. retry" (role=alert) above
the dialog, and the dialog stays open, at all three widths. The one console line is the browser's log of the forced 500.

## Step 3b

- Swap targets: hx-target selectors in the dialog (#modal-root, #guide-card) each match exactly 1 element; no duplicate ids after the swap.
- No arithmetic in templates: rg over the three templates for float, / 100, * 100, set blocks, arithmetic: no matches.
- Rendered values: release headings and NEW tags equal the service's pending set for both seen versions (3.10.0: two NEW; 3.11.0: none).
  Offered `show me` buttons: 2 for the non-admin demo user (admin-only tour hidden).
- Failing save is visible (flash above, dialog kept). Forced by a scratch wrapper app (not committed), as the contract test does.
- Note: GET /whats-new itself marks the version seen (by design, per the contract test), so "nothing written" on a failed POST
  is covered by the contract test, not by this audit.

## Findings

None blocking. Observations: the dialog at 1440 was captured mid-animation and partly covered by the demo user's first-visit
/today tour card (scratch state), so that one screenshot looked washed out; at 1024 and 375 it is clean. Unstyled wn-* content is expected until #715.

Screenshots (viewed 1440, 375; scratch, not committed): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/6c5a584c-9b23-4813-87c6-de1aa618d2e3/scratchpad/fe-audit/{desktop,tablet,mobile}__{page_pending,page_none,dialog_open,dialog_closed,show_me,fail_save}.png

## UI review
LAYERS design-system=on base-ui=on handoff=docs/design/whats-new (package + spec docs/design/specs/whats-new.md; parity owned by #715 per the orchestrator decision in #385 Status)
CHECK-UI: PASS (colours, lengths, tokens; HINTs only: new-template whats-new*.html, pages/whats-new/index.html; no new token by #714)
ROUTES: /whats-new page[pending, none pending], dialog via htmx into #modal-root from /today, /ledger, /settings, failing POST /whats-new/seen (see record above) x 1440/1024/375 x light/dark
FINDINGS:
  - (none blocking) Dialog at 1440 re-checked after the animation on /settings: clean shell, slim band, close focus ring, primary "got it"; the washed look in the earlier capture was animation plus the first-visit tour card of the scratch demo user (not a defect). No horizontal scroll, no duplicate ids at any width or theme; both themes legible (dark page and dark 375 dialog checked).
  - New-design check: the new templates use the existing dialog shell and rd-* components only, and the orchestrator decision (minimal, #715 styles) is recorded; no designer skip.
SUGGESTIONS:
  - For #715: wn-* content is unstyled: release heading, NEW tag, entries and "show me" buttons have no spacing rhythm (notes run together, e.g. 3.10.1 heading directly under the previous body); the no-JS page has h1 touching the first release and "got it" tight under the list.
  - For #715: keep "got it" the only primary when the banner and menu row land.
  - For #715: with nothing pending the page still lists every release without NEW tags; confirm that is intended per the spec.
VERDICT: PASS
