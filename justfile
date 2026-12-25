# Budget Planner — developer commands.
# Discoverable via `just --list`.

# just is the task runner: every developer command is a recipe, one entry point for
# local use and CI (ADR-0016, historical).
set shell := ["bash", "-cu"]
set dotenv-load := true

# --- environment -----------------------------------------------------------

# Install runtime + dev deps from the pinned uv.lock, install pre-commit
# hooks + Node dev toolchain. `--frozen` fails if the lock drifts from
# pyproject.toml so local installs mirror CI exactly (T-D12).
install:
    uv sync --frozen --group dev
    uv run pre-commit install --install-hooks
    npm ci

# Install only the pre-commit hooks (no dependency sync).
install-hooks:
    uv run pre-commit install --install-hooks

# --- dev loop --------------------------------------------------------------

# Run FastAPI with hot reload. Binds 127.0.0.1 per ADR-0005.
#
# Optional flag: --db=<path> switches BUDGET_DATABASE_URL to the given
# SQLite file. Default is data/budget.sqlite, the local dev DB (see
# CLAUDE.md "Databases"). Examples:
#   just dev                              # local dev DB
#   just dev --db=data/demo.sqlite        # demo DB
#   just dev --db=/tmp/scratch.sqlite     # ad-hoc throwaway
dev *args:
    #!/usr/bin/env bash
    set -eu
    DB_PATH=""
    for a in {{args}}; do
      case "$a" in
        --db=*) DB_PATH="${a#--db=}" ;;
        *) echo "[dev] unknown arg: $a" >&2; exit 2 ;;
      esac
    done
    if [ -n "$DB_PATH" ]; then
      export BUDGET_DATABASE_URL="sqlite:///$DB_PATH"
      echo "[dev] BUDGET_DATABASE_URL=$BUDGET_DATABASE_URL"
    else
      echo "[dev] using default DB (data/budget.sqlite — local dev DB)"
    fi
    echo "[dev] open http://localhost:8000 (passkeys do not work on an IP address)"
    uv run uvicorn budget_planner.web.app:app \
      --reload --host 127.0.0.1 --port 8000

# Shortcut for the anonymized, tracked demo DB (data/demo.sqlite).
dev-demo:
    just dev --db=data/demo.sqlite

# ONE-TIME prod DB seed, done; kept as a record (ADR-0099 exception d; runbook docs/reference/runbooks/prod-db-seed.md).
# Reads data/budget.sqlite (read-only snapshot) and overwrites the prod VM DB. Needs --yes-i-own-prod-data.
prod-db-seed *args:
    @echo "################################################################"
    @echo "# WARNING: copies your LOCAL DB onto the PRODUCTION VM.        #"
    @echo "# One-time operation. Requires explicit in-session user go.    #"
    @echo "################################################################"
    bash scripts/prod_db_seed.sh {{args}}

# Build the rd CSS bundle (static/rd/css/app.bundle.css from main.css imports). No Tailwind, no Node (ADR-0107 section 4).
css:
    uv run python scripts/build_css_bundle.py

# Visual regression in the pinned Playwright container (ADR-0027 amendment 2026-11-22, T-Q251).
# Needs docker (macOS devs: Docker Desktop). Baselines are Linux-only; never generate them on the host.
# Keep the image in step with .github/workflows/visual.yml (tests/architecture/test_visual_image_pin.py).
visual_image := "mcr.microsoft.com/playwright/python:v1.64.1-noble@sha256:330d401ae23c905896a0c26c66c36fc971b621519e7b11b435a8328d7bf6e031"

visual:
    docker run --rm --ipc=host -e CI=1 -v "$PWD":/work -w /work {{visual_image}} bash scripts/ci/visual_in_container.sh

# Regenerate tests/visual/__snapshots__/ inside the container after an intentional UI change.
visual-update:
    docker run --rm --ipc=host -v "$PWD":/work -w /work {{visual_image}} bash scripts/ci/visual_in_container.sh update

