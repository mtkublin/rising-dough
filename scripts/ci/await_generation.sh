#!/usr/bin/env bash
# Extracted from the workflows (T-CS32); inputs come from the step env.
set -euo pipefail
sleep 35
gen="$(ssh -o BatchMode=yes operator@"${DRILL_SSH_HOST}" 'sudo cat /data/.budget.db-litestream/generation')"
if ! [[ "${gen}" =~ ^[0-9a-f]{16}$ ]]; then echo "::error::no Litestream generation (got '${gen}')" >&2; exit 1; fi
echo "seeded generation ${gen}"
echo "generation=${gen}" >> "$GITHUB_OUTPUT"
