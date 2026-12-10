# Frontend audit 2026-12-10: T-FB13b data-snapshot-keep on static headings

Item T-FB13b (issue #571), branch `wi/feat/feedback/T-FB13b`.
Change: `data-snapshot-keep` attribute added to 31 headings that render only fixed copy (no `{{ }}` value) in
settings pages, auth pages, error pages, recently deleted, today upcoming, plan year, forecast and analytics
and the income-vs-expense chart. No visible change: a data attribute only. The visual audit and UI review
follow from the orchestrator (visual-auditor, ui-reviewer) and extend this record.

## Audit result (frontend-visual-audit, scratch copy of demo DB, password login)

Routes x 1440/1024/375 (33 rows): /today, /ledger/recently-deleted, /plan?tab=forecast|year|analytics,
/settings?tab=categories|fx|prefs, /settings/security, /settings/users, /auth/login, /no-such-page-404.
Every row: horizontalScroll=false, overflowingElements=0, duplicateIds=0, requestFailures=0, consoleErrors=0.
Exception: the deliberate 404 URL logs the browser's own "Failed to load resource: 404" for the document
(1 per viewport, expected, not a page error). Pages carry 1 to 4 `data-snapshot-keep` headings each.

Step 3b: every `hx-target` selector matches exactly one element on all routes; the template diff is
attribute-only, with no `float`, `/100`, `*100` or arithmetic; no number, form or swap changed.

Screenshots (scratch, viewed: 404 at 375, settings/security at 1440; no visual change): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/68c01179-392e-42cf-8337-344551d9f90a/scratchpad/fe-audit/.
Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/feedback.md (not touched by this change)
REVIEWED-SHA d58964df (refreshed from c45887a5)
CHECK-UI: PASS
ROUTES: /today, /ledger/recently-deleted, /plan?tab=forecast|year|analytics, /settings?tab=categories|fx|prefs, /settings/security, /settings/users, /auth/login, 404 x 1440/1024/375 x light/dark (visual-auditor screenshots reviewed; template diff is attribute-only, so themes are identical by construction)
FINDINGS:
  - none. Template changes (`feat/feedback...HEAD`) add only the attributes `data-snapshot-keep` (31 static headings) and `data-snapshot-mask` (paid-by-results, category-picker, formula-component, passkey-row; re-checked with `git diff c45887a5..d58964df -- templates`, attribute and djlint line-wrapping only); no CSS or JS references either attribute (grep over static/ is empty). The one non-template source change is `domain/snapshot` (KEEP_TAGS, `_is_letterlike`), which has no rendering effect. No new screen, component or token, so no designer handoff needed.
SUGGESTIONS:
  - none
VERDICT: PASS
