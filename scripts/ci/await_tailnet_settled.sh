#!/usr/bin/env bash
# Extracted from the workflows (T-CS32); inputs come from the step env.
set -uo pipefail
for i in $(seq 1 40); do
  if python3 scripts/tailnet_drill_cleanup.py --env drill --replaced-name "${DRILL_SSH_HOST}" \
    --require --created-after "${CREATED_AFTER}"; then
    echo "tailnet settled after attempt ${i}"
    exit 0
  fi
  sleep 15
done
echo "::error::the old node was not removed or the new one not renamed" >&2
exit 1