# Render tests/visual/reference/ from the overlaid designer handoff in the pinned container
# (ADR-0147 section 1; never on the host, never committed). Optionally one surface.
visual-reference *surface:
    docker run --rm --ipc=host -v "$PWD":/work -w /work {{visual_image}} bash -c 'pip install --quiet --break-system-packages "uv==0.11.2" && export UV_PYTHON_PREFERENCE=only-system && uv sync --group dev --frozen && uv run python -m tests.visual.handoff "$@"' _ {{surface}}

# Run the e2e journeys on Chromium (ADR-0106 §4). Extra args pass through
# (paths, -k, later --target=...). Optional locally: e2e runs on GitHub
# (e2e.yml, pinned Playwright container) on every PR, T-Q297.
test-e2e *ARGS:
    uv run pytest tests/e2e --no-cov --override-ini="addopts=-ra --strict-config --strict-markers" {{ARGS}}

# Same journeys on Firefox then WebKit, one engine at a time. Opt-in; not part
# of `just ci`. Needs `uv run playwright install firefox webkit` (T-UT11).
test-e2e-browsers *ARGS:
    #!/usr/bin/env bash
    set -u
    rc=0
    for b in firefox webkit; do
        uv run pytest tests/e2e --no-cov --override-ini="addopts=-ra --strict-config --strict-markers" --e2e-browser="$b" {{ARGS}} || rc=1
    done
    exit "$rc"


# --- quality gates ---------------------------------------------------------

# Run all linters: ruff, sqlfluff, djlint.
# djlint exits 2 when the target directory is empty (Phase 0 reality); tolerate
# that specific "no files" message so pre-Phase-3 CI stays green. Any real
# lint error still fails because the string check only matches the empty case.
lint:
    uv run ruff check src tests
    uv run lint-imports
    uv run xenon --max-absolute C src
    uv run sqlfluff lint migrations
    out=$(uv run djlint src/budget_planner/web/templates --check 2>&1); status=$?; if [ $status -ne 0 ] && ! echo "$out" | grep -q "No files to check"; then echo "$out" >&2; exit $status; fi; echo "$out"
    npx --no-install stylelint --config src/budget_planner/web/static/rd/.stylelintrc.json "src/budget_planner/web/static/rd/css/**/*.css" --ignore-pattern "src/budget_planner/web/static/rd/css/app.bundle.css"

# Auto-fix formatting + simple lint issues.
format:
    uv run ruff format src tests
    uv run ruff check src tests --fix
    uv run sqlfluff fix migrations
    out=$(uv run djlint src/budget_planner/web/templates --reformat 2>&1); status=$?; if [ $status -ne 0 ] && ! echo "$out" | grep -q "No files to check"; then echo "$out" >&2; exit $status; fi; echo "$out"

# mypy --strict over the package + tests.
typecheck:
    uv run mypy src tests

# Full pytest suite with coverage. 90% gate wired here and in CI.
# Parallel via xdist (ADR-0108 §1); cap workers with PYTEST_WORKERS (orchestrator
# item agents use 2). PYTEST_WORKERS=0 runs serially.
test:
    uv run pytest -n "${PYTEST_WORKERS:-auto}" --dist loadgroup

# One shard (K of N, 1-based) of the non-e2e suite as CI runs it (T-CS29): pytest-split
# over .test_durations, xdist inside, coverage data only (COVERAGE_FILE names it; the CI
# `coverage` job combines the shards and enforces fail_under). Refresh the durations with
# `gh workflow run ci.yml -f store_durations=true`.
test-shard N K:
    uv run pytest -n "${PYTEST_WORKERS:-auto}" --dist loadgroup --splits {{N}} --group {{K}} --splitting-algorithm least_duration --override-ini="addopts=-ra --strict-config --strict-markers --cov=src/budget_planner" --cov-report= --cov-fail-under=0 -m "not visual and not smoke"

