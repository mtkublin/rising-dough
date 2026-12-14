# ADR-0192: Guide State, Step Completion Derived From User Data, and the On-Demand Overlay Client

- **Status**: Proposed (draft; numbered at merge with `just adr-number`). The run marks it Accepted before the PR is ready, on the operator's pre-approval of 2026-12-11 ("Run accepts it"), if it matches the decisions in #225 and #321; a new alternative or a security-model change becomes an operator question instead.
- **Date**: 2026-12-14
- **Relates to**: [ADR-0123](0123-frontend-stays-server-rendered-no-spa-framework.md) (no SPA), [ADR-0113](0113-csp-compatible-frontend.md) (CSP), [ADR-0143](0143-htmx-event-and-error-flash-contract.md) (HX events), [ADR-0160](0160-numbered-sql-migrations-frozen-checksums-fk-off-no-drop.md) (migrations), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md) (purity), [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md) §7-§8, [ADR-0027](0027-frontend-toolchain-hardening.md) (budgets), [ADR-0190](0190-starter-badge-state-cache.md) (starter badge), [ADR-0191](0191-whats-new-release-notes.md) (what's new)
- **Tasks**: #321 (T-UG02), plan `guide`, Feature #225

## Context

The user guide (#225) walks a user through 12 setup steps on the real pages, and adds a page tour for every signed-in page, tab and view plus four overlays. Three choices cross modules and are costly to reverse: where per-user progress lives, how a step becomes done, and how the card, ring, pins and spotlight run in a server-rendered app with a strict CSP. The product rules (steps, copy, who sees what) belong to `docs/requirements.md`; this ADR records only structure.

Facts: ADR-0123 rules out an SPA; ADR-0113 allows no inline script, no `hx-on`, `allowEval: false`, `script-src 'self' 'nonce-...'`; ADR-0143 names the server-emitted HX events in `web/htmx.py`; the starter (#163) shows a badge and a milestone toast through `web/starter_view.py` (`badge_response`). The 3.8.0 and 3.8.1 decisions are final; the guide adapts to them.

## Decision

### 1. Storage: tables, not preferences

Migration `0024_guide.sql` (number pre-assigned for #331) adds the tables below, all user-scoped, written only through repository helpers (audited, ADR-0019 and ADR-0022), plaintext metadata with no user-entered text:

- `guide_state(user_id PK, status, current_step, scope, version, welcome_seen_at, reoffer_dismissed_version, started_at, finished_at, updated_at)`. `status` is one of `not_started`, `in_progress`, `paused`, `finished`, `dismissed` (a guide the user stops sets `dismissed`); `scope` is the whole guide or one chapter; `version` is the `GUIDE_VERSION` the user started or finished. `chapter_done` is a transient display result, never persisted; at a chapter end the service persists `paused` so resume continues at the next chapter.
- `guide_steps(user_id, step, status, done_at, reason, tasks_json)`, unique `(user_id, step)`. `status` is one of `todo`, `done`, `skipped`, `unavailable`; `reason` records why a step is done (derived, skipped); `tasks_json` holds the ticked sub-tasks of a step.
- `guide_tours_seen(user_id, tour_id, seen_at)`, unique `(user_id, tour_id)`: a table and not a column on `guide_state`, because the set grows with the catalogue and `reset tours` and `tours seen n of N` are plain row operations. "Page tours on first visit" is a per-user preference (a `user_preferences` key): it is a setting the user toggles in Settings, not progress.

Rejected: **`user_preferences` keys for progress.** Preferences are flat key/value text with no per-step unique row, no status vocabulary, no `done_at` or `reason`; step state would be parsed JSON in one value, unqueryable, with lost-update races between tabs.

### 2. Completion is derived, then persisted monotonically

- `domain/guide.py` holds `GUIDE_VERSION` (starts at 1), the step and tour catalogues and the rules. A rule is a pure function of a frozen `GuideFacts` snapshot (counts and flags only): no I/O, no clock (ADR-0021, G22).
- `services/guide.py` builds `GuideFacts` by calling existing services (accounts, categories, recurring rules, entries, budgets, starter), never another module's repository and never new SQL over their tables. It evaluates the rules on card render and after writes, and persists the result in one `db_transaction`.
- A rule that is true once marks the step done and it stays done: deleting the account later does not un-tick the step. Nothing set up is ever undone by the guide.
- Steps with no data trace are explicit tasks, not guesses: tour steps tick on `next`, step 1's `keep these` is its own task, and the theme choice is a record-only POST (no server theme preference). These are the only client-initiated completions; each is a small POST that validates the step id and writes through the service.

Rejected: **explicit client calls for every step.** A user who did the thing another way (import, another tab, an earlier session) would not be ticked, and a script could tick steps without doing the work.

### 3. Version and re-offer

- Users existing at the migration get `welcome_seen_at` set: no welcome pop-up; the guide is reachable from Settings and the help menu with done steps ticked from their data.
- `GUIDE_VERSION` starts at 1 and is bumped when a step catalogue entry changes. A user who finished at an older version sees one notice on Today that runs only the changed steps; `not now` stores `reoffer_dismissed_version`, and the notice stays hidden until the version changes again (UG7).
- A pinned test hashes the step catalogue and fails when it changes without a `GUIDE_VERSION` bump (#353).

### 4. Tours

The tour catalogue in `domain/guide.py` is keyed by page id (route plus tab or view) and by overlay id (starter drawer, paid by existing, new entry kinds, send feedback). Each tour has its pins (target `data-guide-pin`, line) and a role or starter condition: members never get the users tour; with Levi hidden the starter pins drop out. Seen tours are stored per user (decision 1).

### 5. Refresh of the card

The card is a server-rendered fragment, `GET /guide/card`. HTMX refetches it (`hx-trigger` with `from:body`) on the ADR-0143 stale events `ledger-stale`, `balance-stale`, `budget-stale`, `settings-categories-stale` and `today-stale`, on the starter's `starter-changed`, and on one new event `Event.GUIDE_CHANGED` (`guide-changed`) registered in `web/htmx.py` and emitted by the guide's own POSTs. No polling, no client-side completion logic.

### 6. Starter coexistence

While the card is shown, `/starter/badge` (`badge_response` in `web/starter_view.py`) returns no milestone toast for a milestone fed during a guide step; the card renders the fed line instead, so the user gets one message, not two. The hold-back is one condition in `starter_view.py` reading the guide state through `services/guide.py`. The starter's art and rules are unchanged.

### 7. The overlay client

- Two ES modules: `guide.js` (card, ring, pill) and `guide-spotlight.js` (fade, cut-outs), same-origin static files. `base.html` has no script tag for them. `rd/js/lazy.js` (3.8.1, #697) loads them, once, with its `?v=` query, when a guide step or page tour is first shown. The trigger is lazy.js's existing page-scan: it looks for a hook selector (`ON_PAGE`) on `document` at load and on every `htmx:load`, so a card or tour that arrives by a swap also loads them. The guide adds one `data-guide-*` hook selector for `guide.js` to that list (`guide-spotlight.js` is imported by `guide.js` on first ring or pin), and a held first tap uses lazy.js's existing hold-and-replay. A page with no card and no tour never fetches them.
- Event delegation on `data-guide-*` hooks (HTMX-swapped content needs no rebinding); positions set through CSSOM (`element.style.setProperty`), no inline `style` attribute in markup; no `hx-on`, no inline script, no `eval`.
- Budget: guide JS is at most 8 kB gzip (`gzip -9`, both modules together), checked in bytes by a size guard. It sits outside the base-loaded 40 kB budget (§10.2, owned by #697) because `lazy.js` loads it only when the guide is first shown. ADR-0027 Lighthouse budgets are unchanged.

### 8. CSP impact (ADR-0113)

None, and no header change is needed. The modules are same-origin files under `script-src 'self' 'nonce-...'`; there is no inline script, no `unsafe-inline`, no `unsafe-eval`, no new host, and CSSOM style writes need nothing new in `style-src`. The charter's `csp-headers` pre-approval is therefore not used.

### 9. Guide impact for future work

Operator decision 2026-12-11 (full enforcement); each rule with its check:

1. A guard enumerates pages, tabs and views from the router `Literal` types (`ViewKind`, `PlanTab`, `TabKind`), the full-page routes and an overlay registry, and fails on one without a tour (#353).
2. A pin test renders every catalogue pin's page and fails when its target is missing (#353).
3. A `Guide impact` field (none, tour-update, new-tour, new-step) on the task and feature issue forms, required by `just issue-check` for UI work (#600).
4. A PR check: a change under `templates/pages/**` needs a catalogue change or a `Guide-Impact: none - <reason>` trailer (#601).
5. The designer skill and `docs/design/handoff-template.md` require a tour board with every new page (#601).
6. The step catalogue hash is pinned to `GUIDE_VERSION` (#353).

## Consequences

- Three new tables and a migration with its down script (ADR-0160); guide state is queryable per user and per step.
- Every UI-facing change now carries a guide impact: a tour entry per new page. That friction is intended.
- A new step rule needs a fact in `GuideFacts`, built where the owner service lives.
- A guide JS failure does not break the app: the card is server-rendered and readable without the modules; the ring and pins are enhancement.
- Data protection: rows hold step ids, statuses and timestamps only, no amounts or names.

## Alternatives

- **`user_preferences` keys** (decision 1) and **client-ticked steps** (decision 2).
- **A third-party tour or spotlight library**: a new dependency, over the JS budget, against ADR-0123.
- **Guide `<script type="module">` tags emitted by `base.html` on guide responses**: rejected; 3.8.1 #697 moved non-critical modules out of `base.html` into `rd/js/lazy.js`, and the guide follows that rule.
- **Inline scripts**: refused by ADR-0113.
- **Polling for card state**: refused; the ADR-0143 events already say when data changed.
