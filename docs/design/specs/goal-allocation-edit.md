# Goal menus, allocation edit, goal delete and bring back — handoff spec

- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg (version `1797010353-58b0`; rows "Goal menus, edit, delete, bring back · T-GS30" on the Dark and Light pages)
- Design system: Rising Dough — Sourdough (`docs/design/system/`)
- Package: `docs/design/goals-starter/` (kind: extension, base: rising-dough-frontend); these pages join the goals package built from `docs/design/specs/goals-starter.md` (T-GS31), in slice T-GS33 (#315)
- Issue: #312 (T-GS30) · Requirements: §12.1 G1.3, G1.4, G1.8, G1.13 / change request `docs/design/requests/2026-12-11-goal-allocation-edit.md`
- Agreed with the operator: 2026-12-11
- `Design-Ref:` for consuming tasks: `docs/design/specs/goal-allocation-edit.md` plus the package page named below

## Screens and states

Every board exists as `<stem>.dc.html` (dark 1440), `<stem>.light.dc.html`, `<stem>.p390.dc.html`, `<stem>.p390.light.dc.html`. The package has one markup per page (light and dark from tokens).

| Page (package path) | Artboard stem | Viewports | Notes | Consumer |
|---|---|---|---|---|
| `pages/goals/detail--history-menu.html` | `goal-history-menu` | 1440, 390 | Vacation detail, ⋮ open on the 14 NOV `+ allocate` row | T-GS28 #310 |
| `pages/goals/allocation-edit.html` | `goal-allocation-edit` | 1440, 390 | edit dialog over Vacation detail | T-GS28 #310 |
| `pages/goals/allocation-edit--error.html` | `goal-allocation-edit-error` | 1440, 390 | amount above free | T-GS28 #310 |
| `pages/goals/detail--allocation-deleted.html` | `goal-allocation-deleted` | 1440, 390 | 20 SEP release deleted, undo toast | T-GS28 #310 |
| `pages/goals/list--menu.html` | `plan-goals-menu` | 1440, 390 | goal row ⋮ open on Vacation | T-GS06c #280, T-GS27 #309 |
| `pages/goals/delete.html` | `goal-delete` | 1440, 390 | delete confirm over the list | T-GS06g #284 |
| `pages/goals/list--archived-menu.html` | `plan-goals-archived-menu` | 1440, 390 | archived open, ⋮ open on Road bike | T-GS06g #284 |
| `pages/goals/release--error.html` | `goal-release-error` | 1440, 390 | release above what the account holds | T-GS06f #283 |

## Components

- **Row menu**: the base `rd-menu` component (`rising-dough-frontend/static/css/components/menu.css`, app `fragments/menus/row-menu.html`): ≥ md an anchored dropdown under the ⋮, < md a bottom sheet with grabber, head (title, sub), 52 px rows, `cancel` last. Separators `rd-menu__sep` group items. Disabled items `aria-disabled="true"`. Destructive items `rd-menu__item--danger` and last before cancel.
- **Danger button**: base `rd-btn--danger` (confirm dialogs, `dialog.html` tone `danger`).
- **Field error, quick-fix button, result line**: as on `goal-allocate-error` / `goal-release`.
- **Toast with action**: base toast with `rd-toast__action` (`undo`, `allocate`).
- No new component, no new token.

## Behaviour (wiring)

- History row ⋮ → menu: `edit` opens `allocation-edit`; `delete` deletes at once and shows `detail--allocation-deleted`; `cancel` closes.
- Edit allocation: event field read-only (`fixed`); account combobox lists asset accounts with free incl. this row's amount; amount and date editable; the result line updates live (same preview route as allocate/release); `[ save changes ]` saves and refreshes detail, list and Today (`HX-Trigger`); amount above free → `allocation-edit--error` (save disabled, quick fix fills the free amount); `cancel` / ✕ back to detail.
- Editing a release event: same dialog with `− release`, `back to account` and the `held` aside; above held → the release error copy.
- Delete allocation toast `undo` restores the row (ADR-0143 `undo_url`); figures recompute.
- Goal row ⋮ → menu: `edit` (goal-edit), `allocate` (goal-allocate), `release` (goal-release), `move up` / `move down` (post the new order to `POST /goals/order`, the no-JS path of T-GS27; first row has `move up` disabled, last row `move down` disabled), `archive` (archive--reached or archive--open by state), `delete` (delete). Net-worth goals: no `allocate`, `release` (and their separator group keeps edit only).
- Delete goal: `keep it` / ✕ close; `archive it` link opens the archive dialog; `delete goal` soft-deletes and returns to the list without the goal and, if reached, without its loaf; toast `Vacation deleted.` (no undo).
- Archived row ⋮ → `bring back`: the goal returns at the end of the live list with nothing allocated, toast `Road bike is back. Nothing is allocated yet.` with action `allocate` (opens goal-allocate for it); `delete` opens the delete confirm (archived wording, no release line).
- Release error: amount above held → error under amount, `[ release ]` disabled, quick fix fills the held amount.

## Copy

| Where | String |
|---|---|
| history menu (phone head) | `+400.00 EUR · allocate` / `14 NOV · Revolut` |
| history menu items | `edit` · `delete` · `cancel` |
| edit dialog title | `edit allocation · <goal>` |
| edit fields | `event` (`+ allocate` / `− release`, aside `fixed`) · `from account` (aside `<X> free with this row`) · `amount · <CCY>` · `date` |
| edit result line | `→ Vacation becomes ≈ 9,730.00 of 8,000.00, still reached · 500.00 EUR ≈ 2,150.00 PLN at 4.30 today · Revolut free goes to 1,300.00` |
| edit error | `▲ Only 1,800.00 EUR is free in Revolut.` (G1.4 form, X in account currency) |
| edit quick fix | `use 1,800.00 · all that is free` |
| edit actions | `cancel` · `[ save changes ]` |
| allocation deleted toast | `Release deleted · −500.00 PLN, mBank Savings.` / `Allocation deleted · +400.00 EUR, Revolut.` + `undo` |
| goal menu | `edit` · `allocate` · `release` · `move up` · `move down` · `archive` · `delete` · `cancel`; phone head `Vacation` / `envelope · 9,300.00 of 8,000.00 PLN` |
| delete title | `delete · <goal>` / heading `Delete <goal>?` |
| delete body (envelope with money) | `Deleting removes the goal and its allocation history, and releases 5,000.00 PLN in mBank Savings and 1,000.00 EUR in Revolut back to free balance. Its loaf leaves the shelf.` (loaf sentence only when reached; release clause only when money is held) |
| delete body (no money) | `Deleting removes the goal and its history.` (+ loaf sentence when reached) |
| delete hint | `To keep it in your record, archive it instead.` (`archive it` is the link) |
| delete actions | `keep it` · `delete goal` |
| delete toast | `<goal> deleted.` |
| archived menu | `bring back` · `delete` · `cancel`; phone head `Road bike` / `envelope · archived 21 oct 2026` |
| bring back toast | `Road bike is back. Nothing is allocated yet.` + `allocate` |
| release error | `▲ Only 5,000.00 PLN is held for Vacation in mBank Savings.` |
| release quick fix | `use 5,000.00 · all it holds` |

## Motion

Menu: base `rd-pop-in` (≥ md) and `rd-sheet-in` (< md) at `--duration-base`; reduced motion: none. Dialogs and toasts as the base.

## Tokens

None new.

## Data the app must provide

- Free balance per account counting the edited row back in (edit dialog aside and error).
- Held amount per (goal, account) for the release error (exists: `sums_by_goal_account`).
- Per account release amounts for the delete confirm (same as archive).
- Goal position (first, last) for the disabled move items.

## Open questions

None. Rule changes (delete releases allocations; bring back restores with nothing allocated) go to requirements G1.8 via T-GS29 #311.