# --- mutation testing + guards (ADR-0131, ADR-0130) --------------------------

# Mutation run over domain + services (advisory, never a gate). 20-35 min: run
# it in the background. PYTEST_WORKERS=2 keeps the test side light.
mutate:
    PYTEST_WORKERS=2 uv run mutmut run --max-children 4

# Scores per package + survivors by module, post-filtered (equivalent and
# low-value string mutants dropped). Pass --check to compare with the baseline.
mutate-report *args:
    uv run python scripts/mutate_report.py {{args}}

# Drop the mutmut workspace and results.
mutate-clean:
    rm -rf mutants .mutmut-cache

# Gated merge of a finished item into the current work branch (T-Q304, ADR-0066):
# merge --no-ff, guards + lint-imports + ruff + mypy, push, then prune.
# ID: the issue number (703 or '#703' -> wi/<work>/703, merge(#703)) or a legacy T-id.
# An issue-number item then closes at once (ADR draft NNNN-close-item-issues-on-trunk-merge, #807): `issue-move <n> closed` with the merge
# sha as evidence. A refusal (an unticked AC) prints the reason and exits 1; the merge stays, tick the AC and
# re-run `just issue-move <n> closed --evidence <sha>`. Legacy T-ids have no issue and are not closed here.
merge-item ID MSG:
    #!/usr/bin/env bash
    set -euo pipefail
    sha="$(bash scripts/ci/merge_item.sh "{{ID}}" "{{MSG}}" | tee /dev/stderr | tail -n 1)"
    n="$(printf '%s' "{{ID}}" | tr -d '#')"
    case "$n" in
        ''|*[!0-9]*) exit 0 ;;
    esac
    branch="$(git rev-parse --abbrev-ref HEAD)"
    uv run python scripts/issues/check_issue.py "$n" --move closed \
        --evidence "Merged into \`$branch\` by \`$sha\`: merge(#$n)" \
        || { echo "merge #$n is in place at $sha but the issue stays open: fix the reason above, then just issue-move $n closed --evidence $sha" >&2; exit 1; }

# Close every open item whose merge(#n) commit is on BRANCH (backfill for a run begun before that rule; #807).
# just issue-close-merged origin/feat/guide-rework [--dry-run]
issue-close-merged BRANCH *FLAGS:
    uv run python scripts/issues/check_issue.py --close-merged "{{BRANCH}}" {{FLAGS}}

# Executable Definition of Done for an item branch wi/<current>/<ID> (ADR-0150 §4, T-Q326).
# ID as for merge-item. Pass the brief's owned globs (not expanded by the shell):
# just check-item 703 'src/x.py' 'tests/unit/*'
check-item ID *OWNED:
    set -f; uv run python scripts/ci/check_item.py --item "{{ID}}" --owned {{OWNED}}

# The only definition of green for a sha (T-OR10): all checks concluded, required ones succeeded, advisory ones succeeded or waived with a reason.
# just pr-green <sha> [--pr N] [--base <sha>] [--waivers waivers.toml] [--required NAME]
pr-green SHA *FLAGS:
    uv run python scripts/ci/pr_green.py {{SHA}} {{FLAGS}}

# Refuses unsafe drill dispatches (T-OR11): drill group busy, PR head != branch tip, pr-green not PASS. Prints the dispatch command; --yes dispatches (operator go, ADR-0099).
# just drill-gate <pr> [--mode explore|upgrade] [--force-replace] [--waivers <path>] [--yes]
drill-gate PR *FLAGS:
    uv run python scripts/ci/drill_gate.py {{PR}} {{FLAGS}}

# Cancels a run unless an apply/teardown step is in progress (T-OR12, ADR-0099); the only way to cancel from an agent session.
# just run-cancel <run id>
run-cancel RUN:
    uv run python scripts/ci/run_cancel.py {{RUN}}

