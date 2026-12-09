#!/usr/bin/env python3
"""bp-agent: converge this host to the Terraform-declared state (ADR-0111).

Runs as root from ``bp-converge.service`` (systemd timer, every 30 s). The
loader fetches this file from the Scaleway metadata key ``bp-agent``; the agent
then reads ``bp-config`` (one JSON document rendered by Terraform), and:

1. exits early when the config generation is already applied and the app
   container runs the desired image;
2. installs the pinned cosign binary (checksum verified) and verifies the app
   image signature; a ``sha-*`` image must also be an ancestor of ``main``
   (T-Q238, ADR-0099 amendment); on failure nothing on the host changes;
3. writes the managed files atomically, runs ``docker compose pull`` +
   ``up -d`` and restarts services whose mounted files changed;
4. probes ``/ready`` through Caddy and writes ``status.json``, which Caddy
   serves at ``/.well-known/bp-deploy-status.json`` for the CI monitor. The
   status carries ``restore``: how this host's database came to be, from the
   report ``litestream-restore`` writes (T-D156, ADR-0127).

Drain (T-D157, ADR-0127 amendment): before a release replaces the VM, CI sets
the metadata key ``bp-drain`` to a request id. While it is set the agent does
not converge: it stops ``app`` (writes end; Caddy keeps serving the status),
checks ``litestream`` runs before and after three sync intervals, and reports
``state: "drained"``. The ``drained`` marker is written before the app stops;
while it exists the converged shortcut is skipped, so once CI deletes the key
the next run re-applies (``compose up``) and the app comes back.

A failed generation is retried with exponential back-off. The agent never
changes the desired state; CI decides (re-apply with the previous ref).

Stdlib only: it runs on Ubuntu's ``python3`` with no packages installed.
"""

from __future__ import annotations

import dataclasses
import grp
import hashlib
import http.client
import json
import os
import pwd
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

METADATA_HOST = "169.254.42.42"
CONFIG_KEY = "bp-config"
DRAIN_KEY = "bp-drain"
SCHEMA = 1

STATE_DIR = Path("/var/lib/budget-planner")
STATUS_FILE = STATE_DIR / "status" / "status.json"
APPLIED_FILE = STATE_DIR / "applied-generation"
FAILURE_FILE = STATE_DIR / "failure.json"
DRAINED_FILE = STATE_DIR / "drained"
DOCKER_CONFIG_DIR = STATE_DIR / "docker"
COSIGN_DIR = Path("/usr/local/lib/bp-agent")
# Written by litestream-restore.sh on the /data bind mount (T-D156, ADR-0127).
RESTORE_REPORT_FILE = Path("/data/restore-report.json")
RESTORE_RESULTS = frozenset({"restored", "empty", "skipped-db-present"})
RESTORE_FIELD_MAX = 64
# T-D157: three Litestream sync intervals (litestream.yml: sync-interval 10s).
DRAIN_SETTLE_S = 30
DRAIN_REQUEST_MAX = 64
DRAIN_REQUEST_CHARS = frozenset("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ._-")
LITESTREAM_CONTAINER = "budget-planner-litestream"
# T-Q305: networks of earlier templates; removed (best effort) after a successful up.
LEGACY_NETWORKS = ("budget-planner_edge",)
CADDY_CONTAINER = "budget-planner-caddy"
DETAIL_MAX_CHARS = 200
# T-PR01/T-PR02: a full disk once broke a converge and then the failure report.
DOCKER_DATA_ROOT = Path("/var/lib/docker")
MIN_FREE_BYTES_BEFORE_PULL = 1_536 * 1024 * 1024
STATUS_SIZE = 4096
PRUNE_CMD = ("docker", "image", "prune", "-af")
# T-MT35: lasting disk limits (#397 baseline: journal 253 MB, apt cache 383 MB).
JOURNALD_DROPIN = Path("/etc/systemd/journald.conf.d/50-bp-cap.conf")
JOURNALD_DROPIN_CONTENT = "[Journal]\nSystemMaxUse=50M\n"
JOURNALD_RESTART_CMD = ("systemctl", "restart", "systemd-journald")
APT_CLEAN_CMD = ("apt-get", "clean")
APT_AUTOREMOVE_TIMEOUT_S = 300
# T-MT49: drop old kernels and orphans; `timeout` keeps a hung apt from stalling converge.
APT_AUTOREMOVE_CMD = (
    "timeout",
    str(APT_AUTOREMOVE_TIMEOUT_S),
    "apt-get",
    "autoremove",
    "--purge",
    "-y",
)
REPLICATION_STATUS_FILE = STATE_DIR / "replication" / "status.json"
# T-MT36: read-only diagnostics bundle uploaded to the replica bucket after a converge.
# Every command here only reads; test_diagnostic_commands_are_read_only pins the list.
DIAG_COMMANDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "journalctl -u bp-converge (last 300)",
        ("journalctl", "-u", "bp-converge", "-n", "300", "--no-pager", "-o", "short-iso"),
    ),
    (
        "journalctl -u docker (last 100)",
        ("journalctl", "-u", "docker", "-n", "100", "--no-pager", "-o", "short-iso"),
    ),
    ("df -h", ("df", "-h")),
    ("free -m", ("free", "-m")),
    ("uptime", ("uptime",)),
    ("docker ps -a", ("docker", "ps", "-a")),
    ("docker system df", ("docker", "system", "df")),
)
DIAG_PREFIX = "host-diagnostics"
DIAG_MAX_BYTES = 192 * 1024
DIAG_TIMEOUT_S = 60
DIAG_SECRET_PAIR = re.compile(
    r"\b([A-Za-z0-9_.-]*(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|IDENTITY|AUTH)[A-Za-z0-9_.-]*)=\S*",
    re.I,
)
DIAG_JSON_SECRET = re.compile(
    r'("[^"]*(?:key|secret|token|password|passwd|identity|auth)[^"]*"\s*:\s*)"[^"]*"', re.I
)
DIAG_AUTH_HEADER = re.compile(r"(authorization\s*[:=]\s*)\S+(?:\s+\S+)?", re.I)
DIAG_BEARER = re.compile(r"(bearer\s+)[A-Za-z0-9._~+/=-]+", re.I)
DIAG_CMD_TIMEOUT_S = 20
DIAG_TIMED_OUT_RC = 124  # `timeout` exit code
DIAG_COMPOSE_KEY = re.compile(r'^\s*(SCW_ACCESS_KEY|SCW_SECRET_KEY):\s*"([^"]+)"', re.M)
DIAG_REPLICA_FIELD = re.compile(r"^\s*(endpoint|region|bucket):\s*(\S+)\s*$", re.M)
DETAIL_CODES = frozenset({"compose"})
ERROR_LINE = re.compile(r"error|fail|denied|conflict|invalid|already|cannot|not found", re.I)
ENV_PAIR = re.compile(r"([A-Za-z_][A-Za-z0-9_.-]*)=\S*")

