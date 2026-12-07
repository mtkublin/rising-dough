#!/usr/bin/env bash
# Extracted from the workflows (T-CS32); inputs come from the step env.
set -euo pipefail
report=""
for i in $(seq 1 60); do
  report="$(ssh -o BatchMode=yes operator@"${DRILL_SSH_HOST}" 'sudo cat /data/restore-report.json 2>/dev/null' || true)"
  if [ -n "${report}" ]; then break; fi
  echo "attempt ${i}: no restore report yet"
  sleep 10
done
echo "restore report: ${report}"
jq -e --arg gen "${SEED_GENERATION}" '.result == "restored" and .generation == $gen' <<<"${report}"