# Executable Definition of Done for a handoff package (ADR-0155 §4, T-DW04).
# just check-handoff docs/design/<name> [--render] [--parity <refs> [--canvas <dir>]] [--write-manifest]
check-handoff DIR *FLAGS:
    uv run python scripts/ci/check_handoff.py "{{DIR}}" {{FLAGS}}

# Invite email preview (T-IE18): writes invite.txt/.html/.eml to OUT (default build/mail-preview); --check compares with the design package.
mail-preview *ARGS:
    uv run python scripts/mail_preview.py {{ARGS}}

# Mechanical half of the UI review on the branch diff (ADR-0175 §3, T-DW11): colours, lengths, tokens, hints, layers.
check-ui BASE="":
    uv run python scripts/ci/check_ui.py {{ if BASE == "" { "" } else { "--base " + BASE } }}

# Regenerate docs/design/system/project/tokens.json from the base tokens.css (ADR-0155 §1, T-DW02); --check fails when stale.
design-system *FLAGS:
    uv run python scripts/design_system.py {{FLAGS}}

# Issue definition of ready (ADR-0156 docs-diet draft, T-DD10).
issue-check N:
    uv run python scripts/issues/check_issue.py {{N}}

# Milestone pre-work sweep before an unattended feature run (T-MT64, feature-prework skill).
prework MILESTONE:
    uv run python scripts/issues/prework_sweep.py "{{MILESTONE}}"

# Orchestrator run ledger: item/question/decision/status (T-OR14). Item ids: 703, '#703' or a
# T-id; arguments are passed quoted, so '#703' and decision texts survive the recipe shell.
[positional-arguments]
orch *ARGS:
    uv run python scripts/orch/ledger.py "$@"

# Run header for an item brief; fails when the issue fails the DoR (T-OR17).
[positional-arguments]
orch-brief *ARGS:
    uv run python scripts/orch/brief.py "$@"

# Orchestrator run watcher, the one wake source: CI change, gh error, silent agent, --until timer, 30 min tick (T-OR15, T-OA06).
orch-watch *ARGS:
    uv run python scripts/orch/watch.py {{ARGS}}

# Issue lifecycle move with gate and evidence comment (ADR-0156 docs-diet draft, T-DD10).
issue-move N STATE *ARGS:
    uv run python scripts/issues/check_issue.py {{N}} --move {{STATE}} {{ARGS}}

# Architecture guards (tests/architecture). Run in the pytest suite and CI.
guards:
    uv run pytest tests/architecture tests/unit/services/test_user_isolation.py -q --no-cov

# Import-linter layering contracts (ADR-0130 §1).
lint-imports:
    uv run lint-imports

# Everything CI runs. Keep deterministic — no network except frankfurter mocks.
ci: lint typecheck test

# --- change-based inner loop (ADR-0108 §3) -----------------------------------
# Not a gate: merges and PRs still need the full `just ci` (ADR-0108 §4).
# BASE is the branch's parent: origin/main for feature branches, the main work
# branch for orchestrator item branches.

# pre-commit hooks over the files changed since the merge-base with BASE.
lint-changed BASE="origin/main":
    SKIP=pytest-fast uv run pre-commit run --from-ref "$(git merge-base HEAD {{BASE}})" --to-ref HEAD

# The one fallback list (ADR-0108 §3): reads paths on stdin, prints those
# testmon cannot see — every non-Python file except docs and Markdown
# (templates, static, SQL and migrations, dependencies, Terraform, scripts, CI
# config, test fixtures), plus any conftest.py.
_unseen-paths:
    @awk '/(^|\/)conftest\.py$/ { print; next } /^docs\// || /\.(py|md)$/ || /^$/ { next } { print }'