# T-Q238: compare main...<sha>: the sha is an ancestor of main (or main itself).
SHA_TAG = re.compile(r"sha-[0-9a-f]{7,40}")
ANCESTOR_STATUSES = frozenset({"behind", "identical"})
COMPARE_TIMEOUT_S = 15

BACKOFF_BASE_S = 30
BACKOFF_MAX_S = 900
READY_ATTEMPTS = 40
READY_SLEEP_S = 3
PRIVILEGED_PORT_TRIES = 20
HTTP_OK = 200
HTTP_NOT_FOUND = 404

Runner = Callable[[Sequence[str], Mapping[str, str] | None], "subprocess.CompletedProcess[str]"]


class AgentError(Exception):
    """A convergence step failed; ``code`` is the terse status error code."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class ManagedFile:
    path: str
    mode: int
    owner: str
    group: str
    content: str
    restart: tuple[str, ...]


@dataclass(frozen=True)
class CosignPolicy:
    version: str
    url: str
    sha256: str
    identity_regexp: str
    issuer: str


@dataclass(frozen=True)
class AncestryPolicy:
    """T-Q238 (Q-040): a ``sha-*`` image must be an ancestor of ``branch``."""

    enabled: bool
    repo: str
    branch: str


@dataclass(frozen=True)
class Config:
    generation: str
    compose_file: str
    image_ref: str
    previous_ref: str
    app_container: str
    ready_url: str
    ready_resolve: str
    docker_config_json: str
    cosign: CosignPolicy
    ancestry: AncestryPolicy
    files: tuple[ManagedFile, ...]


@dataclass(frozen=True)
class Failure:
    generation: str
    attempts: int
    next_attempt_at: float


# --------------------------------------------------------------------------
# Pure functions
# --------------------------------------------------------------------------


def parse_config(raw: bytes) -> Config:
    """Parse and validate the ``bp-config`` document."""
    try:
        doc = json.loads(raw)
        if doc["schema"] != SCHEMA:
            raise AgentError("config_invalid", f"schema {doc['schema']}")
        cosign = doc["cosign"]
        anc = doc["ancestry"]
        files = tuple(
            ManagedFile(
                path=f["path"],
                mode=int(f["mode"], 8),
                owner=f["owner"],
                group=f["group"],
                content=f["content"],
                restart=tuple(f.get("restart", [])),
            )
            for f in doc["files"]
        )
        cfg = Config(
            generation=doc["generation"],
            compose_file=doc["compose_file"],
            image_ref=doc["image"]["ref"],
            previous_ref=doc["image"].get("previous_ref", ""),
            app_container=doc["image"]["container"],
            ready_url=doc["ready"]["url"],
            ready_resolve=doc["ready"]["resolve"],
            docker_config_json=doc["docker_config_json"],
            cosign=CosignPolicy(
                version=cosign["version"],
                url=cosign["url"],
                sha256=cosign["sha256"],
                identity_regexp=cosign["identity_regexp"],
                issuer=cosign["issuer"],
            ),
            ancestry=AncestryPolicy(
                enabled=bool(anc["enabled"]), repo=anc["repo"], branch=anc["branch"]
            ),
            files=files,
        )
    except AgentError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise AgentError("config_invalid", repr(exc)) from exc
    paths = [f.path for f in cfg.files]
    if len(set(paths)) != len(paths) or not all(p.startswith("/") for p in paths):
        raise AgentError("config_invalid", "file paths must be absolute and unique")
    if "@sha256:" not in cfg.image_ref:
        raise AgentError("config_invalid", "image ref must be pinned by digest")
    return cfg


def image_tag(image_ref: str) -> str:
    """The tag of ``repo:tag@sha256:digest`` ('' when there is none)."""
    named = image_ref.split("@", 1)[0]
    return named.rsplit(":", 1)[1] if ":" in named.rsplit("/", 1)[-1] else ""


def needs_ancestry_check(cfg: Config) -> bool:
    return cfg.ancestry.enabled and SHA_TAG.fullmatch(image_tag(cfg.image_ref)) is not None


def is_main_ancestor(compare: object) -> bool:
    """True when a GitHub compare ``main...<sha>`` says the sha is behind or equal."""
    return isinstance(compare, dict) and compare.get("status") in ANCESTOR_STATUSES


def backoff_seconds(attempts: int) -> int:
    """Delay before retrying a failed generation: 30 s doubling, capped at 15 min."""
    return int(min(BACKOFF_BASE_S * 2 ** max(attempts - 1, 0), BACKOFF_MAX_S))


def is_converged(cfg: Config, applied_generation: str, running_ref: str) -> bool:
    return applied_generation == cfg.generation and running_ref == cfg.image_ref


def in_backoff(cfg: Config, failure: Failure | None, now: float) -> bool:
    return (
        failure is not None
        and failure.generation == cfg.generation
        and now < failure.next_attempt_at
    )


def next_failure(cfg: Config, previous: Failure | None, now: float) -> Failure:
    attempts = previous.attempts + 1 if previous and previous.generation == cfg.generation else 1
    return Failure(cfg.generation, attempts, now + backoff_seconds(attempts))


def services_to_restart(changed: Sequence[ManagedFile]) -> tuple[str, ...]:
    return tuple(sorted({svc for f in changed for svc in f.restart}))


def parse_restore_report(raw: bytes | None) -> dict[str, str] | None:
    """The public ``restore`` object: only result, generation and time, or None.

    None when the report is missing or malformed, so CI can never read a value
    the restore script did not write.
    """
    if raw is None:
        return None
    try:
        doc = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(doc, dict):
        return None
    fields = {k: doc.get(k) for k in ("result", "generation", "at")}
    if fields["result"] not in RESTORE_RESULTS or not all(
        isinstance(v, str) and len(v) <= RESTORE_FIELD_MAX for v in fields.values()
    ):
        return None
    return {k: str(v) for k, v in fields.items()}


def parse_drain_request(raw: bytes | None) -> str | None:
    """The ``bp-drain`` request id, or None when the key is absent or empty."""
    if raw is None:
        return None
    request = raw.decode("utf-8", "replace").strip()
    if not request:
        return None
    if len(request) > DRAIN_REQUEST_MAX or not set(request) <= DRAIN_REQUEST_CHARS:
        raise AgentError("drain_request", "not a request id")
    return request


def utc(now: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))


def scrub_detail(text: str) -> str:
    """One public-safe line of compose stderr (T-Q305).

    Prefers the first line that looks like an error (compose prints progress
    lines first), else the last line; every ``NAME=value`` is redacted because
    compose can echo environment values; capped at ``DETAIL_MAX_CHARS``.
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""
    line = next((ln for ln in lines if ERROR_LINE.search(ln)), lines[-1])
    return ENV_PAIR.sub(r"\1=<redacted>", line)[:DETAIL_MAX_CHARS]


