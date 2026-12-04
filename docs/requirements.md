# Budget Planner — Requirements

> Source: `docs/initial_reqirements.txt` + decisions captured during planning Q&A (see `docs/adr/`).
> This is the canonical requirements document; the initial text file is retained for history only.

---

## 1. Product Scope

A web application for personal budget planning and fortune (net-worth) tracking across multiple accounts and currencies. Started as a local single-user tool (v1, bound to `127.0.0.1`); v2 ships the Rising Dough redesign (still local, still single-user); v3 (§6) moves the same functional surface to a hardened public-internet deployment and promotes the long-scaffolded `user_id` column into real **multi-user** support (admin-managed; see [§6.9](#69-multi-user-scope-added-2026-10-30-adr-0061) and [ADR-0061](adr/0061-v3-multi-user-admin-bootstrap-and-data-isolation.md)).

---

## 2. Functional Requirements

### 2.1 Transaction Log (persistent)

- **F1.1** Record transactions with these mandatory fields: `operation_date` (DATE), `category_id`, `amount` (positive integer in minor units of the account's currency), `description`, `account_id`. On create forms (transactions, planned, recurring, reconcile, budget rule), `operation_date` defaults to today in `display_timezone`; `amount` inputs reject non-digit input client-side, **accept both `,` and `.` as the decimal separator** (server-side normalisation via `domain.money.parse_amount_str`), and **accept grouped digits** (thousands separators comma, space and no-break space are stripped before the `.` decimal; a lone decimal comma such as `12,5` still parses as a decimal) while inputs render the bare value (operator 2026-11-26, T-UR46), and never trigger a slide-over dismissal when a side-effect HTMX request (e.g. `/transactions/_limit_preview`) resolves — the dismiss-on-success behaviour fires only on the owning form's submit per [ADR-0040](adr/historical/0040-modal-dismissal-scope.md). Id-reference fields (category, account, dest, currency) render as filterable comboboxes with case-insensitive substring match — see [ADR-0030](adr/historical/0030-shared-form-interaction-primitives.md).
- **F1.2** All transactions persisted in SQLite.
- **F1.3** Filterable by any field (date range, category, amount range, account, description substring).
- **F1.4** Export the current filtered view to CSV and Parquet. In the redesign the export is an `export` menu beside the Ledger Actual and Planned tabs (csv or parquet, current tab and filters, kept on phone; Recurring has none). The export routes read the same filters as the Ledger tab: `direction` for both, and for Planned also account, category and search, with the Ledger Planned default window (today-30d to today+180d) instead of the calendar month; per-tab hrefs come from `web/ledger_export.py` (T-UR34b) ([ADR-0134](adr/0134-redesign-scope-decisions-from-the-designer-change-request.md) §6).
- **F1.5** Edit any existing transaction; soft-delete any existing transaction. Every mutation recorded in `audit_log`. Batch-promote undo is itself an audited action (it writes its own audit rows, never erases the trail) and reverses only the batch it was issued for, refusing rows edited since (ADR-0019 amendment 2026-11-21). Preference writes are audited as `user_preference`; domain audit rows carry `user_id` + actor, with NULL `ip`/`session_id`/`user_agent` by design (OQ-10 default, pending operator confirmation).
- **F1.1a** (operator 2026-11-26, T-UR44, T-UR47) **New-entry tabs and dialog validation.** Switching the new-entry tab (happened, planned, repeats) keeps the typed amount, category, account and note; tab-only fields (due date, cadence) reset (D5). A bad dialog input (day of month out of range, non-numeric year or opening balance, empty or non-numeric budget override, duplicate category name) answers 422 with a visible field error and writes nothing: never a 500 and never a stored bad value.
- **F1.6** Categories drawn from a user-managed list. Each category has a `direction`: `income`, `expense`, `transit`, or `adjustment`. **User-created categories are restricted to `income` and `expense`** — `transit` and `adjustment` are reserved for the two seeded system categories (`Transit`, `Reconciliation`) created by the seed migration. The category create / edit form in Settings exposes only `income` and `expense`; the service layer rejects user requests carrying `transit` or `adjustment` with 422. System categories are also immutable (not renameable, not soft-deletable) per existing `is_system` guard. Categories also carry an optional `color` (nullable 6-digit lowercase hex, e.g. `#a3c2ff`) stored on `categories.color`; when `NULL` the category name renders in its `direction` color (`--income` / `--expense` / `--transit` / `--adjust`), when set it renders in the override color. The create and edit forms expose a color picker with a "Use direction default" affordance that clears the override. The direction pill (`direction_badge`) continues to reflect `direction` only, independent of the override. Colour rules (ADR-0048, historical): a submitted colour is trimmed, lowercased and checked against `^#[0-9a-f]{6}$` (the DB has the same `GLOB` CHECK), invalid input is a 422 with a field error on `color`, several categories may share a colour; an explicit reset flag writes `NULL` while an absent value still means "unchanged"; the direction colour is resolved at render time, so retinting the `--income` / `--expense` tokens retints every unset category; the **name** is coloured everywhere a category name renders (ledger rows of every view, budget and yearly rows, recurring and planned rows), never the amount, account or column headers; CSV / Parquet exports carry no colour (presentation only). In the Sourdough UI the colour renders as a `data-color` preset chip or a generated rule whose `--cat-edge` holds 3:1 on the panel (`domain/category_colors.py`, ADR-0107 §5); the dialog offers presets and a "default colour" choice instead of ADR-0048's native colour input, and a user colour is not contrast-checked beyond that edge. See [ADR-0048](adr/historical/0048-category-color-coding.md). **Usage and picker (redesign, [ADR-0151](adr/0151-designer-follow-up-answers-2026-11-23.md) §2, T-UR36):** a category's usage counts live transactions, live planned items and live recurring rules referencing it (soft-deleted rows do not count); the edit and archive dialogs show the non-zero parts ("locked by 41 entries · 2 planned · 1 rule", just the direction when all are zero). Direction stays immutable after create regardless of usage. A category name is unique among the user's live categories, ignoring case ("food" blocks "Food"; renaming to another case of its own name is allowed; operator 2026-11-27, T-UR95): a duplicate create or rename answers 422 with "A category with this name already exists" under the name field and writes nothing (T-UR00b). **New category from the entry dialog (T-UR68, operator 2026-11-27):** the picker's no-match state offers `+ new category "<typed>"`; it creates the category in place (`POST /categories/picker`, the same service and name rules as Settings, so a duplicate name answers 422 with the field error inside the picker), selects it, and the new-entry dialog stays open with its typed values. The entry tab carries no direction and the picker lists income and expense alike, so the new category is an expense; the colour is the service default. In the category picker the system Reconciliation category is not offered: not in "recent", not in search, not counted in "search all N categories" (Transit stays). **Recent chips (R1, T-UR00b; ADR-0151 amendment 2026-11-25):** the picker's "recent" row holds up to 4 live categories ranked by entry count over the last 90 days (live transactions with `operation_date` in `[today - 90 days, today]`, today from the clock), ties by the latest use, then by id; a category with no entry in the window is not a chip. The category selected in the dialog leads the row (`lead_with_selected`) and the last chip drops. Archived categories and Reconciliation are never chips; soft-deleted entries do not count.
- **F1.7** Transits between the user's own accounts modelled as a single transaction row with both `account_id` (source) and `dest_account_id` (destination) populated. Transits are excluded from income/expense statistics. **Transits are only allowed between accounts of the same currency.** — why: one row cannot drift out of sync, unlike paired rows (ADR-0009, historical).

- **F1.6a** (ADR-0057, historical) Archiving a category (soft delete, `deleted_at`, no cascade, Settings → Categories "Archived" group with Restore) keeps it a valid foreign key for live recurring rules, overrides and historical transactions: **rules keep firing** (why: blocking archive on a reference would force the operator to tear down an active income stream to tidy a label). The pickers (new entry, recurring form) list live categories only; ledger rows of archived categories still resolve their name. **Open gap:** neither the recurring nor the transaction save path rejects an archived category id (ADR-0057's `CategoryArchivedError` was never built; `services/recurring_rules` and `services/transactions` look the category up with `include_deleted=True`); the rule "new rules cannot pick an archived category" holds in the UI only. Never built from ADR-0057's UI treatment: a muted pill with an "archived" micro-chip on Ledger · Recurring rows and "Restore to use" copy in a picker's empty state; shipped instead is the plain `rd-chip` with direction and Restore in `fragments/rows/deleted-category.html`. Budget and archive-month effects: F2.2b.

### 2.2 Account Management

- **F2.1** Create multiple accounts. Each account has: `name` (required, unique), `type` (optional free-text label, e.g. "bank", "cash"; UI grouping only, no logic branches on it — why: new types need no schema change, ADR-0010, historical), `currency` (ISO 4217, immutable after creation), `opening_balance` (integer minor units). Account creation surfaces as a slide-over (not inline), carries a visible close affordance per [ADR-0030](adr/historical/0030-shared-form-interaction-primitives.md), clears its inputs after a successful save, selects currency from a filterable combobox over the ISO 4217 list, and **shows the "Credit limit" field only when the "Credit (liability)" toggle is enabled** — this conditional-visibility rule applies on initial render inside the slide-over, on toggle change, and after HTMX re-swaps the form (e.g. 422 validation rerender). The initial-render regression (credit-limit visible even when the toggle is off on a fresh New-account slide-over) is a bug fixed in T-123; see [ADR-0030 §6](adr/historical/0030-shared-form-interaction-primitives.md) for the lockstep `hidden` + `aria-hidden` + `disabled` contract.
- **F2.1a** Liability accounts carry an `is_liability` boolean (default `false`) and an optional `credit_limit_minor` positive integer; see [ADR-0024](adr/historical/0024-liability-accounts-and-credit-limit.md). The user-facing label for the liability toggle is **"Credit (liability)"** (ADR-0030) — the data contract is unchanged. The entry form shows a line under the account: limit left, and limit left after this entry; over the limit it turns into a warning (`role=alert`) and saving stays allowed (ADR-0134 §2).
- **F2.1a1** A liability account card shows `Limit X · Available Y · Z% used` and a non-blocking "over limit by …" badge; over-limit saves are allowed — why: real cards allow it and a block would break reconciliation adjustments (ADR-0024, historical; `web/accounts_view.py`).
- **F2.1b** (operator review 2026-11-26 R9) An account's kind (asset/liability) is fixed at creation: the edit form shows it read-only and the server rejects a change (422 with a field error).
- **F2.1c** (T-UR67) A live account name is unique per user, the same rule as the unique index (case-sensitive, archived accounts excluded): creating or renaming to a duplicate is a 422 with a field error on name, never a 500.
- **F2.1d** (T-UR69, [ADR-0139](adr/0139-canonical-fx-converter-cache-only-one-missing-rate-policy.md)) Saving an account in a currency with no cached FX rate succeeds and the account is listed in its own currency. The Accounts hero totals (net, assets, liabilities) leave out accounts whose rate is missing and show a visible note "rate unavailable for <CCY>: left out of totals"; it is never a 503 and never a native-amount sum.
- **F2.2** Transactions must reference an existing (non-deleted) account.
- **F2.2a** (T-Q230, ADR-0019) An account can be archived only with a zero balance and no live active recurring rules or unpromoted planned rows using it; otherwise the archive is refused with 409 and a message naming each blocker. No silent cascade.
- **F2.2b** (T-Q276, [ADR-0136](adr/0136-soft-deleted-accounts-excluded-from-balances-stats-converters.md)) A soft-deleted account is excluded from every derived number (net worth and fortune, account balances, stats, analytics, budget spent, forecast, converter account maps); undo restores them. Archived categories still count in actuals (spent, net worth, analytics, forecast actuals) but, since the 2026-11-22 operator decision (T-Q279), **reserve no budget from the month they were archived onward** (past months keep it; forecast overlay, Budget page, yearly grid, monthly plan). Planned rows on a soft-deleted account are hidden from planned totals and `planned_base_amounts` (T-Q280).
- **F2.3** View current state per account:
    - Current balance (derived from `opening_balance + Σ signed transactions`).
    - Transaction count, average inflow/outflow, last activity date.
- **F2.4** Manual balance snapshots (user clicks "take snapshot") stored in `account_snapshots` as a pure audit record (does not alter the derived balance). — why: balance is derived from the log, never stored, so edits and deletes cannot desync it; reconcile books a visible adjustment (ADR-0011, historical).
- **F2.5** Reconciliation flow: user enters the true current balance from their bank; the system computes the delta and auto-inserts an adjustment transaction under the seeded "Reconciliation" category so the derived balance matches reality. The reconcile dialog is a slide-over with a visible close affordance per [ADR-0030](adr/historical/0030-shared-form-interaction-primitives.md). **Dialog (operator 2026-11-26 D8-R, T-UR45):** the reconcile dialog has one balance field; the hero shows the difference live while the balance is typed; there is no `record as` field and no preview button: the adjustment is always booked to the system Reconciliation category (this supersedes the category choice below for the dialog); a balance snapshot (`account_snapshots`, `note = 'reconcile snapshot'`) is always saved. **Liability accounts with a credit limit (T-D52, [ADR-0011](adr/historical/0011-derived-balance-snapshots-reconciliation.md) amendment):** the dialog asks for the **available credit** the bank app shows (not the owed balance); the system derives the target balance as `used = credit_limit − available` (stored balance `−used`) and books the signed adjustment as usual. **Category choice (T-Q217, [ADR-0008](adr/0008-transaction-amount-sign-and-direction.md) amendment):** a reconcile may pin the adjustment to a chosen category only if it is `adjustment`, `income` with a positive delta, or `expense` with a negative delta; any other combination is rejected with 422 and writes nothing, so the resulting balance always equals the typed figure. `available` must be in `0..credit_limit` (an over-limit or negative value is rejected with 422; overpayment/credit balance is not representable by the Available display). Liability accounts without a limit and all asset accounts keep entering the balance. **Planned change (§12, S1.10, [ADR-0125](adr/0125-sourdough-starter-rules.md) §7):** a zero-delta reconcile will record an `account_snapshots` row (`note = 'reconcile snapshot'`) instead of failing.
- **F2.6** The Accounts tab shows, under each account's Balance, the signed **net of planned (not-yet-paid) payments** in the current fiscal period `[period_start, next income anchor)` (end-of-month only when no anchor / no next income) and the projected end-of-period balance (`balance + net`), in the account's currency. Net covers all categories (budgeted and unbudgeted), unpromoted planned rows including overdue ones, and unpromoted recurring occurrences (expanded from `max(next_due, period_start)`); transfers count `-` on source and `+` on destination. Hidden when net is 0; liability accounts show it too. The hero shows a "Planned" total over base-currency accounts only. See [ADR-0089](adr/0089-accounts-planned-net-per-account.md).
- **F2.8** (service rule in the precondition release, dialogs in the redesign release; ADR-0134 §3, ADR-0148) Deleting an account is refused while any transaction, planned item or recurring rule references it; the refusal dialog links to them (view N transactions, view recurring rules; state *blocked by recurring only* when only rules remain). When nothing references the account a final confirm soft-deletes it as before. Replaces the unconditional soft delete.

### 2.3 Planned Transactions and Recurring Rules (separate surfaces — [ADR-0038](adr/historical/0038-recurring-standalone-lifecycle.md))

Planned transactions and recurring rules are two independent concepts with two independent lifecycles. The UI must not conflate them.

#### 2.3a Planned transactions (one-off intent)

- **F3.1** Planned transactions follow the same data model as persistent transactions. `recurring_rule_id` and `occurrence_date` columns remain on `planned_transactions` **only** for the historical rows created before ADR-0038; new planned rows are always one-off (`recurring_rule_id IS NULL`).
- **F3.3** One-off planned transactions supported (not tied to a rule). This is the only kind of planned row a user can create via the UI.
- **F3.4** Filtering, export, edit, soft-delete — same semantics as the persistent log.
- **F3.7** Planned → actual promotion is **manual**. User clicks "mark executed", edits amount/date/description if needed, system inserts into the persistent transaction table and stamps `promoted_to_txn_id` on the planned entry for audit. No auto-promotion job — why: captures planned-vs-actual drift, needs no scheduler (ADR-0012, historical).
- **F3.10** The Ledger Planned tab (`/ledger?view=planned`) lists **only persisted one-off planned transactions**. Virtual recurring occurrences do **not** appear in this tab. See [ADR-0038](adr/historical/0038-recurring-standalone-lifecycle.md). (operator review 2026-11-26 R8) A promoted one-off planned row stays in this tab, marked "promoted" without the promote button, while it falls inside the default Planned window (today −30 days to today +180 days, or the user's explicit date filter); there is no cleanup job.

#### 2.3b Recurring rules (standing schedule)

- **F3.2** Recurring rules supported with cadences: `monthly`, `quarterly`, `yearly`. Rules are the source of truth for upcoming occurrences; a persisted `recurring_rules.next_due DATE NOT NULL` column stores the authoritative next-occurrence date and is advanced on promotion. See [ADR-0038](adr/historical/0038-recurring-standalone-lifecycle.md). **Day-of-month default (operator review 2026-11-27 R19):** in the recurring-rule form the day of month defaults from the start date (06-12-2026 gives 6) until the user edits it; a manual value is kept. **Empty state (operator review 2026-11-27 R18):** "new entry" under an empty recurring list saves and returns the recurring list, never an empty page.
- **F3.2a** A recurring rule may carry an optional `end_date` (stop date). Semantics: the last valid occurrence is the latest canonical date `<= end_date` (inclusive). Must be `>= start_date` (DB-enforced, surfaced as an inline form error on 422). Setting `end_date < today` on create, or `end_date < next_due` on edit, deactivates the rule within the same transaction. `services.upcoming.list_upcoming` filters rules whose `next_due > end_date` to prevent stale pre-promotion display. Forecast and Budget already respect `end_date` through `generate_occurrences`. See [ADR-0063](adr/historical/0063-recurring-stop-date.md).
- **F3.2b** Stop-date edges and surface (ADR-0063, historical). An ended rule is a record, not a state to revive: a create with `end_date < today` is inserted inactive; an edit to `end_date < next_due` flips `active = 0` in the same transaction and the audit row carries both deltas; moving `end_date` back to `>= next_due` on an already ended rule leaves it inactive (reactivation, pause/resume and rounding `end_date` to cadence anchors are out of scope — why: users give an exact date and the engine clips it). An override on an `occurrence_date > end_date` is ignored by `generate_occurrences` with no warning (rare, self-correcting). Promoting the last occurrence (`next_due == end_date`) succeeds and deactivates the rule. UI: the new-entry and edit-recurring dialogs carry an optional date field "stop · optional" next to the start; the recurring row shows `ends <date>` for a rule with an end date; the promote dialog notes "Last occurrence: the rule deactivates after promote." (`web/recurring_views.py`). (An "ended <date>" caption for inactive rules was never built.)
- **F3.5** A dedicated view for managing recurring rules (`/ledger?view=recurring`): list, edit, delete (soft via `deactivate_rule`), **promote-next**, **override-next**.
- **F3.6** Per-occurrence overrides via `recurring_rule_overrides(rule_id, occurrence_date, state, amount_override, description_override, date_override, promoted_to_txn_id)` with `state ∈ {skipped, overridden}`. Semantics narrowed by ADR-0038 and amended by [ADR-0046](adr/historical/0046-recurring-override-soft-consume.md): an override applies to **one** promotion whose `due_date = occurrence_date`, and on promotion the row is **soft-consumed** by stamping `promoted_to_txn_id = <new txn id>` (not deleted). Soft-consume keeps the override visible to historical reads so [ADR-0045](adr/historical/0045-recurring-formula-amount.md) formula compute continues to see B's May override when materialising A's May amount after B's promotion. "Skip July AND September" remains two rows — each inserted when its target becomes `next_due`. Default `list_overrides` filters out consumed rows so the Recurring UI and promote-lookup paths are unaffected; `list_overrides_all` (used by formula compute) includes them. Overrides apply to every read of the rule's occurrences, including when the rule is read as a *source* by another formula (fixed or formula-based source alike): amount overrides win, skips contribute 0 ([ADR-0086](adr/0086-formula-source-overrides-honoured-in-chains.md)). The Recurring row exposes an **"Override next…"** action that pre-fills `occurrence_date = rule.next_due`. Soft-consume details (ADR-0046, historical): `promoted_to_txn_id` is nullable (`NULL` = unconsumed); `delete_override` stays for the Skip-next override and admin flows but promotion never calls it; forward-looking callers (Upcoming, `income.next_anchor_date`, `budget.committed_in_window`, `_override_on_next_due`) use the default-filtered `list_overrides` because their windows start at today or later; for a past month M the value of a formula rule A is stable whatever the order of promotions (`coefficient × Σ expand(B, list_overrides_all(B))`); the table grows by one row per promoted occurrence (bounded at single-user scale, prune on rule soft-delete is a later cleanup). The rule mutation of a promotion writes one `update` audit entry; marking the override is audit-free.
- **F3.8** Recurring → actual promotion is **manual** and lives on the recurring rule, not on a planned row. User clicks "promote" on a recurring row → modal pre-fills from the rule's defaults (plus any override on `next_due`); on confirm the system inserts a `transactions` row with `promoted_from_recurring_rule_id = rule.id` + `promoted_from_recurring_date = next_due`, advances `rule.next_due` via `services.recurring.advance_next_due`, updates `rule.last_promoted_date = next_due`, soft-consumes the matching override row (stamps `promoted_to_txn_id`, F3.6; the row is not deleted), and writes audit entries. If `advance_next_due` returns `None` (end-of-rule reached) the rule is set to `active = 0`.
- **F3.11** Recurring rule `default_amount` may be defined as a **formula**: a linear combination of signed terms where each term is `coefficient_bps × Σ(monthly amounts of recurring rules in selected source_category_ids)`. Formula value = `Σ terms`. Each term carries `sign ∈ {+, −}`, `coefficient_bps` (basis points, positive), and a non-empty `source_category_ids` list. The formula is stored as versioned JSON (`schema_version: 2`) in `recurring_rules.amount_formula` and overrides `default_amount` at every expand site (Budget `committed_in_window`, Forecast, Promote modal pre-fill, Ledger row render). **Chaining is allowed**: a source rule may itself be a formula rule; the compute recurses with memoisation, and a formula source contributes its effective per-occurrence amount (override, else computed; skipped = 0) per [ADR-0086](adr/0086-formula-source-overrides-honoured-in-chains.md). Cycle detection runs at the save boundary — attempts to create a dependency cycle 422 with "formula would create a cycle". If a formula resolves to a non-positive amount at promotion, 422 with "formula resolved to a non-positive amount" (no silent clamp). Source rules in another currency convert into the rule's account currency through the FX owner (cache-only, month-start rate) on every surface — Recurring page, preview, promotion, Upcoming, Budget and Forecast — and a missing rate is the documented FX 503 (T-Q286, [ADR-0139](adr/0139-canonical-fx-converter-cache-only-one-missing-rate-policy.md) amendment 2026-11-22). The snapshot `default_amount` stored on a formula rule is a last-computed convenience value that does not drive display or promotion. Direction is magnitude-only within terms; the computed amount takes on *this rule's* category direction at promotion. See [ADR-0047](adr/historical/0047-recurring-formula-linear-combination-and-chaining.md) (supersedes [ADR-0045](adr/historical/0045-recurring-formula-amount.md) §Decision).
- **F3.11a** Formula storage and compute (ADR-0045/0047, historical). `recurring_rules.amount_formula` is TEXT JSON `{"schema_version": 2, "terms": [{"sign", "coefficient_bps", "source_category_ids"}]}` (a v1 single-term row is rewritten to one `+` term by the migration hook, idempotent); `coefficient_bps` is an integer in `(0, 1_000_000]` (0.0001%..10 000%), never a float. The table CHECK is `amount_formula IS NOT NULL OR default_amount <> 0`: a formula rule may snapshot `default_amount = 0`, a fixed rule may not. A term is `sign × coefficient × Σ(amounts of the occurrences in the month, across active rules whose category is in the term's sources)`, summed as magnitudes; the final value is rounded once per term through `domain.money.round_div` (ties to even; ADR-0045's ROUND_HALF_UP was replaced when rounding became one helper); the month is the occurrence's own calendar month, not `next_due`; an override on a source occurrence wins ("this month's tax is 12% of this month's actual income"). A term may be negative; only the final value is checked at promotion (F3.11, no silent clamp). Compute memoises by `(rule_id, year, month)` within one read and carries an `in_progress` ancestor set as a runtime cycle guard (a diamond F3 → F1, F2 → F0 computes correctly); the save-time reachability check is the primary guard. Source rules are formula-or-fixed alike, so "base tax 12% of salary + surcharge 10% of base tax" is two rules. Formula rules are not a source of themselves (`a formula cannot reference its own category`, `formula would create a cycle via rule <id>`, 422, nothing written, no audit row).
- **F3.11b** Formula form and surfaces (ADR-0045/0047, historical). `POST /recurring` and `POST /recurring/{id}` take `amount_source ∈ {fixed, formula}` (default fixed), and for a formula the terms as `terms[i][sign|coefficient_percent|source_category_ids]` read by index with holes tolerated; `coefficient_percent` converts to bps by `services/recurring_formula_terms.parse_percent_to_bps`; `default_amount` is ignored for a formula and every source category must exist with direction income or expense; at least one term and at least one source per term (422 "formula needs at least one term" / "each term needs at least one source category"); switching to fixed clears `amount_formula`. Saving stores a snapshot `default_amount` evaluated in the rule's start month when that is later than today, else the current month (`recurring_formula.evaluation_month`; the live preview and its re-run on a start-date change read the same month). The recurring row of a formula rule shows an `ƒ` chip whose hover title spells the formula ("+12% Salary A, Salary B − 40% Deductible (2026-11)", multi-line for several terms). Today's Upcoming, Budget `committed_in_window` and Forecast all expand through the same formula-aware expansion (`rt_expand`), so a formula is never read from the snapshot. Promotion evaluates the formula for the month of `next_due` (the rule itself excluded) before the override merge of F3.8.
- **F3.11c** Formula errors (operator decisions Q25 T-UR43a, R7 T-UR58; ADR-0047 amendments, historical). A formula reads **recurring rules only** (active rules of the source categories, via their schedule), never ledger transactions: a source category with no occurrence in the evaluated month contributes 0. When every term's sources sum to 0 the message is `the picked categories have no recurring amounts in <Month YYYY>: a formula reads recurring rules`; `formula resolved to a non-positive amount` stays for sources that do have amounts but cancel. A rule whose stored formula is cyclic (saved before the create-time check) posts **0.00** on every surface (`rt_expand`, ledger recurring row, promote prefill via `live_rule_amount`, dates kept, nothing raises); the warning is the text `formula cycle`, appended to the description as `<description> · formula cycle` (just `formula cycle` when empty) on Today and ledger rows and as the promote note "formula cycle: the amount shows 0.00 until the formula is edited to remove the cycle."; any save that keeps or creates a cycle is a 422 and only an edit that removes the cycle succeeds; promoting a cyclic rule is a 422 naming the `formula cycle`. One message at a time: a failure the formula body shows (empty sources, stale source, cycle, non-positive) is not repeated in the hero note, an incomplete component (no percent or category yet) shows in the hero note only (`preview_is_quiet`), and the failed-save line and the live preview share one element, `#field-formula-error`, emptied out of band, in both dialogs. "+ add component" gives the clone its own sign radio group until it is re-indexed (a clone used to steal the original's checked sign).
- **F3.9** Skip-next is a separate affordance from Delete. "Skip next" writes a `state=skipped` override for the current `next_due`, which blocks promotion for that occurrence; a companion endpoint `POST /recurring/{id}/skip-next` applies the skip and advances `next_due` (same advancement rules as F3.8) in a single DB transaction. Deleting the rule (soft via `deactivate_rule`) stops all future advancement.

### 2.4 Monthly Budget

- **F4.1** Flat category list (no hierarchy) — why: tree navigation and rollup cost had no v1 need (ADR-0014, historical).
- **F4.2** Three-tier budget resolution per category per month:
    1. `budget_defaults(category_id, amount)` — base.
    2. `budget_recurring_overrides(category_id, month 1-12, amount)` — applied every year for that month.
    3. `budget_one_off_overrides(category_id, year, month, amount)` — applied once.
    Resolved as `one_off ?? recurring ?? default` (pure null-coalesce; `services/budget.pick_tier`; ADR-0014, historical).
- **F4.3** No rollover between months. Each month resets — why: keeps "did I meet budget this month" unambiguous (ADR-0014, historical).
- **F4.4** Per-category budget only. Total budget shown as a derived sum.
- **F4.5** Current month view includes per-category spent / budgeted / remaining, plus analytical values: average monthly spend overall, average this year, delta vs previous month. The three values are `avg_monthly_overall_minor` (lifetime spend ÷ distinct active months), `avg_this_year_minor` (year-to-date sum ÷ elapsed months) and `delta_vs_prev_month_minor` (spent this month − spent previous calendar month, signed); they live on `CategoryBudgetLine` in `services.budget.month_summary` for expense categories only and are observational (never an input to F4.2). **Not rendered today:** ADR-0049's Avg/mo · YTD avg · Δ prev table columns (with `.delta--up`/`.delta--down`, responsive hiding, an empty totals row because a weighted sum of per-category averages over differing active-month counts misleads) did not survive the Sourdough redesign: the Plan budget tab shows no such columns (the only delta shown is the Analytics tab's "vs 12-mo avg"); a future surface that shows them keeps zero as `0.00` (not an em-dash), an absolute delta (not a percentage), and no totals aggregation. The Rules section renders one row per live expense category with two surfaces: a **Default amount** input (inline-editable, submits to the existing `POST /budget/defaults/{category_id}`) and an **Override…** button that opens a slide-over for authoring a recurring (per-month) or one-off (year + month) override on that category. The slide-over dispatches to the two existing override endpoints; the three persistence tables ([ADR-0014](adr/historical/0014-budget-flat-no-rollover-three-tier.md)) remain the single source of truth. See [ADR-0031](adr/historical/0031-budget-page-composition-v2.md).
- **F4.6** Current month view surfaces a prominent "Left to spend per day" metric: `remaining_minor ÷ days_until_next_income`, where `remaining_minor = budgeted − spent − committed`. Per-category `spent_minor` sums expenses over the **paycheck window** `[last_anchor_date, today]` — `last_anchor_date` is the most recent promoted anchor-category transaction with `operation_date <= today`, falling back to month start when no such transaction exists, when no anchor is configured, or in zero-budget months (see [ADR-0041](adr/historical/0041-budget-period-anchor-window.md)). `spent_minor` (and every derived figure: analytics averages, delta vs prev month, remaining, left/day) is in `base_currency`: each posted expense converts at the **historical** latest cached rate on or before its own `operation_date` per the account currency (cache only; missing rate: native amount + warning; base-currency accounts untouched) per [ADR-0095](adr/0095-budget-committed-converts-to-base-currency.md) / [ADR-0006](adr/0006-multi-currency-model.md). `budgeted_minor` stays monthly (one budget per paycheck cycle; [ADR-0014](adr/historical/0014-budget-flat-no-rollover-three-tier.md) tiers unchanged). `committed_minor` is the sum of unpromoted planned-expense + active-recurring-expense amounts whose effective date (resp. `next_due`, override-applied) falls before `next_income_date` — **no lower bound**, so every overdue unpromoted item counts however old (recurring expanded from `next_due`) per [ADR-0039](adr/historical/0039-budget-daily-spend-includes-recurring.md) as amended by [ADR-0105](adr/0105-committed-includes-all-overdue-items.md), **converted to `base_currency` per the owning account's currency using the latest cached FX rate on or before today (missing rate: native amount, [ADR-0095](adr/0095-budget-committed-converts-to-base-currency.md)), restricted to categories that have a resolved budget** for the month ([ADR-0085](adr/0085-budget-left-counts-only-budgeted-commitments.md)); the same window sum for unbudgeted expense categories is exposed as `unbudgeted_committed_minor` and rendered as an informational sub-line ("+ X planned in unbudgeted categories (not counted)") that never affects left or left-per-day. Promotion is net-zero on `remaining_minor` for both kinds. `days_until_next_income` is driven by the configured income anchor category and falls back to the first day of the next month (half-open `[start, end)` window, so the last day of the month is counted) when the anchor is unset or stale (see [ADR-0025](adr/historical/0025-user-preferences-and-income-anchor.md), [ADR-0138](adr/0138-half-open-budget-period-window.md)). The divisor is `max((end - today).days, 1)` counting today; on payday the period has already rolled over to the new `[payday, next payday)` window. A period is labelled by the calendar month holding most of its days (tie: later month); "average per active month" skips months with no transactions by design. Zero-budget months render `—`. The committed figure renders as a dim sub-line beneath the headline on both the Budget hero and the Overview Month panel: `"X committed (recurring + planned)"`. The income-anchor "next date" calculation uses `services.income.next_anchor_date` which composes persisted planned one-offs + active recurring `next_due` values for the anchor category — virtual occurrence expansion is no longer required (ADR-0038). Analytics (`avg_this_year`, `avg_monthly_overall`, `delta_vs_prev_month`) stay on calendar-month windows — they are historical references, not current-cycle math.
- **F4.6a** The Plan hub (`/plan?tab=budget` and `?tab=analytics`), the Today surface (`/today`, the post-login landing page) default their landing `(year, month)` to the **fiscal month** (`services.budget.fiscal_month_for`): the label of the cycle that contains today, i.e. the period starting at the most recent landed anchor income, labelled by the calendar month holding most of its days (tie: later month; ADR-0138). So on 1 Nov with the last anchor on 7 Oct the hero shows the October budget against Oct 7 → today spend, not a November budget against October spend; right after a paycheck is promoted the fiscal month and `spent_minor` roll in the same tick. When no anchor is configured, or when no promoted anchor-category transaction exists on-or-before today, the surfaces fall back to the calendar month. Only money that has landed moves the window: a planned or recurring income row that is not promoted never shifts `last_anchor_date` (planned rows are a schedule, not a commitment; no "cycle" picker, no proration of `budgeted_minor` across a cycle that straddles two months: a monthly budget is the budget for the cycle anchored in that month; why: proration would double-book one-off overrides and blur the yearly grid; ADR-0041/0064, historical). The Plan picker's prev/next still step one calendar month; `month_summary` internals and the yearly grid, forecast table and analytics windows are unchanged. Explicit `?year=&month=` query parameters on `/plan` still win over the default so the Plan picker's prev/next navigation is unchanged. See [ADR-0064](adr/historical/0064-plan-default-fiscal-month.md).
- **F4.6d** The Today hero pace tag is `web/today_data.pace_tag(spent, budgeted, today, year, month)`: no budget (`budgeted <= 0`) → "on track"; `spent > budgeted` → "over budget"; else compare `spent` with the pro-rata share `budgeted × elapsed_days ÷ days_in_month` (a non-current month counts as fully elapsed): above it → "pacing high", otherwise "on track"; the status line reads "● on track" / "▲ over pace" / "▲ over budget". Pure and deterministic. Overdue items are flagged on their own Upcoming rows ("▲ overdue N days"), not folded into the tag — why: ADR-0059's expected-progress rule with +10pp / +25pp tolerances and an "overdue wins" override (`PACE_ON_TRACK_HEADROOM`) was never built in that form; the shipped rule is the simpler pro-rata test above (ADR-0059, historical).
- **F4.6b** (operator review 2026-11-26 R6) The budget month picker's prev/next-year arrows change only the year shown in the picker; navigation happens only when a month is picked.
- **F4.6c** (operator review 2026-11-26 R4) The Plan budget tab (`/plan?tab=budget`) shows a visible **"set budget"** button in the budget cell of every unbudgeted expense row. It opens the budget dialog titled "set budget · <category>" with scope "every month (default)" preselected. A budgeted row keeps the row menu, with the item renamed "edit budget" (was "override"). Scope labels everywhere are "this month only" / "every <month>" / "every month (default)" (was "new default"). When no expense category has any budget, the tab shows a one-line hint that budgets are set per category with "set budget". **Amended (operator review 2026-11-27 R20):** "set budget" sits in the status column of unbudgeted rows (not the budget cell). **Categories (operator review 2026-11-27 R14):** budgeted categories are rows; every live expense category without a budget, with or without ledger records, is listed in a collapsed "N categories without a budget" list that shows full rows with "set budget" in the status column (R20); archived per ADR-0136 unchanged (operator decision 2026-11-27, R14 clarified). **Edit budget (operator review 2026-11-27 R15):** the edit-budget overlay shows the scope selector on one row. **No outer box, status cell (operator drill review 3, 2026-11-27):** the collapsed "N categories without a budget" list has no outer box (it flows as part of the page); on Plan/budget the status cell of an unbudgeted row shows only the "set budget" button, no "no budget" text. **Over count (operator 2026-11-27, T-UR70):** the Plan/budget hero "N over" count and the Total row count budgeted categories only; unbudgeted spend is shown only in the collapsed "N categories without a budget" list.
- **F4.7** The income anchor is a user preference (`user_preferences(key='income_anchor_category_id')`, [ADR-0025](adr/historical/0025-user-preferences-and-income-anchor.md)). The selector is the first control of the Settings **Categories** tab (`/settings?tab=categories`, id `income-anchor`; ADR-0051, historical, moved it from Preferences for discoverability). The `POST /budget/preferences/income-anchor` endpoint URL is unchanged.
- **F4.7a** A soft-deleted or direction-changed anchor category is treated as unset at read time, so the left-per-day metric falls back to the end-of-month denominator (ADR-0025, historical).
- **F4.7b** `user_preferences` rows are string-valued (the service casts them), deleted when cleared, and not audited — why: UI state, not domain mutations (ADR-0025, historical).
- **F4.8** `/budget` renders a **Yearly budget table** below the Rules section: rows = live expense categories, columns = Jan..Dec of the selected year, each cell = the F4.2-resolved budget for that `(category, year, month)` triple with typography encoding tier dominance (bold = one-off override, italic = recurring override, plain = default, em-dash = unset). Cells are inline-editable; edits submit to the existing one-off endpoint (`POST /budget/one-off/{category_id}/{year}/{month}`), with empty value clearing the one-off override. Row + column totals render in the table footers. Year selection via a sibling picker; HTMX fragment `GET /budget/yearly?year=…` services year switches. See [ADR-0031](adr/historical/0031-budget-page-composition-v2.md). **Categories (operator review 2026-11-27 R14):** rows are the live expense categories with a budget; every live expense category without a budget, with or without ledger records, is listed in the collapsed "N categories without a budget" list under the grid; the list has no outer box (operator drill review 3, 2026-11-27); archived categories stay per ADR-0136 unchanged (operator decision 2026-11-27, R14 clarified).
- **F4.8a** (operator review 2026-11-26 R5; amended by operator review 2026-11-27 R16, R17, T-UR77) On the yearly grid (F4.8), the cell keeps inline amount editing and shows exactly **two** scope chips: "this month only" / "every <Month-Name>". "this month only" is **always preselected**; the year-cell edit never changes the default tier (the default stays editable in the budget-tab dialog). The chips have no outer box and hover as an overlay right beneath the clicked cell: rows below do not move, the overlay is kept inside the viewport at the screen edge, and light-mode colours are the light tokens. Enter saves with the chosen scope, Escape cancels; a click or tap outside the edited cell and its chips closes the editor as Escape does (value not saved), while a click on another cell opens that cell's editor (operator drill review 3, 2026-11-27, R27, T-UR93); the no-JS link keeps opening the dialog. **Touch widths (operator drill review 3, 2026-11-27):** on touch widths the scope chips stay attached to the edited cell while the page or grid scrolls. Supersedes the three-chip row of 2026-11-26 R5.

### 2.5 Forecasting

- **F5.1** Long-term fortune forecast across accounts and in aggregate (base currency = PLN by default, configurable).
- **F5.2** **Deterministic projection**: `projected_balance(account, date) = current_balance(today) + Σ planned_txns + Σ virtual_recurring_occurrences + Σ budget_overlay_events` up to `date`. The **budget overlay** materialises per-category per-month residual budget — `unaccounted(c, m) = max(resolved_budget(c, m) − spent_so_far(c, m) − committed_future(c, m), 0)` — as synthetic expense events distributed evenly across the remaining days of each month inside the horizon, allocated to the first active account (deterministic by `id`). Clamped per category — a category whose planned+recurring already exceeds its budget does not generate income. Overlay is on by default; the service accepts `include_budget_overlay=False` for the pre-overlay projection exercised by targeted unit tests. See [ADR-0042](adr/historical/0042-forecast-budget-overlay.md). Cross-currency aggregation uses the latest cached FX rate; `committed_future` is converted to base currency the same way ([ADR-0095](adr/0095-budget-committed-converts-to-base-currency.md)).
- **F5.2b** Budget overlay details (ADR-0042, historical). `spent_so_far(c, m)` = actual expenses on c in `[max(month_start, series_start), today]`, counted only for the month containing today; `committed_future(c, m)` = planned + recurring expense occurrences in `(today, month_end]` with the same expense-direction filter as `committed_minor`, reusing the events the forecast already builds (no new SQL); a category counts when `resolve_budget(c, m)` is non-null and `month_start(m) <= horizon_end`. `unaccounted` is spread over `[max(today + 1 day, month_start), min(month_end, horizon_end)]`: daily share `round_div(unaccounted, days)` (ties to even), the last day absorbs the residual so the sum is exact, a zero-length window is skipped. All overlay events go to the first active account by id (budgets are account-agnostic; a "primary spending account" preference is a possible later change) and flow through the same cash-event pipeline as planned/recurring (same FX conversion and rounding), so the per-account series of that account dips more than its tracked events and `totals_base_minor == Σ by_account.base_minor` holds. Same DB snapshot + same today → same series; nothing is persisted. The forecast projects formula amounts from the source rules' current state (a forecast salary does not change in-horizon; same assumption as for fixed amounts; ADR-0045, historical).
- **F5.2a** Forward-looking fortune converts each account at the **latest cached FX rate**, not historical — why: a projection has no historical rate (ADR-0015, historical). No background worker, WebSocket or client-side recompute.
- **F5.3** Live-updating via HTMX fragment swap: every edit to planned/recurring/account state triggers a server-side recomputation and chart redraw.
- **F5.4** Horizon selectable by the user in **months** (default 12, min 1, max 60). *Amended 2026-11-25 (T-UR15a, ADR-0051, operator decision Q13): on `/plan?tab=forecast` the horizon is one of 6, 12, 24 or 60; any other value on the tab is a 422; the old `/forecast?horizon_months=` redirect forwards only those four values and drops any other, so an old bookmark lands on the default horizon.* See [ADR-0043](adr/historical/0043-forecast-tab-monthly-horizon-and-table.md).
- **F5.5** The Forecast surface renders a **monthly breakdown table** below the chart with one row per month in the horizon: *Month · Income · Expenses · Planned budget · Net · Projected balance (EOM)*, all in `base_currency`. For the **current calendar-month row**, `Expenses` and `Planned budget` are sourced from `services.budget.month_summary.totals` — `Expenses = totals.committed_minor + totals.unbudgeted_committed_minor` (everything unpromoted due before the next income, **including all overdue planned rows and overdue recurring occurrences**, per [ADR-0105](adr/0105-committed-includes-all-overdue-items.md); ADR-0085; base-currency converted per ADR-0095), `Planned budget = max(totals.remaining_minor, 0)` — so the row matches the Budget page's "remaining" and Overview's "committed (recurring + planned)" sub-line. For **future rows**, `Expenses` sums signed planned + recurring events landing in that calendar month, and `Planned budget = Σ max(resolve_budget(cat, m) − spent_so_far(cat, m) − committed_future(cat, m), 0)` across live expense categories (clamped per ADR-0042). `Net = Income − Expenses − Planned budget`. `Projected balance (EOM)` uses the ADR-0042 overlay-on daily projection so the current-month row absorbs remaining planned events + remaining-budget synthetic spend. Chart renders at **monthly granularity** (one EOM point per month) rather than daily. Chart + table swap atomically on `forecast-stale`. Recurring rules are expanded from `max(next_due, today+1)` by canonical occurrence date, so already-promoted occurrences are never re-projected and the current row's Income is the remaining not-yet-received income only (received money is already in the starting balance; [ADR-0087](adr/0087-forecast-honours-recurring-next-due.md)). See [ADR-0043](adr/historical/0043-forecast-tab-monthly-horizon-and-table.md).
- **F5.5a** Monthly forecast rules (ADR-0043, historical). `services.forecast.forecast_monthly(conn, user_id, fx, today, horizon_months, …)` composes over the daily `forecast()` output and its raw event stream in one DB pass (the daily projection stays the driver; there is no day-granular UI and no `horizon_days` query parameter). Transits net to zero across accounts and are excluded from Income and Expenses; planned adjustments are unsupported, so the engine emits none (ADR-0011). Budget-period consumption boundaries are approximated by calendar months here, matching the overlay. Horizon math (months → days) lives at the router boundary; the service stays in days; a 60-month horizon is about 1860 daily points, still one pass.
- **F5.6** Forecast is a first-class nav entry in the primary rail (keyboard shortcut `g f`).

### 2.6 Analytics

- **F6.1** Analytics view over the persistent transaction log.
- **F6.2** Graphs: spend by category over time, income vs expense trend, cash-flow by account, top categories per month.
- **F6.3** Groupable by category, account, direction, month/quarter/year.
- **F6.4** All graphs interactive (originally Plotly; superseded: server-rendered SVG with data-table fallbacks, ADR-0054, ADR-0123).

### 2.7 Multi-Currency

- **F7.1** Each account has an immutable `currency` set at creation.
- **F7.2** Transactions inherit the currency of their account (not stored on the transaction row).
- **F7.3** A `base_currency` configured in the application config (default: `PLN`). All aggregates (fortune, budget, forecast, analytics) converted into base currency for display.
- **F7.4** FX rates come from **NBP table A** (official PLN mid rates, PLN per one unit, no API key; [ADR-0145](adr/0145-nbp-table-a-daily-fx-refresh-in-app-task.md), replacing the ECB/frankfurter source), cached in a local `fx_rates(date, from_ccy, to_ccy, rate)` table under the table's effective date. An **in-app daily background task** refreshes the cache once a day after 12:30 Europe/Warsaw and once at startup when no rate is dated today (`BUDGET_FX_REFRESH_ENABLED`, default on in production only); failures are logged (`fx_refresh_failed`), retried hourly until 18:00 Europe/Warsaw the same day, and the cache keeps the last rates; a table dated more than `fx_max_table_age_days` (default 7) before today is rejected whole ([ADR-0145](adr/0145-nbp-table-a-daily-fx-refresh-in-app-task.md) amendment 2026-11-22). **`GET /health/fx`** (public, read-only, [ADR-0146](adr/historical/0146-fx-freshness-health-path.md)) answers 503 when a currency used by a live account has no rate or its newest rate is older than `fx_max_rate_age_days` (default 4), for the external monitor, and 503 `disabled` when the refresh is switched off in production (200 `disabled` elsewhere; PLN-only with refresh on is 200 `ok`; ADR-0146 amendment 2026-11-22, T-Q307), and 503 `refresh_crashed` when the refresh task died of an unexpected error (logged `background_task_crashed`, not restarted; ADR-0130 amendment 2026-11-23, T-Q314). **Historical rates used for historical transaction conversion** (a transaction on 2026-01-15 converts at the 2026-01-15 rate, not today's). **One converter** (`services/fx.FxConverter`, ADR-0139): reads the `fx_rates` cache only (exact date, else latest on or before it); page renders never touch the network. A missing rate raises `FxUnavailableError` (HTTP 503 page); there is no rate-1 or native-amount fallback. The task and the operator CLI (`python -m budget_planner.cli.refresh_fx`) share one function (`services/fx.refresh_rates`), reached through the `RateSource` port and one httpx client factory with `base_url=settings.fx_api_url`; rates must be `> 0`; the refresh needs `base_currency = PLN`.
- **F7.5** Transits across currencies are **blocked at the validation layer** in v1.

---

## 3. Non-Functional Requirements

### 3.1 Technology

- Python 3.12.
- SQLite (OLTP). DuckDB attach deferred to a later iteration if analytics queries become slow.
- FastAPI + HTMX + Jinja2 (templates) + plain CSS in `@layer`s under `static/rd/css/`, bundled to `app.bundle.css` by `just css` (Python, `scripts/build_css_bundle.py`); no Tailwind ([ADR-0107](adr/0107-sourdough-redesign-from-designer-handoff.md) §4).
- Charts are Jinja-rendered server-side SVG with data-table fallbacks (no Plotly, no CDN; §5.1, [ADR-0123](adr/0123-frontend-stays-server-rendered-no-spa-framework.md)).
- `uv` for Python dependency and virtual-environment management.
- `npm` for the small dev-only Node toolchain (`stylelint`, `pixelmatch`, Playwright); it builds no CSS. See [ADR-0027](adr/0027-frontend-toolchain-hardening.md) (Tailwind parts superseded by ADR-0107).
- `Pillow` as a dev-only dependency: PNG decode for the visual compare harness ([ADR-0153](adr/historical/0153-pillow-dev-dependency-for-visual-compare-decode.md)).
- `just` as the task runner.
- Architecture and test-quality tooling: `import-linter` (layer contracts) and Mutmut (mutation testing, `domain` + `services`; [ADR-0131](adr/0131-mutation-testing-policy.md)), both pinned dev dependencies. Architecture guards live in `tests/architecture/` ([ADR-0130](adr/0130-prevention-regime-and-full-architectural-compliance.md)).

### 3.2 Testing

- Unit test coverage ≥ 90% enforced in CI (bar raised above the 80% minimum requested, because the codebase is functional and pure).
- Integration tests cover: database layer, FX-rate resolver, forecast engine, planned→actual promotion, reconciliation flow.
- End-to-end smoke tests (Playwright or `httpx` + Jinja fixtures) cover the critical user flows.
- Tests run in parallel with `pytest-xdist` (`PYTEST_WORKERS`, default `auto`) and must pass in any order (`pytest-random-order`, opt-in). DB-backed tests copy a migrated template DB instead of migrating per test. The inner loop selects affected tests with `pytest-testmon`; every gate runs the full suite with coverage (ADR-0108).

### 3.3 Code Style

The principles below are **enforceable rules**, not guidance. Each has an automated guard where feasible, and the guard fails the build on a violation ([ADR-0130](adr/0130-prevention-regime-and-full-architectural-compliance.md)).

**Zero-violation policy.** The codebase complies with every rule in this section. Guards start in allowlist (ratchet) mode: each allowlist is the complete inventory of current violations (`docs/plans/quality-audit/compliance-inventory.md`), fails on both new violations and on stale entries, and **must reach zero**. Closed 2026-11-22 (T-Q232, `test_closing_gate.py`): every allowlist holds only justified `[[permanent]]` / `[[framework]]` rows named in ADR-0130, with one redesign carve-out (`template_logic.toml`, 83 entries each owned by a T-UR task, burned to zero by T-UR15). No new allowlist entry, and no new suppression (`noqa`, `type: ignore`, `nosec`, `pragma: no cover`), without a reason and an ADR amendment.

- **Functional-first.** Pure functions, immutable data (dataclasses `frozen=True`), no OO beyond dataclasses / Pydantic DTOs / Protocols ([ADR-0021](adr/0021-functional-style-no-oop.md)).
- **No side effects in pure layers.** `domain/` and the pure-function modules of `services/` do no I/O, read no clock, environment or randomness, touch no global mutable state and mutate no argument. Effects live at the edges: repositories (database), `clock` (time), adapters (network, filesystem), routers (HTTP). Services receive the clock and settings as inputs.
- **Net worth, all accounts (T-Q214, Q-009).** `services.fortune.compute_fortune` is the one computation: per-currency native buckets (assets, liabilities, net) plus the same totals converted to the base currency with the cache-only converter (ADR-0139). Today, Accounts and the forecast day 0 show that converted total; a missing rate is a 503, never a native sum.
- **DRY through canonical modules.** One module owns each concept (FX conversion, money format/parse/rounding, periods and month windows, recurring expansion, direction to sign, net worth, clock). The registry is `tests/architecture/canonical_modules.toml`, mirrored in `CLAUDE.md`. Before writing a helper, search the registry and the tree; reuse or extend the canonical function, never add a copy. Guards ban copies and primitives (`/ 100`, `* 100`, `round(` on money) outside the canonical module.
- **Thin web, fat services, repository-only SQL.** Routers call services; services call repositories; SQL appears only in `repositories/` (and `db/migrate.py`). Layers are enforced by `import-linter` contracts. Compound mutations run in one transaction. No literal user id; every query is user-scoped.
- **Single clock.** "Now" and "today" come only from `budget_planner.clock` (`utc_now`, `today_local`); `date.today()`, `datetime.now()`, `datetime.utcnow()` and `time.time()` are banned elsewhere (ruff TID251) ([ADR-0007](adr/0007-timezone-handling.md)).
- **Money rules.** Amounts are positive integer minor units; format and parse only through `money` / `domain.money`; one rounding helper with one mode, HALF_EVEN at every call site (operator decision 2026-11-22, T-Q281); a malformed query parameter (year, month, date, integer) is a 422 on every route, never a silent fallback (T-Q282, ADR-0141); a formula that mixes currencies converts through the FX owner everywhere (T-Q286); one direction-to-sign function; FX conversion only through the canonical converter ([ADR-0006](adr/0006-multi-currency-model.md), [ADR-0008](adr/0008-transaction-amount-sign-and-direction.md)).
- **No logic in templates.** No arithmetic, `float` or hard-coded currency or period literals in Jinja; the view model derives display values.
- **Suppressions carry reasons**; per-code ceilings ratchet down.
- Type-checked with `mypy --strict`.
- Formatted and linted with `ruff` (replaces `black` + `isort` + `flake8`; `black`-compatible output).
- SQL formatted/linted with `sqlfluff`.
- Jinja templates linted with `djlint`.
- Hand-authored CSS (`static/rd/css/**`, excluding the generated `app.bundle.css`) linted with `stylelint` and the handoff config `static/rd/.stylelintrc.json`; the bundle is checked by `css-bundle-check`.
- Imports are layered and checked with `import-linter` (pre-commit and `just lint`).
- CI runs every check pre-commit runs: `pre-commit run --all-files` with `SKIP=pytest-fast` (CI runs the full pytest suite with coverage itself). Parity is CI-side only: local pre-commit speed must not regress (ADR-0108, ADR-0120), new local hooks are fast and measured, otherwise they run in CI only. A small guard checks `ci.yml` keeps doing so and that hook tool versions match `uv.lock` ([ADR-0130](adr/0130-prevention-regime-and-full-architectural-compliance.md), amends ADR-0120).
- Mutation score (`just mutate`, weekly job) tracks test strength on `domain` and `services`; it is not a merge gate ([ADR-0131](adr/0131-mutation-testing-policy.md)).

### 3.4 Pre-commit

Hooks: `ruff`, `ruff-format`, `mypy`, `lint-imports` (import-linter contracts), `architecture-guards` (only if the always-on experiment shows a selection gap, ADR-0130; `lint-imports` and `architecture-guards` must be fast: T-Q15 measures local `pre-commit run` wall time before and after on a docs-only and a src-only change, and a guard with a meaningful regression runs in CI only), `pytest` (fast subset, testmon-selected, xdist; ADR-0108), `sqlfluff`, `djlint`, `stylelint`, `tailwind-check` (fails if `static/tailwind.css` is stale vs. content globs), `bandit`, `xenon` (`--max-absolute C`, ADR-0130 amendment 2026-11-22), `detect-secrets`, and the standard pre-commit stdlib hooks (trailing whitespace, EOF newline, large file check, yaml/toml validate). See [ADR-0027](adr/0027-frontend-toolchain-hardening.md) for the three new hooks.

### 3.5 Developer Experience

- `just dev` — run the app with hot reload.
- `just css` — rebuild `static/rd/css/app.bundle.css` from `main.css` imports (no Tailwind).
- `just test` — run the test suite with coverage.
- `just test-visual` — run Playwright visual-regression snapshot tests (opt-in; not part of `just ci` by default).
- `just visual` / `just visual-update` — run / regenerate the visual-regression suite inside the pinned Playwright container (docker required; ADR-0027 amendment 2026-11-22).
- `just lint` — run all linters.
- `just format` — autofix formatting.
- `just typecheck` — mypy strict.
- `just ci` — run everything CI runs.
- `just guards` — architecture guards (`tests/architecture`); `just lint-imports` — layering contracts (ADR-0130).
- `just mutate` / `just mutate-report` / `just mutate-clean` — Mutmut run, filtered survivor report, cleanup (ADR-0131).
- `just db-reset` — recreate the dev database.
- `just seed` — seed default categories, demo accounts.
- `just dev-demo` — run the app on the anonymized `data/demo.sqlite`; `just demo-build` rebuilds it from prod (read-only on prod).
- `just test-fast` — testmon-selected tests (what the pre-commit hook runs); `just lint-changed` / `just test-changed` run the same selection on demand (ADR-0120).
- `just worktree-init` — seed a new worktree's `.testmondata` from the main checkout.
- `just set-password` — set a user's password on an explicit `--db=<path>` (no default DB).
- Orchestrated runs: `.claude/settings.json` hooks run `scripts/ci/agent_guard.py`, which holds the role agents to their test scope, background waits and runtime budget, and refuses an orchestrator stop without a `RUN-STATE:` line (ADR-0150 amendment 2026-11-25).

Local setup runs both `uv sync` (Python) and `npm ci` (Node dev toolchain) through `just install`.

### 3.6 CI

- GitHub Actions.
- Single matrix row: `ubuntu-latest` + Python 3.12 + Node 20 (dev-only, for the stylelint + Playwright toolchain).
- Setup steps: `actions/setup-python@v5` + `actions/setup-node@v4` + `npm ci`.
- Runs `just ci` on push/PR.
- Coverage uploaded as artifact.
- Visual-regression suite: `.github/workflows/visual.yml` runs it in a pinned Playwright container on PRs that change templates/CSS/static JS (required `visual-gate`, auto-satisfied otherwise), weekly and on `workflow_dispatch`; it is not part of `just ci` or default `pytest`. See [ADR-0027](adr/0027-frontend-toolchain-hardening.md).

### 3.7 Data Semantics

- **Amounts**: positive integer minor units. Direction derived from `category.direction`. Exception: adjustments (reconciliation) may be signed to encode inflow/outflow.
- **Timestamps**: `created_at` / `updated_at` columns stored as UTC. User-facing dates on transactions stored as DATE (no time component). Display timezone = `Europe/Warsaw` by default, configurable.
- **Soft delete**: every mutable table has `deleted_at` nullable timestamp. All queries filter `WHERE deleted_at IS NULL` via a repository helper.
- **Audit**: shared polymorphic `audit_log(id, entity_type, entity_id, changed_at, operation, prev_json, new_json)` written on every mutation.
- **Indexes**: hot user-scoped reads are served by `user_id`-leading indexes (migration `0017_user_leading_indexes.sql`, T-Q205): `transactions (user_id, operation_date)` and `planned_transactions (user_id, operation_date)` and `recurring_rules (user_id, active)`, each partial `WHERE deleted_at IS NULL`; `audit_log (user_id, id)`. `sessions.last_seen_at` is written at most once per 60 s per session.
- **Multi-user scaffold**: every user-owned table has a nullable `user_id` column (defaults to `1`), unused in v1, ready for future auth. **v3 activates this scaffold** — see [§6.9](#69-multi-user-scope-added-2026-10-30-adr-0061) and [ADR-0061](adr/0061-v3-multi-user-admin-bootstrap-and-data-isolation.md); the `DEFAULT 1` is dropped by migration `0012_multi_user.sql`.

### 3.9 UI / Interaction Model

- **Information architecture.** Superseded for navigation by §5.1 (top-level nav **Today · Ledger · Plan · Accounts**); the v1 rail was **Overview**, **Ledger**, **Accounts**, **Budget**. One Settings affordance at the bottom opens a slide-over drawer; Settings is not a top-level tab. Legacy routes: only `GET /transactions` still 302-redirects (the command palette's "Go to Ledger" targets it); `GET /planned`, `/recurring`, `/categories`, `/analytics`, `/budget/manage`, `/plan/budget-legacy` and the bare `/afford` alias were removed by T-Q257 (Q-072); their CRUD sub-routes stay live. See [ADR-0023](adr/historical/0023-ux-redesign-information-architecture.md).
- **No home/overview page (ADR-0077).** `GET /` answers `303` to `/today`; the post-login landing page is Today. The former Overview panels (accounts, month budget, Upcoming) live on Today (`/today`; Upcoming fragment at `/today/upcoming`). One constant, `DEFAULT_LANDING = "/today"` (`web/auth_cookies.py`), is the fallback for `safe_next`, the login / passkey / rotation form defaults and every "no destination" case in the auth and password flows; logout lands on `/auth/login`; an anonymous visitor to `/` is sent to `/auth/login?next=%2Ftoday`; the brand link and the error page's "back" link point at `/today`. No home router, `templates/home/**` or `/overview/upcoming` exists; the data helpers Today shared with it live in `web/today_data.py`; the `g o` shortcut and the palette's "Go to Overview" target `/today` (ADR-0077, historical).
- **Ledger `/ledger`.** One shell renders Actual | Planned | Recurring behind a segmented control; filter and column shape are shared. The fragment route `/ledger/table?view=…` dispatches to existing repository queries. Keyboard `[` and `]` cycle the segmented control. **Planned** lists only persisted one-off `planned_transactions`; no virtual recurring rows (ADR-0038). **Recurring** lists all live `recurring_rules` with columns `cadence | next_due | account | category | amount | active | actions`. The actions column exposes **Promote**, **Override next…**, **Skip next**, **Edit**, **Delete**: Promote posts to `POST /recurring/{id}/promote` (opens a confirm modal pre-filled from `rule.default_amount`/`description` with any override on `next_due` layered on top); Override-next opens the existing `POST /recurring/{id}/overrides` slide-over pre-filled with `occurrence_date = rule.next_due`; Skip-next posts to `POST /recurring/{id}/skip-next`; Edit opens the rule edit slide-over; Delete posts to the existing `POST /recurring/{id}/deactivate` (soft delete via `active=0`).
- **Information architecture of the five surfaces (ADR-0051, historical; the page set is still the app: `templates/pages/{today,ledger,plan,accounts,settings}`).** Rail order Today `/today`, Ledger `/ledger?view=actual|planned|recurring`, Plan `/plan?tab=budget|year|forecast|analytics`, Accounts `/accounts`, Settings `/settings?tab=categories|fx|prefs` pinned at the bottom; each surface answers one question (Today "how am I doing now, can I afford this"; Ledger "what happened and what is lined up"; Plan "how will this period / year go"; Accounts "what do I own and owe"; Settings "how is it configured"). `g b` and `g f` are aliases of Plan budget / forecast. The retired v1 pages `/budget`, `/budget/yearly`, `/forecast` redirect (307, `web/plan_redirects.py`) to the matching Plan tab keeping only the listed query parameters and a horizon the tab accepts; `/transactions` redirects to the ledger; the other v1 URLs were removed (T-Q257). **Today:** hero left-per-day (paycheck window), pace tag (F4.6d), segmented bar spent | committed | left with a period one-liner; "Can I afford it?" (`GET /today/afford?amount=`, §5.4; the server is the source of truth); a net-worth card (total, assets, liabilities); Upcoming with a 7 days / 30 days / All switch listing the sorted union of planned one-offs and active recurring rules (`services.upcoming.list_upcoming`; row: date, name + account, `ƒ` for formula rules, category pill, signed amount, Promote / Skip / Override). **Ledger:** Actual rows grouped by day with filters (date, category, account, direction, search); Planned (due, description + account, category, amount, status, actions); Recurring grouped Monthly / Yearly with an expandable overrides list and, for formula rules, the derivation; bulk actions and export appear as a toolbar when rows are selected. **Plan:** one shared paycheck-period header; Budget (Rules table: planned / actual / used bar / remaining / row menu), Year (grid, F4.8; ADR-0051 §5's heatmap with sqrt-scaled cell intensity capped at 1,600 and tier markers was never built: tiers show as typography, F4.8), Forecast (horizon 6 / 12 / 24 / 60, F5.4; SVG chart + monthly table), Analytics (month / 3 months / YTD / 12 months; spend by category with delta vs the 12-month average, income vs expense bars, largest items). **Accounts:** name + type, trend, last-checked state, entry count, balance, Reconcile; liability rows show limit / available / used; Edit / Snapshot / Delete sit in the row menu. **Settings** is a page, not a drawer: Categories (expense / income / system groups, colour, archive and restore, system rows locked, the income-anchor selector first), Currency & FX (base currency, display timezone, cached rates read-only), Preferences (other per-user preferences). The v1 drawer fragment and `#drawer-root` are gone; `g s` navigates.
- **UI language (ADR-0058, historical).** English chrome (nav, headers, buttons, form labels, empty states, validation messages) as literal text in the Jinja templates; user data (category and account names, descriptions, notes) is shown as typed and never translated; no `gettext` / Babel layer and no dependency for one (why: single operator, YAGNI); error messages stay English whatever the browser locale. Reversible later by wrapping strings in a macro layer, which is the natural chokepoint.
- **One new-entry dialog (ADR-0060, historical; the layout was replaced by the Sourdough handoff).** A single Happened / Planned / Repeats control at the top of the dialog; the three form bodies carry no switcher of their own and keep their own POST paths (`/transactions`, `/planned`, `/recurring`). A planned entry carries an optional `dest_account_id` (transit), absent is valid. Repeats has a fixed-value / formula ƒ toggle next to the Amount label; the formula builder is one card with a term per row (sign, source categories, percent-suffixed coefficient, remove) and "+ add component" (F3.11b).
- **Recurring override dialog (ADR-0062, historical; the `rd-override` card and period picker were replaced by `fragments/dialogs/override-occurrence.html`).** The server contract is unchanged: `GET /recurring/{id}/overrides/new` pre-fills `occurrence_date = rule.next_due`, `POST /recurring/{id}/overrides` takes year + month and the amount.
- **Settings drawer.** (Retired, see the five-surface bullet above; kept as the v1 record.) `/settings?tab=categories|fx|prefs` returns the drawer HTML; drawer is injected into a persistent `#drawer-root`. Opens via gear icon or `g s`. The Preferences tab (`?tab=prefs`) owns the income-anchor selector (F4.7, [ADR-0031](adr/historical/0031-budget-page-composition-v2.md)) and is the home for all future per-user preferences ([ADR-0025](adr/historical/0025-user-preferences-and-income-anchor.md)).
- **Form primitives.** All create / edit forms share a small primitive set (ADR-0030, historical: kept here because the rules still hold; its `data-reset-on-submit` listener and combobox scripts are gone): `<input type="date">` on create defaults to today; `amount` inputs restrict to digits + decimal separator client-side; id-reference `<select>`s become filterable comboboxes (case-insensitive substring match on label); every modal / slide-over carries a visible close button; create forms clear their inputs after a successful 2xx submit; conditional fields (today only: liability credit-limit) hide at both the markup and the a11y layer when their trigger toggle is off.
- **Command palette.** `⌘K` / `Ctrl K` opens an Alfred-style popover for navigation and quick actions. Vanilla JS (no framework), ~60 lines total.
- **Keyboard shortcuts.** (Real nav, 2026-11-21: `g o` Today; the redesign changes Today to `g t`, operator 2026-11-22, ADR-0147 §5; `g l` Ledger, `g p` Plan, `g a` Accounts, `g s` Settings; see `partials/_nav.html`, ADR-0051. The legacy list follows as the v1 record.) `g o / g l / g a / g b / g s` navigate. `n` opens the context-aware Quick-add form. `/` focuses the active page's search/filter. `[` / `]` cycle Ledger segmented control. `?` opens the cheatsheet. `⎋` closes the topmost overlay. All guards against capturing keys inside `<input>` / `<textarea>` / `[contenteditable]`.
- **Quick-add FAB.** (Removed in the Rising Dough redesign: + Add lives in the top bar and the mobile centre tab, ADR-0051; kept below as the v1 record.) Fixed bottom-right. Click or `n`. Form shape is derived from the active Ledger tab (or defaults to actual transaction on Overview / Accounts).
- **Design direction.** Editorial / Swiss, per [ADR-0023](adr/historical/0023-ux-redesign-information-architecture.md) continuing [T-053](https://github.com/mtkublin/rising-dough/blob/fcc04698/docs/plans/v1/phase-5/T-053-visual-polish.md): oklch palette, hairline elevation, tabular numerals, one display + one text + one mono face, single accent colour. No dark mode, no mobile adaptive nav, no icon system in v1.
- **Overlay stack.** Only one overlay (drawer, modal, palette) responds to Esc at a time; stack managed in `static/js/overlay-actions.js`.

---

### 3.10 Per-request bounds (T-Q235, Q-035)

Named maximums live in `domain/limits.py`: ledger `page_size` is clamped to 500 (`PAGE_SIZE_MAX`); a request body above 256 KiB (`MAX_BODY_BYTES`) answers `413` before any handler runs; account and category names are at most 120 characters and transaction descriptions at most 500, otherwise `422` with "must be at most N characters" and nothing stored. Counts and balances use repository `COUNT(*)` / `SUM` queries (`transactions.count_filtered`, `sum_legs_by_direction`), never all-row loads. `GET /ready` (unauthenticated) opens the DB and runs a trivial read; it never runs `integrity_check` per probe and never echoes exception text (logged server-side).

### 3.8 Out of Scope for v1

- CSV import from banks (deferred past v1; not scheduled for v2 or v3 either; see [ADR-0020](adr/historical/0020-import-deferred-export-v1.md)).
- Multi-user authentication (**promoted into v3** — see [§6.9](#69-multi-user-scope-added-2026-10-30-adr-0061) and [ADR-0061](adr/0061-v3-multi-user-admin-bootstrap-and-data-isolation.md); kept here for v1 historical scope).
- Cross-currency transits.
- ML/trend-based forecasting.
- Rollover budgets.
- Hierarchical categories.
- Background scheduling / cron jobs.

---

## 4. Deliverables

- Running local web app satisfying all functional requirements above.
- CI green on `main`.
- `docs/` kept in sync with code (ADRs for every meaningful change).
- `README.md` with run instructions.

---

## 5. v2 — Rising Dough Redesign Scope (added 2026-10-28)

v2 keeps v1's functional surface and data model unchanged and layers a full UI/UX redesign on top, codenamed **Rising Dough**. The product is renamed Rising Dough and adopts the editorial / Swiss design system defined in `docs/application_redesign_handoff/`. Full plan: https://github.com/mtkublin/rising-dough/issues/75. Decisions: ADR-0050..ADR-0056 (to be minted — see the plan).

### 5.1 Scope

- Rename **Budget Planner → Rising Dough** (wordmark only; package name, DB name, repo name all stay `budget_planner`).
- New information architecture: top-level nav **Today · Ledger · Plan · Accounts** with Settings pinned at the bottom. Replaces v1 **Overview · Ledger · Accounts · Budget** + separate Forecast + settings drawer.
- Design system: OKLCH warm-neutral palette with one accent (indigo H265), hairline elevation, three typefaces (Newsreader display, Hanken Grotesk body, IBM Plex Mono numerals), tabular numerals everywhere money appears.
- Rebuilt screens: Today, Ledger (Actual · Planned · Recurring), Plan (Budget · Year · Forecast · Analytics), Accounts, Settings (Categories · Currency & FX · Preferences), Reconcile slide-over, Add-entry modal (Fixed / Formula), Create account, Create category.
- Responsive to **mobile**: ≤ 640px uses a bottom tab bar with a centre `+ Add` sheet; between 641 and 1099 the sidebar collapses to a top bar; ≥ 1100 keeps the left rail.
- On touch widths, every focusable text input, select, textarea and contenteditable (including hero amounts such as Today "how much can I spend") renders at a computed font size of at least 16px, so no mobile browser auto-zooms on focus anywhere in the app; pinch zoom stays enabled (operator review 2026-11-26 R10; widened by operator review 2026-11-27 R21).
- Today spent / committed / left bar: each segment (spent, committed, left) has a legend swatch connecting it to the bar, all in the same manner as committed (operator review 2026-11-27 R23).
- Settings becomes a dedicated page (`/settings`) with its own tabs — the v1 slide-over drawer is retired.
- The floating Quick-add FAB is removed; **+ Add** lives in the top bar (desktop) / centre tab (mobile).
- Jinja macros for every new primitive: `amount`, `category_pill`, `direction_badge`, `pace_tag`, `overdue_chip`, `table_row`, `heatmap_cell`, `segmented_bar`.
- Charts switch from **Plotly to Jinja-rendered SVG** on the Forecast and Analytics surfaces (smaller bundle, on-brand, accessible with data-table fallbacks).
- Server-rendered inline interactions: **promote-in-place** on Upcoming / Ledger rows, cell edit popover on Plan · Year, "can I afford" live preview on Today, formula-term live preview on Add. **Amended by ADR-0134 §5 (redesign release):** promote is dialog-only; the inline promote row and `GET /planned/{planned_id}/promote/inline`, `GET /recurring/{rule_id}/promote/inline` are removed.
- Backend additions implied by the design (see §5.4).
- Deferred: command palette (`⌘K`), dark mode, hover-only row-action visibility on Recurring, additional currency examples. These are explicitly out of v2 scope per the handoff `docs/application_redesign_handoff/docs/07-open-items.md`.

### 5.2 Non-functional

- **Toolchain upgrade**: Tailwind v4 with design tokens in CSS (`@theme` block fed by `tokens.css`). Self-hosted variable `woff2` fonts (Newsreader, Hanken Grotesk, IBM Plex Mono).
- **Accessibility**: WCAG 2.1 AA preserved — contrast figures from `docs/application_redesign_handoff/docs/01-visual-direction.md`, no colour-only state cues, `prefers-reduced-motion` respected, data-table equivalents for every chart.
- **Visual regression**: baseline images regenerated at desktop (1440) · tablet (1024) · mobile (375) viewports for every rebuilt screen. CI remains opt-in per ADR-0027; the v2 release gate runs the suite manually.
- **Routes**: v1 URL shape (`/`, `/ledger`, `/budget`, `/accounts`, `/forecast`, `/categories`, `/transactions`, `/planned`, `/recurring`, `/settings`) is **preserved** by server-side 302 redirects to the new IA for one release before cleanup. New canonical routes: `/today`, `/ledger?view=actual|planned|recurring`, `/plan?tab=budget|year|forecast|analytics`, `/accounts`, `/settings?tab=categories|fx|prefs`.

### 5.3 Data model

- Zero schema changes required by the redesign itself. The design is a presentational re-skin + IA consolidation.
- Soft-delete, audit log, categories, accounts, transactions, planned, recurring rules, overrides, budget tiers, FX cache all keep their v1 shapes.

### 5.4 Backend additions

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /today/afford?amount=` | Returns recomputed left-per-day given an input purchase | Debounced live preview; pure service call. The result carries the clamped and the unclamped per-day figure and `over_minor` (amount minus what is left, floor 0). An empty, zero, negative or unparseable amount returns 422 with the text "Enter an amount, like 250.00" (T-UR34e, ADR-0148). |
| `POST /recurring/formula/preview` | Returns computed value for a draft formula term list | Re-wired by T-UT12-3 (recurring form fires `rd-formula-change`); validates cycles / non-positive before save. |
| `POST /categories/{id}/archive` + `POST /categories/{id}/restore` | Archive / restore category | Soft-delete via existing repository helper. |

Replaced or never built from ADR-0056 (historical): promote-in-place with `⇧↵` batch promote-due (promote is dialog-only, ADR-0134 §5; the recurring batch routes were removed by T-Q244, `/planned/batch/promote-due` stays); the Plan · Year cell popover (the inline editor with two scope chips, F4.8a); the three-step reconcile slide-over with a "Record as" combobox (the dialog has one balance field and always books to Reconciliation, F2.5); `hx-swap … transition:true` View Transitions (no use in the templates). Kept from ADR-0056: afford and formula preview are pure server previews with no DB write; every mutating endpoint emits the matching `HX-Trigger` stale event (`web/htmx.py` `Event`: `budget-stale`, `ledger-stale`, `forecast-stale`, `today-stale`, …) and follows router → service → repository; one Esc handler for the topmost overlay.

Routes removed by T-Q244 (Q-050; no caller, ADR-0107 redesign owns any future UI): `GET /accounts/last-checked`, `GET /plan/analytics` (the Plan analytics tab renders inline), `POST /budget/recurring/{category_id}/{month}`, `POST /recurring/batch/promote-due` and `POST /recurring/batch/undo` (the Today page uses `/planned/batch/promote-due`).

Routes removed by T-Q257 (Q-072, Q-073): the legacy page redirects `GET /planned`, `GET /recurring`, `GET /categories`, `GET /analytics` (router module deleted), `GET /budget/manage`, `GET /plan/budget-legacy`, and the bare `GET /afford` alias of `GET /today/afford` (which stays: Today's htmx preview calls it). `web/app.py` registers routers by explicit import and `include_router`, so a router that fails to import fails startup.

All endpoints follow the existing router → service → repository → SQL stack. No new persistence tables.

### 5.5 Deliverables

- All v2 ADRs (0050..0056) Accepted.
- https://github.com/mtkublin/rising-dough/issues/75 phases 1–7 complete with `✅` on every task.
- `/today`, `/ledger`, `/plan`, `/accounts`, `/settings` all render the Rising Dough design at desktop + tablet + mobile viewports with no `horizontalScroll` / overflow findings from `frontend-visual-audit`.
- Visual-regression baselines regenerated and committed.
- The wordmark "Rising Dough" shipping in the header; `budget_planner` package name retained.
- Dated entry in `docs/CHANGELOG.md` on first merge of §5 scope.

### 5.6 Non-goals for v2

Explicitly out of v2 scope (require ADR before promotion):

- Dark mode or additional themes.
- `⌘K` command palette (kept as design reference only — see handoff screen 1m).
- CSV import from banks (still deferred — ADR-0020).
- Any schema change.
- Remote deployment, authentication, infrastructure, monitoring — those live in v3 (§6).
- Multi-user authentication (**promoted into v3** — see [§6.9](#69-multi-user-scope-added-2026-10-30-adr-0061) and [ADR-0061](adr/0061-v3-multi-user-admin-bootstrap-and-data-isolation.md); remains out of v2).

### 5.7 Dependencies on v3

v2 ships against the local `127.0.0.1` server (ADR-0005). v3 (§6) picks up the redesigned app and makes it internet-reachable. v3 depends on v2 shipping; v2 does not depend on v3.

---

## 6. v3 — Remote Deployment Scope (added 2026-10-27 as v2; renumbered to v3 on 2026-10-28)

v3 keeps the v2-redesigned functional surface unchanged and layers a hardened public-internet deployment on top. Full plan: `docs/plans/v3/`. Decisions: ADR-0032..ADR-0037.

### 6.1 Deployment target

- **Compute**: Scaleway Stardust `STARDUST1-S` in region `pl-waw` zone `pl-waw-2` (Warsaw), Ubuntu 24.04 LTS (`ubuntu_noble`). Zone overridable via tfvars; see [ADR-0084](adr/historical/0084-v3-compute-zone-pl-waw-2-and-ubuntu-noble-image.md). Root volume: 10 GB local SSD (`l_ssd`), declared explicitly; see [ADR-0118](adr/historical/0118-local-ssd-root-volume.md).
- **Durability**: Scaleway Object Storage bucket `budget-planner-prod-pl-waw` with Litestream continuous replication.
- **TLS**: Caddy auto-HTTPS via Let's Encrypt (ACME HTTP-01).
- **DNS**: operator-owned domain, A + AAAA records managed by Terraform.
- **Server bind**: inside the container, `0.0.0.0:8000` (Caddy terminates TLS and proxies to it). ADR-0005's `127.0.0.1` constraint applies only to v1 local use.

### 6.2 Authentication (new; multi-user per ADR-0061)

- **Model**: multi-user, admin-gated. One admin bootstrapped by Terraform at first boot; admin manages the user list but does **not** see other users' data. See [ADR-0061](adr/0061-v3-multi-user-admin-bootstrap-and-data-isolation.md).
- **Primary credential**: per-user password (bcrypt-hashed). Each user may additionally register their own passkeys (WebAuthn via `py_webauthn`) after logging in. No self-signup; user creation is admin-only. **Amended by ADR-0134 §1, §9, §10 (redesign release; invite data layer, email port and setup-token service ship earlier in the precondition release, ADR-0148):** besides the admin-only direct add, an admin can invite by email and role (link, copy, resend, revoke; the email is sent only when a config switch is on; operator decision Q9, 2026-11-25: NO-GO for v1, the switch stays off and admins copy the invite link by hand, the code stays; ADR-0134 amendment 2026-11-25); an invited person sets name and credential on the invite page. A first-run setup page (new path, not `/auth/register*`) creates the first admin, reachable only while no users exist and no bootstrap admin is configured, and only with a valid single-use setup token (404 otherwise; on drills the token is surfaced in the drill workflow output, never committed or logged; ADR-0134 §9).
- **Admin bootstrap**: Terraform generates `admin_initial_password`; cloud-init injects `BUDGET_PLANNER_ADMIN_EMAIL` + `BUDGET_PLANNER_ADMIN_INITIAL_PASSWORD`; the app's startup hook creates the admin idempotently and flags `must_change_password=1` so the first login forces rotation. Terraform exposes the password as a sensitive output; operator captures it once. **Amended by ADR-0134 §9:** the capability stays (`BUDGET_PLANNER_ADMIN_EMAIL`, `admin_email`) but is off by default for drill deploys; the operator creates the admin on explore drills through the setup page. Prod keeps its existing users.
- **Session**: opaque server-side session id in an `HttpOnly`, `SameSite=Lax` cookie (`__Host-session` + `Secure`; `session` without `Secure` under `env=dev`), sliding expiry of `session_lifetime_days` (default 14). Sessions are per-user; deleting a user revokes all their sessions in the same transaction. Every session also has an **absolute lifetime** of `session_absolute_lifetime_days` (default 30) from sign-in, which activity cannot extend. The database stores only `sha256` of the session token, never the cookie value. See [ADR-0067](adr/0067-auth-backend-sessions-and-passkey-challenges.md), [ADR-0070](adr/0070-auth-web-layer-cookies-middleware-order.md), [ADR-0076](adr/0076-session-hardening-absolute-cap-step-up-hashed-ids.md).
- **Step-up re-authentication**: adding or revoking a passkey, revoking another session, and every admin change under `/settings/users` require a credential proved within the last `session_reauth_window_minutes` (default 10). Otherwise the user is sent to `/auth/reauth` (passkey or current password) and then back to the page they came from. Successful re-auth and password change rotate the session token. A passkey challenge is single-use (consumed on the first finish attempt); revoking a passkey ends the sessions that signed in with it; a non-zero passkey sign counter that fails to increase is rejected (counter 0 is accepted). See ADR-0067 amendment 2026-11-21. Re-auth is rate limited to 5 / min and 20 / hour per user and audited. See [ADR-0076](adr/0076-session-hardening-absolute-cap-step-up-hashed-ids.md).
- **Login** (`/auth/login`): email + password form, or "Sign in with a passkey" (usernameless). A failed login shows one generic error and never reveals whether the email exists. After login the user goes to the `next` page they were trying to open; only same-site relative paths are honoured.
- **Unauthenticated access**: every page except `/health`, `/ready`, `/static/*` and the login endpoints sends a browser to `/auth/login?next=…`; HTMX requests get `401` + `HX-Redirect`, JSON clients a `401` body.
- **Security controls live in Settings → Security** (`/settings/security`, every signed-in user; [ADR-0075](adr/historical/0075-security-controls-live-in-settings.md)): the nav rail carries only the signed-in email and "Sign out". The tab has three sections — Password (change form, see §6.7), Passkeys, Sessions. Legacy `GET /auth/sessions` and `GET /auth/register` answer `303` to `/settings/security#sessions` / `#passkeys`. The Sessions section lists the user's own active sessions (device, IP, last seen; the current one marked) and passkeys, each revocable. Revoking the current session signs the user out. The Passkeys section registers a new passkey with a label (`/auth/register/begin|finish`). A "Sign out" control in the nav (and on mobile) revokes the current session. The Security tab sits between Preferences and Users and reuses `static/js/passkeys.js` and the unchanged JSON endpoints `/auth/register/begin|finish`; every POST endpoint keeps its URL and its success redirect points into the Security tab. For a `must_change_password` user `GET /settings/password` stays the standalone rotation page (no Settings chrome; `next` honoured after rotation; the middleware exempt list is unchanged) and `/settings/security` is gated like any other route. One stylesheet, `settings-security.css`, serves both; no inline script or style (CSP). In dev, with neither `BUDGET_WEBAUTHN_RP_ID` nor `BUDGET_WEBAUTHN_ORIGIN` set, the relying-party id and origin are derived from the request host (explicit settings always win; production and test never derive); a dev server reached by IP literal answers `/auth/register/begin` and `/auth/login/begin` with `400 {"error":"passkey_host_unsupported"}` and the UI says to open `http://localhost:<port>` (`just dev` prints it); a failed registration logs `passkey_register_failed` (reason, rp_id, origin) at warning level, and `passkeys.js` reloads after a same-page redirect so the new passkey is listed (ADR-0075 addendum, historical).
- **CSRF**: `__Host-csrf` cookie + `X-CSRF-Token` header enforced on all state-changing routes; the token is bound to the session (HMAC of the session id, rotated on login and logout; operator decision 2026-11-22, T-Q289, ADR-0065 amendment).
- **Rate limit + jail**: password login is limited to 5 attempts / min and 20 / hour per IP + email, plus 100 / hour per IP; passkey login finish to 10 / min and 60 / hour per IP; passkey registration finish to 5 / min and 20 / hour per user; password change (`POST /settings/password`) to 5 / min and 20 / hour per user. Every attempt counts, successful ones included. Over the limit the server answers `429` with `Retry-After`; the login form shows one generic "too many attempts" message; HTMX / JSON callers get `{"error": "rate_limited"}`. Counters persist in SQLite (`auth_rate_limit`), so they survive restarts. (No `fail2ban` jail exists today; see §6.7.) See [ADR-0072](adr/0072-auth-rate-limit-sqlite-fixed-window.md).
- **Admin surface**: `/settings/users` (list, add, edit, remove, reset password) — admin-only, returns 404 to non-admins to avoid surface fingerprinting. Every user changes their own password from Settings → Security (`POST /settings/password`; `GET /settings/password` redirects there unless a rotation is forced).

### 6.3 Infrastructure as Code (new NFR)

- All Scaleway resources (project, IAM app + policy + key, instance, Flex IP, security group, object storage bucket, DNS records) are managed by **Terraform** (ADR-0035). No OpenTofu, no click-ops.
- Terraform state lives in a bootstrap Scaleway Object Storage bucket (`budget-planner-tfstate-pl-waw`) created once out-of-band.
- Two environments: `prod` and `drill` (disposable).

### 6.4 Deployment pipeline (new NFR)

- GitHub Actions: `build.yml` (image + cosign) → `terraform.yml` apply. Terraform declares the whole host state in instance metadata (compose, Caddy, Litestream config, registry auth, digest-pinned image ref, the host agent itself); a host agent (systemd timer, every 30 s) cosign-verifies the image, converges, probes `/ready` and publishes a status file. The apply job waits for that status and re-applies the previous ref on failure (ADR-0111).
- No SSH deploy path: no deploy user, no forced command. CI never logs into the host (ADR-0111).
- Immutable images pinned by digest (`<tag>@sha256:<digest>`); cosign keyless via GitHub OIDC, verified on the host.
- Prod deploy requires explicit `prod` environment approval; drill apply requires approval of the `drill` environment's required reviewer (ADR-0101, T-D96). Teardown, sweeping and plan are ungated (`drill-teardown`, `drill-plan`).
- Rollback is one `workflow_dispatch` (`rollback.yml`): an approved apply that swaps the current and previous image refs recorded in Terraform state.

Release and environment policy (ADR-0099):

- Prod is released only by GitHub Actions from `main`: `ci` -> `build` (signed immutable image) -> `terraform apply prod` (environment `prod`, reviewer approval; the release itself, ADR-0111) -> wait for the host agent status (`/ready` included), orchestrated by `release.yml` (T-D89). Nothing builds, applies or deploys prod from a laptop or another branch.
- Drill deploys run through one reusable drill pipeline (T-D90, T-D98), started only by `workflow_dispatch`: `mode=gate` (default; ephemeral, always torn down, posts commit status `drill-gate` on the built SHA, required by branch protection on every PR to `main`; an upgrade drill since ADR-0149: boot the version prod serves, seed the demo DB, upgrade the same host to the PR head (in place, or the replacing path when the PR replaces the VM), roll back to the prod image (in place only), all on one VM) or `mode=explore` (`ttl_minutes`, default 60, swept every 15 min). All drill workflows share the `drill` concurrency group.
- Only exceptions: initial prod bring-up (2026-11-07), the local-only bootstrap stack (ADR-0096), a logged break-glass runbook, and a one-time prod DB seed copy (explicit user go). Enforced by credentials: prod-write secrets exist only in the GitHub `prod` environment (ADR-0100, T-D92).
- The drill is tailnet-only (ADR-0101, T-D97): no public DNS record and no public 80/443; the app answers on its MagicDNS name `budget-planner-drill.<tailnet>.ts.net` with a certificate from the local tailscaled. The smoke job joins the tailnet (`tag:ci`, ACL `tag:ci -> tag:drill:443`) and probes that URL (environment variable `TAILNET_DNS_NAME`). `ci-drill` holds no DNS permission on the prod project.

### 6.5 Durability (amends §3.7 for v3)

- SQLite file at `/data/budget.db` with `journal_mode=WAL`, `synchronous=NORMAL`, `wal_autocheckpoint=0`, `busy_timeout=5000` (ADR-0034).
- Litestream sidecar streams WAL to Scaleway Object Storage every ≤10 s.
- 30-day retention, daily snapshots.
- **Maximum copy age 37 days** for every copy of user data outside the live DB (Litestream generations 30 d + bucket noncurrent versions 7 d; pre-migration backups ≤ 30 d; drill copies deleted per run). Replicas are age-encrypted to an operator-held identity. See [ADR-0078](adr/0078-v3-data-protection-quick-wins.md) §3–§4 (T-D56, T-D57).
- RPO ≤ 15 s. RTO target < 60 min for full re-provision.
- A VM replacement is a normal release. Before the old VM is destroyed, the release drains it: the app stops and the replica catches up, so no committed write is lost (ADR-0127 amendment 2026-11-19, T-D157). The host must already run the drain-capable agent; a release whose host cannot drain fails before the apply (ADR-0127 amendment 2, T-D158).
- The replacement itself: the host never starts on an empty DB unless `allow_empty_db` is set, reports what it restored, and gets a fresh Tailscale key. See [ADR-0127](adr/0127-safe-prod-vm-replacement.md). Before a release that replaces the prod VM, `replace-rehearsal.yml` must pass on the release commit (ADR-0127 §7).
- Monthly automated restore drill opens a GitHub issue on failure.

### 6.6 Observability (new NFR, minimal)

- `/health` (liveness) + `/ready` (readiness, DB-aware) endpoints, public.
- Structured JSON logs on stdout via `structlog`; request-id propagation.
- UptimeRobot (or Betterstack free) hits `/health` every 5 min; email alert.
- Scaleway cost alert at 2× expected monthly cost (PLN).

### 6.7 Security (new NFR)

- CSP with per-request nonce: emitted by the app's outermost `SecurityHeadersMiddleware` (app-minted nonce in `request.state.csp_nonce`, client `X-CSP-Nonce` ignored; every response incl. 500 carries the baseline headers); Caddy is a second layer with non-fetch directives only (ADR-0036 addendum 2026-11-21, T-Q254). Host header enforced from `BUDGET_TRUSTED_HOSTS`; `/docs`, `/openapi.json`, `/dev/components` are off in production.
- HSTS preload, X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy minimal.
- `trivy` + `pip-audit` block on HIGH/CRITICAL in CI.
- `testssl.sh` grade A and Mozilla Observatory ≥ A+ are the pre-go-live targets; neither is run by a pipeline today.
- UFW default-deny incoming; SSH is allowed only on `tailscale0`, and 80/443 are opened for Caddy (`terraform/cloud-init/bootstrap.yaml.tpl`). `fail2ban` is installed but no jail (`sshd`, `caddy-auth`) is configured; auth abuse is limited in the app (ADR-0072, ADR-0133). The stock `caddy:2.8` image is used with no rate-limit plugin (ADR-0036 addendum 2026-11-21).
- Auth abuse controls ([ADR-0133](adr/0133-proxy-set-client-identity-and-bounded-auth-audit-text.md), amends ADR-0072): the rate-limit identity is the proxy-set client address (Caddy overwrites `X-Forwarded-For`/`X-Real-IP`, uvicorn trusts one pinned proxy address, never `*`), validated as an IP literal; buckets are (IP, email) plus a per-IP ceiling; request text persisted to `audit_log` (email, user agent) is truncated.

### 6.8 Non-goals for v3

Explicitly out of v3 scope (require ADR before promotion):

- Self-signup / public registration. User creation remains admin-only (ADR-0061).
- Multi-admin impersonation ("login as") or admin visibility into user data. Cryptographic isolation from admin/operator is planned for v4 (§7, ADR-0079).
- "Forgot password" email flow. Admin reset is the only recovery path (ADR-0061).
- External IdP (GitHub / Google OIDC) or per-user API tokens.
- Hard-delete flows for user data (soft-delete only; see ADR-0061 §Consequences). Planned for v4 (§7, ADR-0083).
- Autoscaling or multi-instance.
- Cross-region replication of the Litestream bucket.
- Centralised log store or distributed tracing.
- CDN or edge caching.
- CSV import from banks (remains deferred — see ADR-0020).

### 6.9 Multi-User Scope (added 2026-10-30; ADR-0061)

- **Capacity target**: order-of-magnitude 10 users on the Stardust1-S host. Vertical bump to Pro2-S noted as future knob if load requires. SQLite single-writer ceiling (~100 concurrent writers) remains the long-term limit.
- **Roles**: `is_admin` boolean on `users`. One admin bootstrapped at provisioning; any admin can promote another user. The last admin cannot be deleted or demoted.
- **Data isolation**: every user-owned table (`accounts`, `categories`, `transactions`, `planned_transactions`, `recurring_rules`, `budget_defaults`, `budget_recurring_overrides`, `budget_one_off_overrides`, `user_preferences`) is filtered on `user_id = current_user.id` in every repository query. `account_snapshots` and `recurring_rule_overrides` are scoped via join through their parent FK. `fx_rates` is global. The admin cannot see other users' data.
- **Admin panel**: `/settings/users` — list / add (auto-generated password shown once) / edit (name, is_admin toggle; the email is read-only: a different email is refused with 422 and nothing is saved; no actor may demote themselves and the last admin cannot be demoted, 409; ADR-0134 §11, T-UR29) / reset password / remove (soft-delete + session revoke).
- **Password change**: Settings → Security → Password (`POST /settings/password`) — all users; `GET /settings/password` is the standalone forced-rotation page only (303 to `/settings/security#password` otherwise). Requires current password. Clears `must_change_password` flag; revokes all other sessions of the same user. New password: ≥12 characters, ≤72 bytes, different from the current one. While `must_change_password` is set every other route redirects here (HTMX/JSON get `403 password_change_required`). Details (ADR-0074, historical): length counts Unicode code points and keeps whitespace as typed, the 72-byte cap is bcrypt's truncation point (rejected with a message, never silently truncated), no composition rules or strength meter, and "different from the current" needs only the plaintext the form already carries (no history table; it stops a forced rotation from being completed with the same secret); all failures are reported together per field as a 422. `services/password_change.change_own_password` verifies the current password and hashes the new one **outside** any transaction (bcrypt at cost 12 takes ~250 ms; the SQLite write lock is not held that long), then in one transaction re-reads the user and fails as a stale attempt if the hash changed, writes the credentials (`users`/`update` audit row `password_changed: true`, never a hash), revokes the user's other sessions, and when any were revoked writes one `session`/`delete` row `{event: "password_change_revoke_others", count}`. A failed verify writes one `auth_event`/`create` row `{event: "password_change_failed", reason: "bad_current_password" | "no_password"}` (the `audit_log.operation` CHECK has no `update_failed`; same shape as `login_failed`); a validation-only failure with the right current password writes no row; every row carries IP, user agent, user id and session handle, and passwords and hashes never reach the audit log or logs. Forced rotation is `MustChangePasswordMiddleware`, directly inside `AuthRequiredMiddleware`: HTML `302 /settings/password?next=<path+query>`; HTMX `403 {"error": "password_change_required", "location": "/settings/password"}` plus `HX-Redirect` carrying the `HX-Current-URL` path; JSON (`Accept: application/json` without `text/html`) the same 403 body; `403` not `401` because the caller is authenticated; `next` goes through `safe_next`. Exempt while the flag is set: `/settings/password`, `/auth/logout`, `/static/*`, `/health`, `/health/replication`, `/health/fx`, `/ready`, `/healthz`. The dev bootstrap password cannot be reused (the first rotation needs 12+ characters); the current device stays signed in. **Rehash on login** (operator decision, T-Q313): after a successful verification, if `needs_rehash` (the `$2b$NN$` cost differs from `Settings.bcrypt_rounds`) the hash is replaced at the configured cost with an audit row (`update`, `action='password_rehash'`, no hash); a rehash is not a password change (`must_change_password` untouched, no session revoked), failed verification and passkey logins never rehash, a DB error is logged and the login proceeds. Throttling: §6.2.
- **Schema**: migration `0012_multi_user.sql` extends `users` with `email`, `is_admin`, `must_change_password`, `updated_at`, `deleted_at`; drops the `DEFAULT 1` sentinel on every user-owned FK. Legacy `user_id = 1` data is preserved as the bootstrapped admin's own history. See ADR-0061. <!-- pragma: allowlist secret -->
- **Static-analysis guard**: a CI test parses each repository module's SQL and fails if a SELECT/UPDATE/DELETE against a user-owned table lacks a `user_id` filter.

### 6.10 Deliverables

- All seven v3 ADRs (0032–0037 + 0061) Accepted.
- `docs/plans/v3/` phases 1–4 complete with `✅` on every task.
- Production deployment running at the agreed hostname with Observatory ≥ A+.
- First restore drill logged in `docs/plans/v3/runbooks/restore-log.md`.
- Monthly automated restore drill scheduled.
- Operator captured the `admin_initial_password` into a password manager; admin has logged in, rotated the password, and (optionally) registered at least one passkey.
- Dated go-live entry in `docs/CHANGELOG.md`.

### 6.11 Data-protection quick wins (added 2026-11-04; ADR-0078)

v3-scope hardening ahead of the v4 data-protection design (§7). Tasks T-D54..T-D61 (`docs/plans/v3/phase-5-data-protection/`).

- `/debug/audit-tail` shows audit payloads only for the caller's own rows; other users' rows show metadata only (closes an ADR-0061 isolation gap).
- Every authenticated response carries `Cache-Control: no-store`; logout sends `Clear-Site-Data: "cache", "storage"`.
- Litestream replicas are age-encrypted; one pinned Litestream version across prod and prod-sim.
- Maximum copy age of user data: 37 days (§6.5).
- SQLite `secure_delete = ON`.
- Logs carry no user values: structlog redaction processor; Caddy access log drops query strings; Caddy log rotation 14 days.
- `audit_log.ip` / `user_agent` nulled and ended `sessions` deleted after 90 days.
- `docs/reference/runbooks/data-inventory.md` lists where user data lives, and states plainly what the operator can see in v3.

---

## 7. v4 — Data Protection Scope (added 2026-11-04)

v4 keeps the v3 functional surface and deployment, and makes per-user data **cryptographically** inaccessible to anyone who is not logged in as that user. That includes the admin, the operator at rest, backup holders and infrastructure-credential holders. It also adds the right to be forgotten and data portability. Plan: https://github.com/mtkublin/rising-dough/issues/135. Decisions: [ADR-0079](adr/0079-v4-threat-model-and-data-protection-goals.md) (threat model, option choice), [ADR-0080](adr/0080-v4-envelope-encryption-key-hierarchy-and-sessions.md) (keys and sessions), [ADR-0081](adr/0081-v4-field-level-encryption-scope-and-query-model.md) (columns and queries), [ADR-0082](adr/0082-v4-account-lifecycle-recovery-and-migration.md) (lifecycle and recovery), [ADR-0083](adr/0083-v4-right-to-be-forgotten-portability-and-retention.md) (erasure, export, retention).

### 7.1 Hard requirements

- **R1** Good application security: no regression of v3 controls; defence in depth around key material.
- **R2** No breaking of existing functionality, or an industry-standard workaround documented in the plan (ADR-0081 §7 feature-preservation matrix; ADR-0082 §5 reset semantics).
- **R3** User data is secure and not visible to anyone who is not logged in as that user, malicious actors included (ADR-0079 adversaries A1–A3, A6).
- **R4** Right to be forgotten: irreversible erasure within a stated bound, backups included (ADR-0083).

### 7.2 Encryption

- Per-user envelope encryption. Credentials (password via Argon2id + server pepper; WebAuthn PRF passkeys; a one-time recovery code) wrap a per-user master key. The master key wraps versioned data keys. Fields are encrypted with AES-256-GCM, with AAD binding table, column and owner.
- While a session is live, the master key is wrapped under a per-session key that exists **only in the session cookie**. Revoking the session destroys it.
- Server secrets (`PEPPER`, `ESCROW_MASTER`) live in Scaleway Secret Manager and never in the DB, the backups or Terraform state.
- Encrypted columns: all amounts, account and category names, descriptions, notes, recurring formulas, preference values, passkey labels, and audit payloads of user entities. Plaintext: ids, FKs, dates, enums, flags, currency, colours, timestamps, `users.email` / `name`.
- SQL filters on plaintext metadata. Aggregates, sorting by value and text search run in Python on decrypted rows. Name uniqueness uses per-user blind indexes.
- Performance budget: p95 render time increases by ≤ 50 ms at 20 000 transactions per user.

### 7.3 Account lifecycle

- Existing data is encrypted at the v4.0 deploy under a server escrow key, then **claimed** at the user's next login, at which point the escrow wrap is deleted. New users get a key at their first own-password set.
- A recovery code is shown once at claim. Passkeys are labelled "Signs in and unlocks data" (PRF) or "Sign-in only".
- **Admin password reset restores sign-in, not data.** Data needs the recovery code or a PRF passkey. A user who has neither may "Start fresh", which erases their data.
- Settings → Security gains a Data protection section: key state, unlocking credentials, regenerate recovery code, reset encryption keys, rotate data key, export, delete account.

### 7.4 Right to be forgotten, portability, retention

- **Deactivate** (reversible) vs **Erase** (irreversible). Self-service and admin erasure are both step-up guarded. Deactivated users are auto-erased after 90 days.
- Erasure: sessions and key wraps are hard-deleted (crypto-shred), user-owned rows are hard-deleted, auth audit events are pseudonymized, and the `users` row becomes a tombstone. An erasure ledger, replicated separately, is replayed after any restore so erased users never come back.
- Backups expire within 37 days of erasure (§6.5).
- Self-service JSON export bundle (`budget-planner-export/v1`) alongside the existing CSV / Parquet exports.
- A public `/privacy` page states what the operator can and cannot see, the residual risks and the retention schedule.

### 7.5 Stack changes

- New dependency: `argon2-cffi`. `cryptography` becomes a direct dependency, imported only from `budget_planner.crypto`.
- New infrastructure: Scaleway Secret Manager secrets (verify `pl-waw` availability; fallback is cloud-init file secrets), and a second Litestream-replicated DB (erasure ledger).

### 7.6 Non-goals for v4

- Client-side end-to-end encryption (zero-knowledge server). This is the v5 candidate if active host compromise (ADR-0079 A4) must be closed.
- Protection against an operator who actively modifies the running app during user sessions (A4). Mitigated and disclosed, not prevented.
- Encrypting structural metadata (dates, FK graph, counts).
- Admin-escrowed recovery, email-based recovery, import of export bundles (v4.1 candidate).
- Per-user SQLCipher database files.

### 7.7 Deliverables

- ADR-0079..ADR-0083 Accepted.
- https://github.com/mtkublin/rising-dough/issues/135 phases complete with `✅` on every task.
- No user in `plaintext` state on prod; contract migration released; byte-scan of the live DB finds no plaintext sentinel.
- Restore drill passes with the decrypt canary.
- `/privacy` published; dated v4 go-live entry in `docs/CHANGELOG.md`.

---

## 8. Post-v3 Code-Quality Audit (added 2026-11-06)

This is a read-only audit of the whole repository at a pinned commit, run **after v3 ships**. The plan is in `docs/plans/quality-audit/` (tasks T-Q01..T-Q17).

### 8.1 Outputs

- **Findings register** (`docs/plans/quality-audit/findings.md`). Every issue, vulnerability or bug, with:
  - code location(s) at the audit commit;
  - description and evidence;
  - one best mitigation;
  - severity (Critical / High / Medium / Low);
  - confidence and effort.
- **Prevention pass** (`docs/reference/guards.md`). Starts only after the register is frozen. `CLAUDE.md`, repo skills, agent briefs, ADRs, plans and the lint/test/CI config are audited against the root causes of Critical/High findings, then corrected. Duplicated domain logic is always in scope. Automated guards land in allowlist mode.
- **Remediation backlog** (T-Q2xx). Fixes are executed later and are not part of the audit.

### 8.2 Constraints

- No production code changes during the audit. No dependency changes committed. No access to `data/budget.sqlite`.
- A red-team track (Track H, T-Q18) runs after the security review: white-box exploit attempts on CI/CD and supply chain, isolation between users, authentication, and infrastructure. Only locally on synthetic scratch data, or on a fresh drill with no restored prod data and an explicit operator go per run. Never prod, no outward actions on the real repo or cloud accounts, no DoS. Every finding needs a reproduction.
- Mutation testing (Mutmut, `domain` and `services`) runs as a baseline during the audit. Adopting it as tooling needs its own ADR (next free number) during the prevention pass. It is tracked as a score and is not a CI gate.
- Timing: after v3 ships and after the faster-CI effort (§11), and **before v4 starts**. The audit is a v4 Phase 0 precondition.
- Critical/High remediation of duplicated logic, repository bypass and user-scoping gaps must land before v4 Phase 3 (field encryption).

---

## 9. UI Behaviour Test Harness (added 2026-11-16)

Tests that pin the app's UI behaviour independently of today's markup, built before the Sourdough redesign (§10). Plan: `docs/plans/ui-test-harness/` (T-UT01..T-UT12). Decision: ADR-0106.

### 9.1 Outputs

- **Contract tests** for every route in `app.routes` (status, redirects, `HX-*` headers, CSRF, auth/authz, DB and `audit_log` effects), enforced by a route-coverage meta-test.
- **UI map** (`tests/ui_map/`): semantic names resolved by role, label or documented id. No test asserts on CSS class names or copy outside it.
- **Generated crawler** that activates every control on every page and checks for errors, console errors, failed requests, duplicate ids and horizontal scroll.
- **Journey tests** for every critical flow, on UI-map names only.
- **Feature-parity inventory** mapping every current feature to a page or overlay of the designer's handoff, with gaps decided by the operator.
- The designer's handoff committed under `docs/design/rising-dough-frontend/`.

### 9.2 Constraints

- Tests and docs only. Old templates may gain `id` / `data-testid` hooks where role/label lookups are ambiguous; no other template, CSS or JS change.
- Behaviour is frozen: bugs found become strict `xfail`s with a new task id, not fixes.
- No access to `data/budget.sqlite`.
- Timing: after v3 ships; may overlap quality-audit remediation; must be complete before §10 starts.

---

## 10. Sourdough Redesign (added 2026-11-16)

The whole presentation layer is replaced by the designer's handoff "Rising Dough · Sourdough redesign". Plan: https://github.com/mtkublin/rising-dough/issues/123 (T-UR00..T-UR17). Decision: ADR-0107.

### 10.1 Scope

- Every page, overlay and state of the app rendered from the handoff's markup, CSS, fonts, icons and presentational JS. Existing templates, CSS and presentational JS are not reused and are deleted at the end.
- Behaviour code is kept and adapted: routers, services, filters, HTMX endpoints, `htmx-csrf.js`, `passkeys.js`, CSP and security headers.
- Feature parity with v3. Screens the handoff draws but the app lacks are wired only after their own requirement is added here.
- Light and dark themes, 320–1920 px, keyboard map and command palette as in the handoff. The theme switch (system, light, dark; default system, per browser) ships in the redesign release (ADR-0134 §8).
- Forced password change (reset and direct add), user reset and delete with one-time credential dialogs, invite pages (expired, used, invalid) as drawn; Edit user (name and member or admin; email read-only) is the first item of a member's row menu, before reset and delete; an admin's own row has no menu. Server side: no actor may demote or delete themselves, the last admin can be neither demoted nor deleted, and the email cannot be changed through edit (ADR-0134 §11, ST17; server side in the precondition release, ADR-0148).
- Board values fixed by the designer follow-up 2026-11-23 ([ADR-0151](adr/0151-designer-follow-up-answers-2026-11-23.md)): afford "over" = entry minus what is left (never below 0); credit-limit preview on edit leaves the edited entry out of "before"; re-auth "attempts left" counts down from 5 per minute, password re-check screen only; session device label shows the known part ("Unknown browser · macOS", "Firefox · unknown system", "Unknown device" only when neither is known); Ledger "spent this period" covers the Budget/Today pay-period window; Forecast "+X over N months" runs from today's net worth (as on Accounts) to the last month's projected end balance, and the strip's NOW is that net worth.
- Offline: the offline page and states are in scope. A failed save keeps an open dialog's typed input and shows the offline state; a service worker for failed full page loads is deferred (ADR-0134 §4, ADR-0123).

### 10.2 Non-functional

- Tailwind removed; plain CSS in `@layer`s bundled by `just css` (Python). The dev-only Node toolchain keeps `stylelint`, `pixelmatch` and Playwright. The §3 stack lines were updated at T-UR15.
- WCAG 2.1 AA: axe 0 serious / critical on every page at 375 and 1440 in both themes; 44 px touch targets; reduced motion respected.
- Budgets: CSS ≤ 50 kB gzipped, JS ≤ 30 kB gzipped plus htmx, fonts ≤ 250 kB; LCP < 2.5 s, CLS < 0.1, INP < 200 ms on `/today`, `/ledger`, `/plan`.
- Chromium, Firefox and WebKit (latest two versions).

### 10.3 Constraints

- Backend preconditions (user edit guards, invite data layer and email port, setup-token service, account delete rule, fields the handoff needs) ship in their own release before the migration starts; the migration is frontend work only (ADR-0148), except T-UR36: the backend deltas from the designer follow-up 2026-11-23, first code item on `ui/sourdough`, with their contract tests (ADR-0151 §3).
- Test-first per surface against the §9 harness; contract tests do not change during the migration (behaviour changed by the precondition release updates its contract tests there).
- Visual parity: references rendered in CI from the vendored handoff plus a data overlay (text and value attributes only); 0.1% of pixels plus a cluster cap (ADR-0147).
- Released to prod once, after every surface is migrated and the old frontend is deleted (no mixed chrome, no leftover templates, CSS, JS, Tailwind tooling or dead view-model code), through the ADR-0099 pipeline.
- Timing: after §9 and the quality-audit `[pre-v4-P3]` remediation; before v4 Phase 2. v4 Phase 1 may run in parallel.
- v4 screens (unlock, claim and recovery code, Data protection, `/privacy`, export) are built after the redesign, from its design system.

### 10.4 Non-goals

- New features, IA changes beyond the handoff (ADR-0051 is kept), server-side theme persistence, a JS bundler.

---

## 11. Faster CI (added 2026-11-16)

Shorter CI and local check times without weakening the gates. Plan: `docs/plans/ci-speed/` (T-CS01..T-CS06). Decision: ADR-0108.

### 11.1 Scope

- Parallel tests with `pytest-xdist` (`-n auto`; capped by `PYTEST_WORKERS` for parallel orchestrator agents, and `auto` resolves to 2 workers inside a linked git worktree, ADR-0150 §6), after a random-order run fixes order dependence.
- Orchestrated runs (ADR-0150): item agents commit with `SKIP=pytest-fast` and one tester agent runs the affected tests once per wave; each item passes `scripts/ci/check_item.py` (executable Definition of Done) before merge. Single-agent work keeps the pytest hook as the local gate (ADR-0120).
- Slow-test causes fixed at the source (hashing cost, per-test migrations, sleeps, browser start-up). Redundant-test candidates come from the quality audit (Track F).
- Change-based checks in the inner loop with the tools' own mechanisms: `pre-commit --from-ref` for lint, `pytest-testmon` for tests (full-suite fallback when the diff touches anything testmon cannot see: any non-Python file outside `docs/` and Markdown — templates, static files, migrations, SQL, dependencies, Terraform, scripts, fixtures, CI config — or any `conftest.py`), the mypy incremental cache. Base ref = merge-base with the parent branch (`main` for feature branches, the main work branch for orchestrator items).
- CI caches for mypy (uv cache already on).

### 11.2 Constraints

- The full suite with the 90% coverage gate runs at PRs to `main` and release (GitHub `ci.yml`). Locally the gate is the pre-commit hooks: the pytest hook runs the testmon-selected tests across the whole suite, or the full suite when a change is invisible to testmon. No local full `just ci` is required (ADR-0120).
- `mypy --strict` stays whole-repo.
- Prefer existing tools and plugins to custom selection logic.
- Targets: GitHub `ci` job under 2 min; local `just ci` at least 3× faster; pre-commit on a small diff under 15 s.
- Timing: after v3 ships, before the quality audit pins its commit.

---

## 12. Savings Goals + Sourdough Starter (added 2026-11-17; scoped 2026-11-18)

Two features in two releases: savings goals first (useful on their own), then a sourdough-starter layer that rewards good money habits. Plan: https://github.com/mtkublin/rising-dough/issues/163 (T-GS00..). Decisions: [ADR-0124](adr/0124-savings-goals-envelopes-and-net-worth.md) (goals), [ADR-0125](adr/0125-sourdough-starter-rules.md) (starter), [ADR-0126](adr/historical/0126-gamification-design-handoff.md) (designer handoff), [ADR-0123](adr/0123-frontend-stays-server-rendered-no-spa-framework.md) (stack). Designer brief: `docs/design/gamification-brief.md`. Designer handoff: `docs/design/rising-dough-goals-starter/` ([ADR-0129](adr/historical/0129-goals-starter-handoff-vendored-standalone.md)).

### 12.1 Savings goals (release 1, ADR-0124)

- **G1.1** Two goal kinds, strictly per user: **envelope** (progress = Σ allocations) and **net worth** (progress = `services.fortune` `net_base`). Fields: name, target amount, currency (default base; immutable), deadline, colour (category presets), optional note, manual sort order. Kind is immutable.
- **G1.2** Deadline optional for envelopes; **required** for net-worth goals and at most today + 60 months.
- **G1.3** Envelope **allocations** earmark part of a real asset account's balance; balances do not change. Dated event ledger (allocate +, release −), editable and soft-deletable with audit. One goal may draw from several accounts and currencies; liability accounts rejected (422).
- **G1.4** `free = balance − Σ allocations` per account. An allocate that would make `free < 0` is rejected (422); a release beyond the goal's allocation on that account is rejected.
- **G1.5** Spending below the allocations is **flagged, never auto-changed**: the account shows "over-allocated by X", affected goals show **unbacked**.
- **G1.6** Progress converts to the goal currency at the latest cached FX rate.
- **G1.7** Projection: net worth reads the fortune forecast (F5.2) at the deadline month (projected vs target, on track / behind, monthly gap). Envelope with deadline: required per month = remaining ÷ months left, on track if the trailing 90-day net allocation pace meets it. Envelope without deadline: ETA from that pace, or "no recent saving".
- **G1.8** **Reached** is derived and reversible. The first reach is persisted (`first_reached_at`). **Archive** hides a goal; for an envelope it releases the remaining allocations (audited). Target, deadline, name, colour and note are editable (audited). No limit on goal count.
- **G1.9** UI: **Plan → Goals** tab (list, detail, new/edit, allocate, release, archive); `/today` goals card (top 3 by order); `/accounts` shows allocated / free and the over-allocated flag.
- **G1.10** "Can I afford it?" (ADR-0056 §3) additionally **warns** when the amount exceeds the total free balance of asset accounts (base currency). Left-per-day is unchanged.
- **G1.11** Balances, budget, forecast and analytics are not affected by allocations.

### 12.2 Sourdough starter (release 2, ADR-0125)

- **S1.1** A starter whose **health (0–100)** is derived at render time from fading feed events plus state signals: saving week (10 / 14 d), check-in day (5 / 7 d), accurate reconcile within 1 % (8 / 30 d, at most one per ISO week across accounts), all accounts reconciled within 30 d (state, 8), nothing overdue with 3-day grace (state, 8), fiscal period within total budget (15 / 30 d), fiscal-period net-worth growth at equal FX (12 / 30 d), setup milestones (10 / 14 d), achievements (30 / 30 d), goal reached (40 first, 20 later / 30 d), welcome (10 / 7 d). Within-budget and net-worth growth need check-in days on ≥ 50 % of the period. After a gap of ≥ 7 days without events, events in the next 7 days count × 1.5. Tuning from simulation ([ADR-0128](adr/0128-starter-tuning-from-simulation.md)); constants in one module.
- **S1.2** States: dormant (no event for 14 days), sleepy < 25, bubbly 25–54, rising 55–84, overflowing ≥ 85 and only while a saving-week or goal-reached feed is live (otherwise capped at rising). A state drops only once health is 8 below its threshold. No death, no negative events; any event ends dormancy ([ADR-0128](adr/0128-starter-tuning-from-simulation.md)).
- **S1.3** Check-in: a day counts if it has a user ledger entry with that operation date or a "nothing to log" check-in for it, recorded at any time (points follow the fade). A "nothing to log" day counts only with a real ledger entry dated in the 14 days up to it. Check-ins can be undone.
- **S1.4** Within-budget compares the period's **total** expenses with the sum of per-category caps, using a write-once **per-category baseline**: a raise to a category's budget after the period started does not count (`min(baseline, final)`), and a budget for a category that had none counts up to that category's spending (`min(final, spent)`). A new user's first month can be met ([ADR-0128](adr/0128-starter-tuning-from-simulation.md) §4).
- **S1.5** 14 one-time milestones, persisted (deleting the source row does not revoke them): first account, own category, ledger entry, recurring rule, planned payment, budget, reconciliation, goal, allocation, passkey; first goal reached, first period within budget, first no-spend check-in, four consecutive healthy weeks.
- **S1.6** Existing users at launch: already-satisfied milestones unlock retroactively with original dates and 0 points, plus one welcome feed.
- **S1.7** **Bakery shelf**: one loaf per goal ever reached (goal colour), kept when the goal is archived.
- **S1.8** UI: `/today` starter card (state, name, recent feeds, check-in); header badge on every page linking to the starter detail drawer (milestones, feeds; ADR-0129); the badge animates on any feed; milestones toast; routine feeds do not toast.
- **S1.9** Preferences: "Show the starter" (default on; hides card, badge and toasts; goals and the shelf stay; state keeps computing) and the starter's name (default **Levi**, ADR-0129).
- **S1.10** Amends F2.5: a reconcile with zero delta records an `account_snapshots` row (`note = 'reconcile snapshot'`) and says "Already in sync" instead of failing.

### 12.3 Non-functional and constraints

- After the §10 redesign ships; order against v4 is open. The schema is v4-ready either way: `goals.name`, `goals.target_amount`, `goals.note`, `goal_allocations.amount` and `budget_period_baselines.amount` are encrypted columns under §7.2, with `goals.name_bidx` as a blind index. If they land before v4 Phase 3 they join T-E08 / T-E09 / T-E12.
- No background jobs: all state is derived at render from data, except persisted milestones, check-ins, budget baselines, starter UI bookkeeping and first-reach timestamps.
- UI is built only from the designer handoff (ADR-0126): goals and starter screens from `docs/design/rising-dough-goals-starter/` (delivered 2026-11-19, ADR-0129), shared chrome from `docs/design/rising-dough-frontend/`. Backend tasks are not gated on it; UI tasks are.
- Animation: CSS, inline SVG and the Web Animations API; `transform` / `opacity` only; `prefers-reduced-motion` respected; no Lottie, Rive, GIF or video; §10.2 budgets hold.
- The starter compute on every full page stays within the §10.2 render budgets and the v4 p95 budget.

### 12.4 Non-goals

- Shared or household goals; recurring or automatic allocations; goals linked to whole accounts; tagging transactions to goals.
- Starter levels or growing jars, leaderboards, social sharing, push or e-mail notifications, sound.
- Resetting the starter or its milestones.
