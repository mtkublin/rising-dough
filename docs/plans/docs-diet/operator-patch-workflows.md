# Operator patch: workflow path references (T-DD04)

The push token has no `workflow` scope, so DD04 did not edit `.github/**`. Apply the edits below in one commit (every hit of `rg --hidden -n 'docs/plans/v3/runbooks|quality-audit/prevention' .github`), then do the final step.

Shortcut for the whole patch plus the final step:

```sh
perl -pi -e 's{docs/plans/v3/runbooks/}{docs/reference/runbooks/}g' \
  .github/workflows/key-expiry.yml .github/workflows/restore-drill.yml \
  .github/workflows/README.md .github/workflows/litestream-plaintext-cleanup.yml \
  .github/workflows/terraform.yml
git mv docs/plans/v3/runbooks/restore-log.md docs/reference/runbooks/restore-log.md
```

Also, in the same commit, delete the three "Transition (DD04)" entries (`docs/plans/v3/runbooks/{disaster-recovery,drill,key-rotation}.md`) from `REFERENCE_ONLY_DOCS` in `tests/unit/deploy/test_drill_gate_skip.py`, and change `DOCS_CONSUMED_BY_PIPELINE` in `scripts/ci/drill_gate_skip.py:23` to `("docs/reference/runbooks/restore-log.md",)`.

## `.github/workflows/key-expiry.yml`

```diff
@@ line 5
-# expires in fewer than 30 days. Rotation: docs/plans/v3/runbooks/key-rotation.md.
+# expires in fewer than 30 days. Rotation: docs/reference/runbooks/key-rotation.md.
@@ line 90
-              + "\n\nRotate per `docs/plans/v3/runbooks/key-rotation.md` "
+              + "\n\nRotate per `docs/reference/runbooks/key-rotation.md` "
```

## `.github/workflows/restore-drill.yml`

```diff
@@ line 547
-              --body "Append-only log of restore drill results, one comment per run (T-D41). Posted by restore-drill.yml; do not close. Format: docs/plans/v3/runbooks/restore-log.md.")"
+              --body "Append-only log of restore drill results, one comment per run (T-D41). Posted by restore-drill.yml; do not close. Format: docs/reference/runbooks/restore-log.md.")"
```

## `.github/workflows/README.md`

```diff
@@ line 53
-Runbook: `docs/plans/v3/runbooks/drill.md`.
+Runbook: `docs/reference/runbooks/drill.md`.
```

## `.github/workflows/litestream-plaintext-cleanup.yml`

```diff
@@ line 65
-            --restore-log docs/plans/v3/runbooks/restore-log.md "${flags[@]}" \
+            --restore-log docs/reference/runbooks/restore-log.md "${flags[@]}" \
```

## `.github/workflows/terraform.yml`

```diff
@@ line 643
-          echo "::error::the replaced prod VM did not converge or did not restore the database; no automatic rollback. Follow docs/plans/v3/runbooks/disaster-recovery.md and deploy.md (Releases that replace the VM)."
+          echo "::error::the replaced prod VM did not converge or did not restore the database; no automatic rollback. Follow docs/reference/runbooks/disaster-recovery.md and deploy.md (Releases that replace the VM)."
```

## Final step

After applying: `git mv docs/plans/v3/runbooks/restore-log.md docs/reference/runbooks/restore-log.md` in the same commit (the cleanup workflow writes the log there; the two `restore-log.md` lines above and the `restore-log.md` links in `docs/reference/runbooks/*.md` already point at the new location only after this move: update those links from `../../plans/v3/runbooks/restore-log.md` to `restore-log.md`).

The same commit also moves the restore-log references that name the old path, verified with `rg -n 'restore-log'`: `docs/requirements.md:419` (plain path), `docs/adr/0112-prod-gated-litestream-plaintext-cleanup.md:22` (plain path), `docs/adr/0121-drill-gate-skip-for-non-deploy-prs.md:42` (plain path), and `docs/reference/runbooks/disaster-recovery.md:130` (relative link becomes `restore-log.md`). Each `docs/plans/v3/runbooks/restore-log.md` there becomes `docs/reference/runbooks/restore-log.md`. Historical mentions in ADR bodies that describe past state (for example `docs/adr/0121-drill-gate-skip-for-non-deploy-prs.md:38`) are left as written.