def build_status(
    cfg: Config | None,
    state: str,
    running_ref: str,
    error: str,
    now: float,
    *,
    error_detail: str = "",
    restore: Mapping[str, str] | None = None,
    drain: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """status.json body. No secrets and no paths: Caddy serves it publicly."""
    return {
        "schema": SCHEMA,
        "state": state,
        "generation": cfg.generation if cfg else "",
        "desired_ref": cfg.image_ref if cfg else "",
        "previous_ref": cfg.previous_ref if cfg else "",
        "running_ref": running_ref,
        "error": error,
        "error_detail": error_detail,
        "restore": dict(restore) if restore is not None else None,
        "drain": dict(drain) if drain is not None else None,
        "updated_at": utc(now),
    }


def file_needs_write(
    f: ManagedFile, current: tuple[bytes, int, int, int] | None, uid: int, gid: int
) -> bool:
    """``current`` is (content, mode, uid, gid) of the file on disk, or None."""
    if current is None:
        return True
    content, mode, cur_uid, cur_gid = current
    return content != f.content.encode() or mode != f.mode or (cur_uid, cur_gid) != (uid, gid)


# --------------------------------------------------------------------------
# Side effects
# --------------------------------------------------------------------------


def run(
    cmd: Sequence[str], env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged = {**os.environ, **env} if env else None
    return subprocess.run(list(cmd), env=merged, capture_output=True, text=True, check=False)  # noqa: S603


def fetch_metadata(key: str) -> bytes:
    """GET a user-data key. The API only answers privileged (<1024) source ports."""
    last: OSError | None = None
    for port in random.sample(range(1, 1024), PRIVILEGED_PORT_TRIES):
        # Source port only; "" lets the kernel pick the outgoing address.
        conn = http.client.HTTPConnection(METADATA_HOST, 80, timeout=10, source_address=("", port))
        try:
            conn.request("GET", f"/user_data/{key}")
            resp = conn.getresponse()
            body = resp.read()
        except OSError as exc:  # port in use or transient network error: next port
            last = exc
            continue
        finally:
            conn.close()
        if resp.status != HTTP_OK:
            raise AgentError("config_fetch", f"HTTP {resp.status}")
        return body
    raise AgentError("config_fetch", repr(last))


def fetch_optional(key: str) -> bytes | None:
    """GET a user-data key that may be absent: None on 404."""
    try:
        return fetch_metadata(key)
    except AgentError as exc:
        if str(exc).endswith(f"HTTP {HTTP_NOT_FOUND}"):
            return None
        raise


def read_text(path: Path) -> str:
    try:
        return path.read_text().strip()
    except FileNotFoundError:
        return ""


def write_atomic(path: Path, data: bytes, mode: int, uid: int = 0, gid: int = 0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        Path(tmp).chmod(mode)
        os.chown(tmp, uid, gid)
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_failure() -> Failure | None:
    try:
        doc = json.loads(FAILURE_FILE.read_text())
        return Failure(doc["generation"], int(doc["attempts"]), float(doc["next_attempt_at"]))
    except (FileNotFoundError, KeyError, ValueError):
        return None


def read_restore_report() -> dict[str, str] | None:
    try:
        return parse_restore_report(RESTORE_REPORT_FILE.read_bytes())
    except OSError:
        return None


def free_bytes() -> int:
    """Free bytes on the Docker data root (tests point DOCKER_DATA_ROOT at a tmp dir)."""
    return shutil.disk_usage(DOCKER_DATA_ROOT).free


def prune_images(runner: Runner) -> bool:
    """Remove unused images; best effort (T-PR01). Returns whether it succeeded."""
    try:
        res = runner(PRUNE_CMD, None)
    except Exception as exc:  # a prune problem never changes the converge result
        print(f"bp-agent: image prune failed: {exc!r}", file=sys.stderr)
        return False
    if res.returncode != 0:
        print(f"bp-agent: image prune failed: {res.stderr.strip()[-200:]}", file=sys.stderr)
    return res.returncode == 0


def ensure_host_hygiene(runner: Runner) -> None:
    """Converge the journald cap, empty the apt cache, autoremove old kernels (T-MT35, T-MT49).

    Best effort and idempotent.

    The journald restart happens only when the drop-in changed.
    """
    try:
        if read_text(JOURNALD_DROPIN) != JOURNALD_DROPIN_CONTENT.strip():
            write_atomic(JOURNALD_DROPIN, JOURNALD_DROPIN_CONTENT.encode(), 0o644)
            runner(JOURNALD_RESTART_CMD, None)
    except Exception as exc:  # host hygiene never changes the converge result
        print(f"bp-agent: journald cap failed: {exc!r}", file=sys.stderr)
    try:
        res = runner(APT_CLEAN_CMD, None)
        if res.returncode != 0:
            print(f"bp-agent: apt-get clean failed: {res.stderr.strip()[-200:]}", file=sys.stderr)
    except Exception as exc:  # host hygiene never changes the converge result
        print(f"bp-agent: apt-get clean failed: {exc!r}", file=sys.stderr)
    try:
        res = runner(APT_AUTOREMOVE_CMD, None)
        if res.returncode != 0:
            print(
                f"bp-agent: apt-get autoremove failed (rc={res.returncode}): "
                f"{res.stderr.strip()[-200:]}",
                file=sys.stderr,
            )
    except Exception as exc:  # host hygiene never changes the converge result
        print(f"bp-agent: apt-get autoremove failed: {exc!r}", file=sys.stderr)


def redact_diagnostics(text: str) -> str:
    """Blank the value of any ``NAME=value`` whose name looks secret-bearing (T-MT36)."""
    text = DIAG_AUTH_HEADER.sub(r"\1<redacted>", text)
    text = DIAG_BEARER.sub(r"\1<redacted>", text)
    text = DIAG_JSON_SECRET.sub(r'\1"<redacted>"', text)
    return DIAG_SECRET_PAIR.sub(r"\1=<redacted>", text)


def cap_bundle(text: str) -> str:
    """Keep the newest ``DIAG_MAX_BYTES`` bytes (the tail of a log is what matters)."""
    data = text.encode()
    if len(data) <= DIAG_MAX_BYTES:
        return text
    return data[-DIAG_MAX_BYTES:].decode(errors="ignore")


def diagnostics_target(cfg: Config) -> tuple[str, str, str, str, str] | None:
    """(endpoint, region, bucket, access key, secret key) from the managed files, else None.

    The keys are the ones the Litestream service already uses (rendered in the
    compose file); no new host secret exists for this.
    """
    compose = Path(cfg.compose_file)
    keys = dict(DIAG_COMPOSE_KEY.findall(read_text(compose)))
    replica = dict(DIAG_REPLICA_FIELD.findall(read_text(compose.parent / "litestream.yml")))
    ak, sk = keys.get("SCW_ACCESS_KEY"), keys.get("SCW_SECRET_KEY")
    endpoint, region, bucket = (replica.get(k) for k in ("endpoint", "region", "bucket"))
    if not (ak and sk and endpoint and region and bucket):
        return None
    return endpoint.rstrip("/"), region, bucket, ak, sk


def run_diagnostic(runner: Runner, cmd: Sequence[str]) -> str:
    """One read-only command bounded by ``timeout``; a hang or error is a section, not a failure."""
    try:
        res = runner(("timeout", str(DIAG_CMD_TIMEOUT_S), *cmd), None)
    except Exception as exc:  # one broken command must not lose the other sections
        return f"(failed: {exc!r})\n"
    if res.returncode == DIAG_TIMED_OUT_RC:
        return "(timed out)\n"
    return res.stdout if res.returncode == 0 else f"rc={res.returncode}\n{res.stderr}"


def build_diagnostics(runner: Runner, now: float) -> str:
    """Read-only host facts as one text bundle: commands, last converge state, probe."""
    parts = [f"# host diagnostics {utc(now)}\n"]
    for label, cmd in DIAG_COMMANDS:
        body = run_diagnostic(runner, cmd)
        parts.append(f"\n== {label} ==\n{body}")
    parts.append(f"\n== converge status ==\n{read_text(STATUS_FILE)}\n")
    parts.append(f"\n== replication probe ==\n{read_text(REPLICATION_STATUS_FILE)}\n")
    return cap_bundle(redact_diagnostics("".join(parts)))


def upload_diagnostics(cfg: Config, runner: Runner, now: float) -> None:
    """Upload the bundle as ``latest`` and a weekday object (7 slots, overwritten); best effort.

    Credentials go to curl through a 0600 config file, never argv (T-MT36).
    """
    try:
        target = diagnostics_target(cfg)
        if target is None:
            return
        endpoint, region, bucket, ak, sk = target
        bundle = build_diagnostics(runner, now).replace(sk, "<redacted>").replace(ak, "<redacted>")
        weekday = time.strftime("%a", time.gmtime(now))
        with tempfile.TemporaryDirectory(prefix="bp-diag-") as tmp:
            body_path = Path(tmp) / "bundle.txt"
            conf_path = Path(tmp) / "curl.conf"
            body_path.write_text(bundle)
            conf_fd = os.open(conf_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(conf_fd, "w") as fh:
                fh.write(f'user = "{ak}:{sk}"\n')
            for name in ("latest", weekday):
                url = f"{endpoint}/{bucket}/{DIAG_PREFIX}/{name}.txt"
                cmd = (
                    "curl", "-sS", "--fail", "-m", str(DIAG_TIMEOUT_S),
                    "--aws-sigv4", f"aws:amz:{region}:s3",
                    "--config", str(conf_path), "-T", str(body_path), url,
                )  # fmt: skip
                res = runner(cmd, None)
                if res.returncode != 0:
                    print(
                        f"bp-agent: diagnostics upload failed: {res.stderr.strip()[-200:]}",
                        file=sys.stderr,
                    )
    except Exception as exc:  # diagnostics never change the converge result
        print(f"bp-agent: diagnostics upload failed: {exc!r}", file=sys.stderr)


def ensure_free_space(runner: Runner) -> None:
    """Refuse to pull on a low disk: prune unused images once, then re-measure (T-PR02)."""
    if free_bytes() >= MIN_FREE_BYTES_BEFORE_PULL:
        return
    prune_images(runner)
    if free_bytes() < MIN_FREE_BYTES_BEFORE_PULL:
        raise AgentError("disk_low")


def padded_status(body: Mapping[str, object]) -> bytes:
    """Status JSON padded with trailing spaces to ``STATUS_SIZE`` (valid JSON whitespace).

    A fixed size lets a full disk still take an in-place rewrite. ``error_detail``
    is truncated first when the payload is too big; the JSON is never cut.
    """
    doc = dict(body)
    data = (json.dumps(doc, indent=2) + "\n").encode()
    while len(data) > STATUS_SIZE and doc.get("error_detail"):
        detail = str(doc["error_detail"])
        doc["error_detail"] = detail[: max(0, len(detail) - (len(data) - STATUS_SIZE))]
        data = (json.dumps(doc, indent=2) + "\n").encode()
    if len(data) > STATUS_SIZE:
        data = (json.dumps(doc, separators=(",", ":")) + "\n").encode()
    return data.ljust(STATUS_SIZE)


def write_status_in_place(path: Path, data: bytes) -> None:
    """Rewrite an existing file without allocating blocks (ENOSPC fallback)."""
    with path.open("r+b") as fh:
        size = os.fstat(fh.fileno()).st_size
        fh.write(data.ljust(size))
        fh.flush()
        os.fsync(fh.fileno())


def write_status(body: Mapping[str, object]) -> None:
    data = padded_status(body)
    try:
        write_atomic(STATUS_FILE, data, 0o644)
    except OSError as exc:
        print(f"bp-agent: status write failed ({exc}); rewriting in place", file=sys.stderr)
        try:
            write_status_in_place(STATUS_FILE, data)
        except OSError as inner:
            print(f"bp-agent: in-place status write failed: {inner}", file=sys.stderr)


def container_running(runner: Runner, container: str) -> bool:
    res = runner(["docker", "inspect", "--format", "{{.State.Running}}", container], None)
    return res.returncode == 0 and res.stdout.strip() == "true"


def read_status() -> dict[str, object]:
    try:
        doc = json.loads(STATUS_FILE.read_text())
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def running_ref(runner: Runner, container: str) -> str:
    res = runner(["docker", "inspect", "--format", "{{.Config.Image}}", container], None)
    return res.stdout.strip() if res.returncode == 0 else ""


def ensure_cosign(policy: CosignPolicy) -> Path:
    binary = COSIGN_DIR / f"cosign-{policy.version}"
    if binary.exists() and hashlib.sha256(binary.read_bytes()).hexdigest() == policy.sha256:
        return binary
    if not policy.url.startswith("https://"):
        raise AgentError("cosign_install", "url must be https")
    try:
        with urllib.request.urlopen(policy.url, timeout=60) as resp:  # noqa: S310 (https enforced above)
            data = resp.read()
    except OSError as exc:
        raise AgentError("cosign_install", repr(exc)) from exc
    if hashlib.sha256(data).hexdigest() != policy.sha256:
        raise AgentError("cosign_install", "checksum mismatch")
    write_atomic(binary, data, 0o755)
    return binary


def verify_image(runner: Runner, cosign: Path, cfg: Config, env: Mapping[str, str]) -> None:
    res = runner(
        [
            str(cosign),
            "verify",
            "--certificate-identity-regexp",
            cfg.cosign.identity_regexp,
            "--certificate-oidc-issuer",
            cfg.cosign.issuer,
            cfg.image_ref,
        ],
        env,
    )
    if res.returncode != 0:
        raise AgentError("cosign_verify", res.stderr.strip()[-300:])


def fetch_compare(repo: str, branch: str, sha: str) -> object:
    """GitHub compare API (unauthenticated): ``branch...sha``. Raises on failure."""
    url = f"https://api.github.com/repos/{repo}/compare/{branch}...{sha}"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=COMPARE_TIMEOUT_S) as resp:  # noqa: S310  # https host
        return json.loads(resp.read())


def verify_main_ancestry(cfg: Config) -> None:
    """Reject a ``sha-*`` image whose commit is not on main (fail closed)."""
    if not needs_ancestry_check(cfg):
        return
    sha = image_tag(cfg.image_ref).removeprefix("sha-")
    try:
        compare = fetch_compare(cfg.ancestry.repo, cfg.ancestry.branch, sha)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise AgentError("ancestry_check", repr(exc)) from exc
    if not is_main_ancestor(compare):
        raise AgentError("ancestry_not_main", f"{sha} is not an ancestor of {cfg.ancestry.branch}")


def write_files(files: Sequence[ManagedFile]) -> tuple[ManagedFile, ...]:
    """Write every file that differs; return the ones written."""
    changed: list[ManagedFile] = []
    for f in files:
        uid = pwd.getpwnam(f.owner).pw_uid
        gid = grp.getgrnam(f.group).gr_gid
        path = Path(f.path)
        try:
            st = path.stat()
            current: tuple[bytes, int, int, int] | None = (
                path.read_bytes(),
                st.st_mode & 0o7777,
                st.st_uid,
                st.st_gid,
            )
        except FileNotFoundError:
            current = None
        if file_needs_write(f, current, uid, gid):
            write_atomic(path, f.content.encode(), f.mode, uid, gid)
            changed.append(f)
    return tuple(changed)


def compose(runner: Runner, cfg: Config, env: Mapping[str, str], *args: str) -> None:
    res = runner(["docker", "compose", "-f", cfg.compose_file, *args], env)
    if res.returncode != 0:
        raise AgentError("compose", f"{args[0]}: {res.stderr.strip()[-2000:]}")


def release_bridged_caddy(runner: Runner) -> None:
    """Free 80/443 for the host-networked Caddy (T-Q305, ADR-0133 amendment).

    A Caddy still on a bridge (pre-v3.1 template) publishes 80/443 through
    docker-proxy; remove just that container so the new one can bind. Its config
    and certificates live in named volumes, which are untouched.
    """
    res = runner(
        ["docker", "inspect", "--format", "{{.HostConfig.NetworkMode}}", CADDY_CONTAINER], None
    )
    mode = res.stdout.strip()
    if res.returncode == 0 and mode and mode != "host":
        runner(["docker", "rm", "--force", CADDY_CONTAINER], None)


def compose_up(runner: Runner, cfg: Config, env: Mapping[str, str]) -> None:
    """``up -d``; on failure remove the project's containers once and retry.

    A half-migrated host (containers pointing at a removed network) fails every
    plain ``up``. Containers hold no state (read-only root, tmpfs, bind-mounted
    /data and named volumes), so removing them is safe; never ``-v``, never ``down``.
    """
    release_bridged_caddy(runner)
    try:
        compose(runner, cfg, env, "up", "-d", "--remove-orphans")
    except AgentError as first:
        print(f"bp-agent: up failed, recreating containers once: {first}", file=sys.stderr)
        compose(runner, cfg, env, "rm", "--force", "--stop")
        compose(runner, cfg, env, "up", "-d", "--remove-orphans")


def remove_legacy_networks(runner: Runner) -> None:
    """Best effort: drop networks of earlier templates (T-Q305, ADR-0111 amendment).

    "not found" and "in use" are expected and ignored; never ``down``, never ``-v``.
    """
    for name in LEGACY_NETWORKS:
        runner(["docker", "network", "rm", name], None)


def probe_ready(runner: Runner, cfg: Config, sleep: Callable[[float], None]) -> None:
    cmd = [
        "curl",
        "-fsS",
        "-o",
        "/dev/null",
        "--max-time",
        "5",
        "--resolve",
        cfg.ready_resolve,
        cfg.ready_url,
    ]
    for _ in range(READY_ATTEMPTS):
        if runner(cmd, None).returncode == 0:
            return
        sleep(READY_SLEEP_S)
    raise AgentError("ready_timeout")


def apply(cfg: Config, runner: Runner, sleep: Callable[[float], None]) -> None:
    """Verify, write, compose up, probe. Raises AgentError on any failure."""
    write_atomic(DOCKER_CONFIG_DIR / "config.json", cfg.docker_config_json.encode(), 0o600)
    env = {"DOCKER_CONFIG": str(DOCKER_CONFIG_DIR)}
    verify_image(runner, ensure_cosign(cfg.cosign), cfg, env)
    verify_main_ancestry(cfg)
    changed = write_files(cfg.files)
    ensure_free_space(runner)
    compose(runner, cfg, env, "pull", "--quiet")
    compose_up(runner, cfg, env)
    remove_legacy_networks(runner)
    restart = services_to_restart(changed)
    if restart:
        compose(runner, cfg, env, "restart", *restart)
    probe_ready(runner, cfg, sleep)


def drain(
    cfg: Config,
    request: str,
    runner: Runner,
    now: Callable[[], float],
    sleep: Callable[[float], None],
) -> int:
    """Stop the app and let Litestream ship the last frames; report ``drained``."""
    status = read_status()
    done = status.get("drain")
    if (
        read_text(DRAINED_FILE) == request
        and status.get("state") == "drained"
        and isinstance(done, dict)
        and done.get("request") == request
    ):
        return 0
    # Marker first: a drain that fails after the stop must still re-apply later.
    write_atomic(DRAINED_FILE, request.encode(), 0o644)
    restore = read_restore_report()
    current = running_ref(runner, cfg.app_container)
    write_status(
        build_status(
            cfg,
            "draining",
            current,
            "",
            now(),
            restore=restore,
            drain={"request": request, "at": ""},
        )
    )
    env = {"DOCKER_CONFIG": str(DOCKER_CONFIG_DIR)}
    try:
        compose(runner, cfg, env, "stop", "app")
    except AgentError as exc:
        raise AgentError("drain_stop", str(exc)) from exc
    if not container_running(runner, LITESTREAM_CONTAINER):
        raise AgentError("drain_litestream", "not running before the settle")
    sleep(DRAIN_SETTLE_S)
    if not container_running(runner, LITESTREAM_CONTAINER):
        raise AgentError("drain_litestream", "stopped during the settle")
    write_status(
        build_status(
            cfg,
            "drained",
            current,
            "",
            now(),
            restore=restore,
            drain={"request": request, "at": utc(now())},
        )
    )
    print(f"bp-agent: drained for request {request}")
    return 0


def converge(
    runner: Runner = run,
    now: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    cfg: Config | None = None
    request: str | None = None
    try:
        cfg = parse_config(fetch_metadata(CONFIG_KEY))
        request = parse_drain_request(fetch_optional(DRAIN_KEY))
        if request is not None:
            return drain(cfg, request, runner, now, sleep)
        current = running_ref(runner, cfg.app_container)
        # A drained host's stopped app still reports its image: re-apply.
        if not DRAINED_FILE.exists() and is_converged(cfg, read_text(APPLIED_FILE), current):
            if not STATUS_FILE.exists():
                write_status(
                    build_status(cfg, "ok", current, "", now(), restore=read_restore_report())
                )
                ensure_host_hygiene(runner)
                prune_images(runner)
            return 0
        failure = read_failure()
        # Undrain must not wait out an earlier apply's back-off (app is down).
        if not DRAINED_FILE.exists() and in_backoff(cfg, failure, now()):
            return 0
        write_status(
            build_status(cfg, "applying", current, "", now(), restore=read_restore_report())
        )
        apply(cfg, runner, sleep)
    except Exception as exc:  # every failure must end in a failed status
        err = exc if isinstance(exc, AgentError) else AgentError("internal", repr(exc))
        print(f"bp-agent: {err}", file=sys.stderr)
        # A drain failure arms no back-off: the undrain re-apply must not wait.
        if cfg is not None and not err.code.startswith("drain_"):
            failure = next_failure(cfg, read_failure(), now())
            write_atomic(FAILURE_FILE, json.dumps(dataclasses.asdict(failure)).encode(), 0o600)
        write_status(
            build_status(
                cfg,
                "failed",
                running_ref(runner, cfg.app_container) if cfg else "",
                err.code,
                now(),
                error_detail=scrub_detail(err.detail) if err.code in DETAIL_CODES else "",
                restore=read_restore_report(),
                # CI matches a drain failure to its own request (wait-drained).
                drain={"request": request, "at": ""}
                if request and err.code.startswith("drain_")
                else None,
            )
        )
        return 1
    write_atomic(APPLIED_FILE, cfg.generation.encode(), 0o644)
    FAILURE_FILE.unlink(missing_ok=True)
    DRAINED_FILE.unlink(missing_ok=True)
    write_status(
        build_status(
            cfg,
            "ok",
            running_ref(runner, cfg.app_container),
            "",
            now(),
            restore=read_restore_report(),
        )
    )
    print(f"bp-agent: applied generation {cfg.generation[:12]} ({cfg.image_ref})")
    ensure_host_hygiene(runner)
    prune_images(runner)
    upload_diagnostics(cfg, runner, now())
    return 0


if __name__ == "__main__":
    sys.exit(converge())
