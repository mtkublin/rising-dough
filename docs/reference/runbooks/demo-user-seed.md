# Runbook: seed a Demo user with the demo data (T-MT04, T-MT05)

**Operator-run, logged exception (e) of ADR-0099.** Copies the tracked `data/demo.sqlite`
into an existing, empty user of the prod DB (the Demo user), once. An agent never runs it:
it writes to prod, so it needs an explicit in-session go from the operator.

Module `budget_planner.db.demo_seed` (in the image; `just seed-demo-user` wraps it for
scratch DBs). It migrates a temp copy of the source (the demo DB is at migration 0011),
writes through the repositories in one transaction, never writes to the source, and refuses
unless the target user owns no data beyond its two system categories (soft-deleted rows
count; no force flag). Rows get the copy time as `created_at` (snapshot `taken_at` is kept); `last_promoted_date` and the
promoted stamp on rule overrides are not restored.

## Preconditions

- Prod runs a release containing the module:
  `ssh operator@budget-planner-prod "docker exec budget-planner-app python -m budget_planner.db.demo_seed --help"`.
- The Demo user exists, is live and empty (admin panel, `user-admin.md`); its email is `<demo-email>`.
- Explicit in-session operator go.

## Steps

1. **Backup first** (the `restore.md` manual backup; note the printed path and `ok` in #374):
   `ssh operator@budget-planner-prod "docker exec budget-planner-app python -c \"import os,sqlite3,datetime as d; t=d.datetime.now(d.UTC).strftime('%Y%m%dT%H%M%SZ'); os.makedirs('/data/backups',exist_ok=True); p='/data/backups/budget.db.manual-'+t; s=sqlite3.connect('/data/budget.db'); b=sqlite3.connect(p); s.backup(b); b.close(); s.close(); print(p, sqlite3.connect(p).execute('PRAGMA integrity_check').fetchone()[0])\""`
2. **Count the operator's rows** (compare after the run):
   `ssh operator@budget-planner-prod "docker exec budget-planner-app python -c \"import sqlite3; c=sqlite3.connect('file:/data/budget.db?mode=ro', uri=True); print(c.execute('SELECT (SELECT count(*) FROM accounts WHERE user_id=<operator-id>), (SELECT count(*) FROM transactions WHERE user_id=<operator-id>)').fetchone())\""`
3. **Copy the demo DB** over the tailnet into the container, and compare checksums:
   `scp data/demo.sqlite operator@budget-planner-prod:/tmp/demo.sqlite`,
   `ssh operator@budget-planner-prod "docker cp /tmp/demo.sqlite budget-planner-app:/tmp/demo.sqlite"`,
   then `shasum -a 256 data/demo.sqlite` against
   `ssh operator@budget-planner-prod "docker exec budget-planner-app sha256sum /tmp/demo.sqlite"`.
4. **Dry run** (writes nothing; runs the empty-user check, prints per-table counts):
   `ssh operator@budget-planner-prod "docker exec budget-planner-app python -m budget_planner.db.demo_seed --db /data/budget.db --source /tmp/demo.sqlite --email <demo-email> --dry-run"`
   Expected: accounts 10, categories 24, transactions 616, planned_transactions 2,
   recurring_rules 34, recurring_rule_overrides 5, budget_defaults 13,
   budget_recurring_overrides 1, budget_one_off_overrides 26, account_snapshots 60,
   user_preferences 1. If it refuses (`target user already owns data (...)`), **stop** and
   record the named tables in #374; no manual cleanup without a separate go.
5. **Real run**: the same command without `--dry-run`. Exit 0 and the same counts; a failure
   rolls back and writes nothing.
6. **Verify**: re-run step 2 (operator counts unchanged); log in as the Demo user on the
   public URL (Today and the ledger show the demo accounts); a second real run must refuse
   (`transactions=616 ...`). Post the per-table counts in #374.
7. **Cleanup**: `ssh operator@budget-planner-prod "docker exec budget-planner-app rm /tmp/demo.sqlite; rm /tmp/demo.sqlite"`
   (container copy, then VM copy). Delete the step 1 backup after verification, within the
   37-day copy ceiling (ADR-0078 §4):
   `ssh operator@budget-planner-prod "docker exec budget-planner-app rm /data/backups/budget.db.manual-<ts>"`.

## Rollback

A failed run changes nothing (one transaction). To undo a completed run, restore the step 1
backup with `restore.md`; that discards every write made since.

## Local rehearsal (scratch DBs only)

Create an empty user under `just dev --db=/tmp/scratch.sqlite`, then
`just seed-demo-user --db=/tmp/scratch.sqlite --source=data/demo.sqlite --email=<email> --dry-run`.
The recipe requires `--db`; the module refuses the checkout's own `data/budget.sqlite`.
