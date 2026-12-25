# Frontend visual audit: guide terms rename (#788)

Change: the Plan > Rules hero label reads `rules · per month` (was `recurring · per month`), and the Ledger
delete confirmation reads `Delete this entry?` (was `Delete this transaction?`). Text only; no CSS or layout edit.
Branch `wi/feat/guide-rework/788`.

## Routes x viewports

Routes: `/plan/rules` (hero label), Ledger row menu delete (native `hx-confirm` dialog). To run at 1440, 1024 and
375, light and dark, with the `frontend-visual-audit` skill.

Result: pending (the orchestrator dispatches the visual audit and the UI review).
