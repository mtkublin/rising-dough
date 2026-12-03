#!/bin/sh
# T-D144 / ADR-0119: replication freshness probe (service litestream-probe).
# Written verbatim by the host agent (ADR-0111); no Terraform templating.
#
# Every PROBE_INTERVAL seconds: list the replica with `litestream generations`
# (an S3 LIST, so it proves objects reached the bucket), take the newest `end`
# timestamp over all generations, and write a status file the app serves at
# /health/replication. No secrets go into the file.
#
# Status file: {"checked_at","newest_object_at","generation","error"}.
# `litestream generations` prints: name generation lag start end (header first);
# `end` is the last column, an RFC 3339 UTC timestamp.
set -eu

KEY_FILE="${LITESTREAM_AGE_KEY_FILE:-/run/litestream-age.key}"
CONFIG="${PROBE_CONFIG:-/etc/litestream.yml}"
STATUS_DIR="${PROBE_STATUS_DIR:-/status}"
INTERVAL="${PROBE_INTERVAL:-300}"
ONCE="${PROBE_ONCE:-0}"
# A hung S3 LIST must not stall the loop (the status file would go stale with the
# container still "up"). `timeout SECONDS cmd` exists in busybox and coreutils.
GENERATIONS_TIMEOUT="${PROBE_GENERATIONS_TIMEOUT:-60}"

# The config expands $LITESTREAM_AGE_IDENTITY; listing needs no decryption, but
# the config must load.
LITESTREAM_AGE_IDENTITY="$(grep -m1 '^AGE-SECRET-KEY-' "$KEY_FILE" || true)"
export LITESTREAM_AGE_IDENTITY

write_status() { # $1=newest|"" $2=generation|"" $3=error|""
  now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  q() { if [ -n "$1" ]; then printf '"%s"' "$1"; else printf 'null'; fi; }
  tmp="$STATUS_DIR/.status.json.tmp"
  printf '{"checked_at":"%s","newest_object_at":%s,"generation":%s,"error":%s}\n' \
    "$now" "$(q "$1")" "$(q "$2")" "$(q "$3")" > "$tmp" &&
    chmod 0644 "$tmp" &&
    mv "$tmp" "$STATUS_DIR/status.json"
}

# A failed write (full disk, read-only mount) is logged and the loop goes on:
# the next interval retries, and the container healthcheck flags a stale file.
safe_write_status() {
  write_status "$@" || echo "probe: cannot write status file in $STATUS_DIR" >&2
  return 0
}

probe_once() {
  # Verified against litestream/litestream:0.3.14: a failed listing (permission,
  # credentials, bucket) logs `level=ERROR msg="cannot list generations"` on
  # STDOUT and still exits 0 with only the header. So both streams are read and
  # any level=ERROR line counts as a failure.
  rc=0
  out="$(timeout "$GENERATIONS_TIMEOUT" litestream generations -config "$CONFIG" "${PROBE_DB:-/data/budget.db}" 2>&1)" || rc=$?
  if [ "$rc" = 124 ] || [ "$rc" = 143 ]; then # coreutils / busybox (SIGTERM)
    safe_write_status "" "" "generations_timeout"
    return 0
  fi
  if [ "$rc" != 0 ] || printf '%s\n' "$out" | grep -q 'level=ERROR'; then
    safe_write_status "" "" "generations_failed"
    return 0
  fi
  # Newest row by the end timestamp (ISO strings sort chronologically).
  best="$(printf '%s\n' "$out" | awk 'NR > 1 && NF >= 5 && $NF ~ /^[0-9][0-9][0-9][0-9]-/ { print $NF " " $2 }' | sort | tail -n 1)"
  if [ -z "$best" ]; then
    safe_write_status "" "" ""
    return 0
  fi
  newest="${best%% *}"
  generation="${best#* }"
  case "$generation" in *[!0-9a-f]*) generation="" ;; esac
  safe_write_status "$newest" "$generation" ""
}

mkdir -p "$STATUS_DIR" || echo "probe: cannot create $STATUS_DIR" >&2
while :; do
  probe_once
  [ "$ONCE" = "1" ] && exit 0
  sleep "$INTERVAL"
done