# No coverage: testmon does not record under it. Full suite instead when the
# diff against BASE touches a path testmon cannot see.
# Tests affected by changes since the last testmon run (pytest-testmon).
test-changed BASE="origin/main":
    #!/usr/bin/env bash
    set -euo pipefail
    base="$(git merge-base HEAD {{BASE}})"
    unseen="$( { git diff --name-only "$base"; git ls-files --others --exclude-standard; } | sort -u | just _unseen-paths)"
    workers="${PYTEST_WORKERS:-auto}"
    if [ -n "$unseen" ]; then
      echo "[test-changed] change testmon cannot see vs {{BASE}}; running the full suite:"
      printf '%s\n' "$unseen" | sed 's/^/  /'
      exec uv run pytest -n "$workers" --no-cov --ignore=tests/e2e --testmon-noselect
    fi
    set +e
    uv run pytest -n "$workers" --no-cov --ignore=tests/e2e --testmon-forceselect
    status=$?
    set -e
    # 5 = nothing selected: no affected tests is a pass.
    if [ "$status" -eq 5 ]; then echo "[test-changed] no affected tests"; exit 0; fi
    exit "$status"

# Fallback: staged files on _unseen-paths run the full default selection.
# Pre-commit pytest hook, the local gate (ADR-0120): testmon-selected tests.
# tests/e2e is excluded here and in test-changed (ADR-0120 amendment 2026-11-22,
# T-Q295): the orchestrator runs it once per wave (`just test-e2e`); `just ci`
# and PR CI still collect everything they did before.
test-fast:
    #!/usr/bin/env bash
    set -euo pipefail
    unseen="$(git diff --cached --name-only | just _unseen-paths)"
    mode="--testmon-forceselect"
    if [ -n "$unseen" ]; then
      echo "[test-fast] staged change testmon cannot see; running the full suite:"
      printf '%s\n' "$unseen" | sed 's/^/  /'
      mode="--testmon-noselect"
    fi
    set +e
    uv run pytest -q -n "${PYTEST_WORKERS:-auto}" --no-cov --ignore=tests/e2e "$mode"
    status=$?
    set -e
    # 5 = nothing selected: no affected tests is a pass.
    [ "$status" -eq 5 ] && exit 0
    exit "$status"

# Stale data only adds tests, never drops them.
# Seed a new worktree's .testmondata from the main checkout.
worktree-init:
    #!/usr/bin/env bash
    set -euo pipefail
    main="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)"
    if [ "$main" = "$(pwd)" ]; then echo "[worktree-init] already in the main checkout"; exit 0; fi
    if [ -f "$main/.testmondata" ]; then
      cp "$main/.testmondata" .testmondata
      echo "[worktree-init] copied .testmondata from $main"
    else
      echo "[worktree-init] no .testmondata in $main; the first test-changed runs everything"
    fi

# --- route inventory (T-UT03, ADR-0106 section 1) --------------------------

# Regenerate tests/contract/routes.md from the live route table.
routes:
    uv run python -m tests.contract.routes_md

# --- database --------------------------------------------------------------

# Apply all pending SQL migrations. Implemented in Phase 1 (T-010).
migrate:
    uv run python -m budget_planner.db.migrate

# Seed system data (default categories, demo accounts). Implemented in Phase 1 (T-012).
seed:
    uv run python -m budget_planner.db.seed

# Nuke and recreate the dev DB from scratch. Destructive.
db-reset:
    rm -f data/budget.sqlite data/budget.sqlite-wal data/budget.sqlite-shm
    just migrate
    just seed

# Set a user's password (operator tool, ADR-0069 §4). `--db=<path>` is
# REQUIRED — there is no default DB, so this never hits the wrong DB by accident.
# Prompts for the password twice. Examples:
#   just set-password --db=/tmp/scratch.sqlite --email=admin@local.test
#   just set-password --db=data/budget.sqlite --user-id=1 --set-email=me@example.com --make-admin
# Other flags: --must-change-password, --password-stdin.
set-password *args:
    #!/usr/bin/env bash
    set -eu
    case " {{args}} " in
      *" --db="*) ;;
      *) echo "[set-password] --db=<path> is required (no default DB)" >&2; exit 2 ;;
    esac
    uv run python -m budget_planner.cli.set_password {{args}}

