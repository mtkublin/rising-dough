# Frontend visual audit: guide v2 placeholders and the Transit ring (#799)

Change: `domain/guide.py` (fact types), `services/guide_facts.py`, `web/guide_view.py`, `web/guide_view_facts.py`,
`web/guide_copy.py`, `web/guide_copy_steps.py`, `static/rd/js/guide.js` (several ring keys) and
`pages/entries/new-entry.html` (`data-guide-target="category-field"` on the category slot). Branch
`wi/feat/guide-rework/799`, base `origin/feat/guide-rework`. No CSS edit.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| transfer dialog | `/ledger` (new entry open) | 2 accounts, step 5 | ring on the happened tab and the category slot together |
| transfer done | `/ledger` | one Transit entry | body "1,234.56 PLN moved from A to B. Both balances changed; your budget didn't." |
| pay done, bill done | `/ledger?view=upcoming` | one pay rule, one bill | "{rule} repeats monthly. Its next date, 5 dec, is in Upcoming." |
| rules | `/plan/rules` | pay and bill | body "starting with {rule}", next-date and menu points name the rules |
| budget, budget done | `/plan?tab=budget` | expense category, one budget | body names the ringed category; done "{category} has {amount} each period." |
| one month done | `/plan?tab=budget` | one one-off change | "{category} has {amount} for june only." |
| planned promoted | `/ledger?view=upcoming` | promote task ticked | "Promoted." with a check mark |
| ripple done | `/plan?tab=forecast` | arrive from step 12 | body names Spent, Committed and Left |

## Behaviour contract (Step 3b)

1. No template arithmetic: the template diff is one attribute; amounts go through `money.format_figure`, dates through
   `view_models.day_month`.
2. Rendered equals service: contract tests assert the exact strings against `guide_facts.build`; a second user's names
   and amounts are absent.
3. A failing save keeps the existing flash paths; this change adds none.
4. Ring: `guide.js` splits the ring key on spaces; the guide JS is 7800 B gzip against the 8000 B limit.

## Findings

Run by the ui-reviewer on 865d37e5: own uvicorn on a temp DB (fresh users 1 and 2 via `seed_login_user`, staged
repository seeds, guide state set per step; never `data/budget.sqlite`), Playwright Chromium, 1440x900, 1024x768,
375x812, `color_scheme` light and dark. Screenshots (full page and viewport) in the scratchpad
`rev799-audit/out/<state>__<width>__<theme>.png`; base comparison of the dialog in `rev799-audit/base/`.

| State | Route | 1440 L/D | 1024 L/D | 375 L/D |
|---|---|---|---|---|
| s05-dialog (transfer dialog open) | `/ledger` | 0 | 0 | 0 |
| s05-done | `/ledger` | 0 | 0 | 0 |
| s06-done | `/ledger?view=upcoming` | 0 | 0 | 0 |
| s08-done | `/ledger?view=upcoming` | 0 | 0 | 0 |
| s09-before, s09-promoted | `/ledger?view=upcoming` | 0 | 0 | 0 |
| s10-body | `/plan/rules` | 0 | 0 | 0 |
| s11-body, s11-done | `/plan?tab=budget` | 0 | 0 | 0 |
| s12-done | `/plan?tab=budget` | 0 | 0 | 0 |
| s13-body, s13-done | `/plan?tab=forecast` | 0 | 0 | 0 |

0 = all five signals clean: `horizontalScroll` false, `overflowingElements` 0, `duplicateIds` 0, `consoleErrors` 0,
`requestFailures` 0 (72 page loads, prod CSP served by the app).

Rendered text against the service (`guide_facts.build` on the same scratch DB, user 1; seeds in minor units):

- Transfer 123456 PLN, Everyday A to Rainy Day A: "1,234.56 PLN moved from Everyday A to Rainy Day A. Both balances
  changed; your budget didn't." and the point "One row, from Everyday A to Rainy Day A. ...".
- Pay rule note "Acme payroll", monthly, start 2027-01-10: "Acme payroll repeats monthly. Its next date, 10 jan, is
  in Upcoming." Bill without a note (category Utilities A), start 2027-01-03: "Utilities A repeats monthly. It's due
  next on 3 jan, in Upcoming." (note-else-category rule holds).
- Step 9 after a real `POST /planned/{id}/promote` (tasks_json `["promote"]`): "✓ Promoted.", task row ticked.
- Step 10: "starting with Acme payroll", next point "Acme payroll's next date.", menu point "Edit or delete Utilities A."
- Step 11 body names Groceries A and the ring is on Groceries A's set budget (`budget:4`); done "Groceries A has
  1,200.00 PLN each period." (120000). Step 12 one-off 95000 for month 1: "Groceries A has 950.00 PLN for january
  only." Forecast Jan 2027 planned budget reads 950.00, Feb on 1,200.00.
- User 2 (Everyday B, 777.77, Bonus pay B, Gym B, 555.00, 444.00) appears in no user-1 card; their facts build their
  own values.
- Dialog rings: `kind-happened@dialog` and `category-field@dialog` at every width and theme (base: the tab only).
- No template arithmetic: the template change is two attributes on the category slot.

Pre-existing, not from #799 (same on the base capture): ledger filter labels show through the new-entry dialog under the
spotlight (`base/s05-dialog__1440__light__view.png`); the 375 peek eyebrow overprints "N OF 15 · ..." with "NOW ON ..."
(`out/s05-dialog__375__light__view.png`, `base/` same).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /ledger[transfer dialog, step 5 done], /ledger?view=upcoming[step 6 done, step 8 done, step 9 before and after promote], /plan/rules[step 10 body], /plan?tab=budget[step 11 body, step 11 done, step 12 done], /plan?tab=forecast[step 13 body, step 13 done] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff docs/design/specs/guide-rework-copy.md:285-287: the new "Still waiting" note drops v5 rows the deleted "Waiting for #799" table tracked and this branch does not ship: the step 6 done later-period variant (seen: /ledger?view=upcoming[step 6 done] @ 1024 dark says "Its next date, 10 jan, is in Upcoming." over an empty dec list, out/s06-done__1024__dark.png), the step 8 point "Your bill. Due {next_date}. Once its category has a budget, it counts as committed." (step 8 done card has no point, out/s08-done__1440__light.png) and the Categories-tour income anchor point "set"/"not set" variants with {income_category}. The note also points at "the earlier table" it replaced, and spec line 10 still names the section "Waiting for #799". Fix: list the three rows in the note (so #811 owns them), drop the dangling reference, update line 10.
SUGGESTIONS:
  - Spec copy table row `ripple` (guide-rework-copy.md:128) still shows the old done text "That's the ripple. Next: a goal, ..."; the shipped body (guide_copy.py:458) is named on line 285 and its reason is in commit 2e289802 (#805 copy point), but the table and "Differences from v5" do not say so.
  - The category-field ring is a square-cornered box round the label and the picker (out/s05-dialog__375__light__view.png) next to the pill ring on the kind tab; a radius token on the slot, or ringing the picker itself, would match.
  - Step 9 after a promote says "✓ Promoted." and right below "✓ promote it" (out/s09-promoted__1440__light.png): the same fact twice.
  - Step 13 done names Spent, Committed and Left, which live on the Budget tab, while its points (projection, tooth) are on the forecast: a "back to Budget" cue or the done pins #811 may add would close the gap.
  - Pre-existing (base too, follow-up issue): ledger filters show through the transfer dialog under the spotlight; the 375 peek eyebrow overprints the "now on" line.
VERDICT: RETURN
