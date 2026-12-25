# Frontend visual audit: the guide card follows the user, pause leaves a pill (#777, #761)

Change: a card action that moves the run (`next`, `back`, `skip`, `resume`, `anchor-skip`) answers `HX-Location` to the
step's page when the request came from another page; a paused run answers `/guide/pause` with the resume pill
(`fragments/guide/pill.html`, id `guide-pill`) and every full-page render of a paused run carries exactly one pill
through `layouts/base.html`. The pill reuses the existing `rd-guide-pill` classes; no CSS or token is added. Spec:
`docs/design/specs/guide-rework.md` (D6).

## Evidence so far

- Contract (`tests/contract/test_guide_forward.py`): `next` from `/accounts` at `accounts_tour` answers `HX-Location:
  /settings?tab=categories` with an empty body; the same step on the same page swaps the card; no-JS answers 303; the
  pause answer holds the button `guide · 3/15` (`Resume the guide, guide · 3/15`); `/today`, `/ledger`, `/accounts`,
  `/settings` each hold exactly one pill while paused and none while running; a second user's state row is unchanged.
- E2E (`tests/e2e/test_guide_card.py::test_pause_leaves_a_pill_that_resumes_the_step`) at 1440x900 and 375x800: pause
  on `/settings?tab=categories`, the pill is in the viewport with text `guide · 3/15`, `status = paused`; clicking it
  restores the card of step `categories` and `status = in_progress`. 3 passed.

## Visual sweep

The routes `/today`, `/ledger`, `/accounts`, `/settings?tab=categories` at 1440, 1024 and 375, in both themes, are
swept by the visual-auditor the orchestrator sends into this worktree; its findings and the UI review verdict are
appended to this record.