# Copy a source DB user's data (passed via --source, e.g. data/demo.sqlite) to an EXISTING, EMPTY user
# (T-MT04, ADR-0099 amendment; runbook docs/reference/runbooks/demo-user-seed.md).
# `--db=<path>` is REQUIRED: there is no default DB, so this never hits prod by accident.
# Add `--dry-run` first. Example:
#   just seed-demo-user --db=/tmp/scratch.sqlite --source=data/demo.sqlite --email=demo@example.com --dry-run
seed-demo-user *args:
    #!/usr/bin/env bash
    set -eu
    case " {{args}} " in
      *" --db="*|*" --db "*) ;;
      *) echo "[seed-demo-user] --db=<path> is required (no default DB)" >&2; exit 2 ;;
    esac
    uv run python -m budget_planner.db.demo_seed {{args}}

# --- container -------------------------------------------------------------

# Build the production OCI image locally (multi-stage, non-root). See T-D10
# and ADR-0032 §2 for the image contract. Requires a running Docker daemon.
docker-build:
    docker build -t rising-dough:dev .

# --- security --------------------------------------------------------------

# T-D13 — local mirror of .github/workflows/security.yml. Requires `trivy`
# installed on PATH (brew install aquasecurity/trivy/trivy) and a local
# Docker daemon for the image scan. The CI workflow is the source of truth;
# this recipe is for pre-push sanity checks.
security-scan:
    uv run pip-audit --strict
    docker build -t rising-dough:scan .
    trivy fs . --severity HIGH,CRITICAL --exit-code 1
    trivy image rising-dough:scan --severity HIGH,CRITICAL --exit-code 1

# --- prod-sim --------------------------------------------------------------

# Boot the full prod-sim compose stack (app + caddy + litestream + minio),
# wait for /ready via Caddy's self-signed TLS endpoint, run a smoke probe,
# tear everything down (volumes included) even on failure.
#
# See docker-compose.yml for the service shapes and ADR-0032 §2,
# ADR-0034, ADR-0036 for the production references.
test-prod-stack:
    #!/usr/bin/env bash
    set -euo pipefail
    teardown() {
      echo "[test-prod-stack] tearing down..."
      docker compose -f docker-compose.yml down -v --remove-orphans >/dev/null 2>&1 || true
    }
    trap teardown EXIT
    echo "[test-prod-stack] building images..."
    docker compose -f docker-compose.yml build
    echo "[test-prod-stack] starting stack..."
    docker compose -f docker-compose.yml up -d
    echo "[test-prod-stack] waiting for /ready via https://localhost:8443 ..."
    for attempt in $(seq 1 12); do
      if curl -k -fsS -o /dev/null -w "%{http_code}" https://localhost:8443/ready | grep -q '^200$'; then
        echo "[test-prod-stack] /ready → 200 (attempt $attempt)"
        break
      fi
      if [ "$attempt" -eq 12 ]; then
        echo "[test-prod-stack] /ready never returned 200; dumping logs" >&2
        docker compose -f docker-compose.yml ps >&2 || true
        docker compose -f docker-compose.yml logs --tail=200 >&2 || true
        exit 1
      fi
      sleep 5
    done
    echo "[test-prod-stack] running smoke probe (Playwright journey ships with T-D43)..."
    uv run python -c "import httpx; r = httpx.get('https://localhost:8443/ready', verify=False); assert r.status_code == 200"
    echo "[test-prod-stack] OK"

# T-D77: render the cloud-init user-data offline (real templatefile chain, dummy
# values, no credentials) and lint it: line 1, YAML, cloud-init schema (skipped
# with a message when the binary is missing).
tf-render-check:
    terraform -chdir=terraform init -backend=false -input=false
    terraform -chdir=terraform test
    uv run python terraform/tests/render/render_check.py

