# Changelog

One line per release tag, newest first (format guarded by `tests/architecture/test_changelog_format.py`).

- 2026-12-09 v3.4.2: post-v3.4.1 maintenance and Upcoming follow-ups: maintenance trunk PR #531 (Plan and Upcoming fixes: archived categories refused on new recurring rules and entries (#417), pay-period boundary and forecast rows (#428, #429, #430, #431, #432, #534), Plan analytics month on the pay-period window (#394), focus returned to the trigger after dialogs (#427), Today and Ledger skip and promote wording, dates and focus (#433, #537), Ink focus ring on the date-picker icon (#535), Crawl year picker relative placeholders (#400), Firefox and WebKit e2e in pr-gate (#127); ops: stale demo-build recipe removed (#318), `just seed-demo-user` (#373), repo check on pull_request_target (#525), adr-number leaves test fixtures alone (#520), host journald cap and apt cleanup (#526), declared prod disk autoremove and disk warning at 75% (#544), read-only host diagnostics bundle (#527, #398), drill lint off the critical path (#502)); PR #550: Upcoming shows promoted recurring and planned rows at the transaction's date (#549, F3.2/F3.12c), Plan › Rules footer note removed (#546), Ledger › Recently deleted lists ended and deleted rules with rule restore (#547, F3.5/F3.13e/F3.13f), Plan › Rules ended-rules disclosure replaced by a link (#548); no migrations.
- 2026-12-09 v3.4.1: post-v3.4.0 fixes: Plan › Rules colours every category incl. custom hex and formula-source hues (#539); Plan rules tab without the count (#540); Ledger › Upcoming formula disclosure removed, derivation lives in Plan › Rules (#541, F3.12e); a day-of-month edit keeps already-promoted slots in Upcoming at the transaction's date and re-anchors next_due (#542, F3.2/F3.8); no migrations.
- 2026-12-09 v3.4.0: Ledger > Upcoming replaces the Planned and Recurring views (range windows, overdue pinned, paid-by linking, skip/undo, formula amounts) and Plan > Rules (#474), backend (#506) and UI (#508); also mail IAM (#518) and real domain-scoped TEM permission sets (#532), shifted-clock test fix (#507, #524), Upcoming font preload and tab-strip fixes, ADR-0171 accepted (#522), docs (#519); no migrations.
- 2026-12-08 v3.3.4: release drill fails closed when its stages are skipped (#475); first release on the ADR-0177 CI shape, contains v3.3.3; no migrations.
- 2026-12-08 v3.3.3: CI shape (ADR-0177): one pr.yml with the single required pr-gate, sharded pytest and e2e sharded from real timing data with per-test e2e packing and a `just shard-data` generator (#461, #469), drill only at release inside release.yml (lean, always torn down), shifted clock on main push and nightly, shared drill and setup actions with the DRY guard G35, heavy-lock signal fix in scripts/ci (#470); one app fix (startup no longer exits when a setup token is set and no admin exists, explore drills), no migrations. Not deployed: its release drill skipped every stage (fixed in v3.3.4).
- 2026-12-07 v3.3.2: payday fixes: the period resets on the planned payday (ADR-0176) and forecast rows are pay periods with a netted planned budget; unpromoted items due today counted; recurring skip/promote tied to the occurrence date with confirms; no migrations.
- 2026-12-07 v3.3.1: host monitoring and hardening (/health/host endpoints, image prune and low-disk guard, probe hardening), drill recovery tooling, UI follow-ups and the docs diet; no migrations.
- 2026-11-28 v3.3.0: Rising Dough UI redesign (ui/sourdough) released: new shell, dialogs, pages and accepted visual baselines (ADR-0154); polish and release docs.
- 2026-11-24 v3.2.1: Undo reload waits for in-flight htmx requests (T-Q317), plus CI and docs follow-ups; no migrations.
- 2026-11-23 v3.2.0: backend preconditions for the redesign (ADR-0148): user edit guards, invites data layer and no-op mail port, setup-token service, migrations 0019 and 0020.
- 2026-11-23 v3.1.3: security follow-ups release (PR #50).
- 2026-11-23 v3.1.2: forecast query-budget test made independent of the wall clock (T-Q310).
- 2026-11-23 v3.1.1: compose upgrade-in-place fix: network renamed edge to edge_v2 after the v3.1.0 prod release failed (T-Q305).
- 2026-11-22 v3.1.0: quality remediation release (remediation/quality); the prod release failed on a compose network change and was fixed in v3.1.1.
- 2026-11-19 v3.0.8: prod VM replaced onto the l_ssd root volume with a drain, restore verified and no rows lost (T-D158, T-D143).
- 2026-11-19 v3.0.7: drain-capable host agent shipped in place (T-D158 release A).
- 2026-11-19 v3.0.6: drain, restore guard and Tailscale key rotation on VM replacement (T-D156, T-D157); failed safely at the drain, prod stayed on v3.0.5.
- 2026-11-18 v3.0.5: domain audit rows record owner and actor (T-D145, ADR-0122).
- 2026-11-18 v3.0.4: health routes answer HEAD like GET for the uptime monitor (T-D146).
- 2026-11-18 v3.0.3: GET /health/replication and a second uptime monitor (T-D144, ADR-0119).
- 2026-11-18 v3.0.2: Litestream replication fix, generation reset and replication writing again (T-D136); WebAuthn settings verified.
- 2026-11-18 v3.0.1: first prod release through the host agent: one approved terraform apply, in-place update, nonce CSP sent (T-D129f, T-D132).
- 2026-11-17 v3.0.0: v3 deployment pipeline release; did not reach prod (tag rule and ref-guard path fixed in v3.0.1).
- 2026-10-30 v1.1.0: recurring stop date as a first-class form field (ADR-0063) and Rising Dough overlay restyle.
- 2026-10-28 v1.0.0: first tagged release: planning, ledger, accounts and budget app with monthly summary averages (T-133, ADR-0049).