# --- terraform preflight (T-D78) --------------------------------------------

# Read-only checks before a terraform apply: inputs, project match, GHCR image,
# Tailscale tag, state backend. Usage: just tf-preflight drill|prod
tf-preflight env:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ -f terraform/.env ]; then set -a; source terraform/.env; set +a; fi
    if [ "{{env}}" = "drill" ] && [ -n "${SCW_DRILL_PROJECT_ID:-}" ]; then
      export SCW_DEFAULT_PROJECT_ID="$SCW_DRILL_PROJECT_ID"
    fi
    uv run python terraform/scripts/preflight.py {{env}}

# Preflight for the drill env. Run before every drill apply.
drill-preflight:
    just tf-preflight drill

# --- masked terraform plan (T-D83) -------------------------------------------

# Terraform plan with secret-looking tokens masked (ADR-0098); cloud_init embeds
# secrets and the prior state value can print unmasked. Extra args pass through
# the env's tfvars file selection, e.g. `just tf-plan-safe drill`.
# Usage: just tf-plan-safe drill|prod
tf-plan-safe env:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ -f terraform/.env ]; then set -a; source terraform/.env; set +a; fi
    cd terraform
    terraform init -input=false -backend-config=envs/{{env}}/backend.hcl -reconfigure >/dev/null
    terraform plan -no-color -input=false -var-file=envs/{{env}}/terraform.tfvars | python3 scripts/mask_plan.py

# Assign ADR numbers at merge: rename docs/adr/NNNN-*.md to the next free number. Pass --dry-run to plan.
adr-number *ARGS:
    uv run python scripts/adr_number.py {{ARGS}}

# Regenerate .test_durations (ci.yml artifact) and tests/e2e/shard_weights.json (shard logs) of a run (T-CR08).
shard-data RUN_ID *ARGS:
    uv run python scripts/ci/sharding_data.py {{RUN_ID}} {{ARGS}}

# Open a feedback report's page snapshot on 127.0.0.1 with that app version's CSS (read-only, ADR-0182).
# Usage: just feedback-view <report-id>
feedback-view report_id:
    uv run python scripts/feedback/view.py {{report_id}}

# --- feedback triage (T-MT73; runbook docs/reference/runbooks/feedback-triage.md) ---
# User reports: list, link to work items, note, decline, mirror status. Quoted args survive.
# Open reports, untriaged first, with linked work (--all includes closed ones).
[positional-arguments]
feedback-inbox *ARGS:
    uv run python scripts/issues/feedback_triage.py inbox "$@"

# Link report N to existing work items; clears needs-triage, sets the report to Todo.
# Usage: just feedback-triage <report> <work>... [--note "shown to the reporter"]
[positional-arguments]
feedback-triage N +ARGS:
    uv run python scripts/issues/feedback_triage.py triage "$@"

# Create a typed work item from a body file, then triage report N to it.
# Usage: just feedback-spawn <report> --type Task --title "T-MT74 ..." --body-file f.md --parent 186 [--label L]
[positional-arguments]
feedback-spawn N +ARGS:
    uv run python scripts/issues/feedback_triage.py spawn "$@"

# Post a `user-note:` comment the reporter sees in Settings › feedback.
[positional-arguments]
feedback-note N TEXT:
    uv run python scripts/issues/feedback_triage.py note "$@"

# Close report N as not planned with a reason the reporter sees.
[positional-arguments]
feedback-decline N REASON:
    uv run python scripts/issues/feedback_triage.py decline "$@"

# Mirror linked-work status onto reports: given reports, or every open one (issues.yml does this live).
[positional-arguments]
feedback-sync *ARGS:
    uv run python scripts/issues/feedback_triage.py sync "$@"
