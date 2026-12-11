"""Open a feedback report's page snapshot against its app version's CSS (T-FB25, ADR-0182).

Operator-run, read-only: ``gh`` reads the issue and its snapshot comments (T-FB33), ``git archive``
reads that version's ``web/static`` from the local clone. The comment parts are joined in order,
the sha256 of the gzip bytes is checked, then the page is gunzipped. Nothing is written to GitHub.
The snapshot is served from a temp dir on 127.0.0.1 with a CSP that forbids scripts, remote loads,
forms and framing (``script-src 'none'``, ``sandbox allow-same-origin``), so nothing
in it runs and nothing is fetched from the web.

Usage: view.py <report-id> [--port N]
"""

from __future__ import annotations

import argparse
import base64
import functools
import gzip
import hashlib
import http.server
import io
import json
import re
import subprocess  # nosec B404 - gh and git CLIs, fixed argument lists, no shell
import sys
import tarfile
import tempfile
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

STATIC_DIR = "src/budget_planner/web/static"
HOST = "127.0.0.1"
# A bare ``sandbox`` gives the page an opaque origin, so ``'self'`` matches nothing and the app
# fonts and the /static/ icon sprite are blocked. ``allow-same-origin`` restores the origin; scripts
# stay off (no ``allow-scripts``, ``script-src 'none'``), forms and framing stay blocked, and the
# server is localhost-only, so nothing in the snapshot runs or reaches the network.
CSP = (
    "default-src 'none'; script-src 'none'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'; sandbox allow-same-origin"
)
APP_STYLESHEETS = (
    '<link rel="stylesheet" href="/static/rd/css/app.bundle.css">'
    '<link rel="stylesheet" href="/static/rd/app/overrides.css">'
)
_STYLESHEET_LINK = re.compile(r"<link\s[^>]*rel=[\"']?stylesheet", re.IGNORECASE)
_HEAD_END = re.compile(r"</head\s*>", re.IGNORECASE)
_REPORT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_VERSION_ROW = re.compile(r"^\| app version \| (?P<v>[^|]+?) \|\s*$", re.MULTILINE)
_TAG = re.compile(r"v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?")
_SHA = re.compile(r"sha-(?P<sha>[0-9a-f]{4,40})")
_PART = re.compile(
    r"<!-- rd-snapshot:(?P<rid>[A-Za-z0-9_-]{1,64}) part (?P<i>\d+)/(?P<n>\d+) "
    r"sha256:(?P<sha>[0-9a-f]{64}) -->"
)
_FENCE = re.compile(r"```\n(?P<data>[A-Za-z0-9+/=]*)\n```")


class ViewError(Exception):
    """A readable failure: bad id, no matching issue, unknown version."""


Run = Callable[[Sequence[str]], bytes]


def run_cmd(argv: Sequence[str]) -> bytes:
    done = subprocess.run(  # noqa: S603  # nosec B603 (fixed gh/git argv, no shell)
        list(argv), check=True, capture_output=True
    )
    return done.stdout


def check_report_id(report_id: str) -> str:
    if not _REPORT_ID.fullmatch(report_id):
        raise ViewError(f"invalid report id: {report_id!r}")
    return report_id


def parse_version(body: str, report_id: str) -> str:
    """The app version from the issue body table; the row must belong to ``report_id``."""
    if f"| report id | {report_id} |" not in body:
        raise ViewError(f"issue body does not carry report id {report_id}")
    found = _VERSION_ROW.search(body)
    if not found:
        raise ViewError("issue body has no app version row")
    return found.group("v").strip()


def version_to_ref(version: str) -> str:
    """Map the reported version to a git ref: a tag, a ``sha-<short>`` commit, or main for dev."""
    if _TAG.fullmatch(version):
        return version
    sha = _SHA.fullmatch(version)
    if sha:
        return sha.group("sha")
    if version == "dev":
        return "main"
    raise ViewError(f"cannot map app version {version!r} to a git ref")


def find_issue(report_id: str, run: Run = run_cmd) -> tuple[int, str]:
    """``(number, body)`` of the issue whose field table carries ``report_id``."""
    check_report_id(report_id)
    out = run(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "all",
            "--limit",
            "5",
            "--search",
            f"{report_id} in:body",
            "--json",
            "number,body",
        ]
    )
    for issue in json.loads(out or b"[]"):
        if f"| report id | {report_id} |" in issue["body"]:
            return int(issue["number"]), str(issue["body"])
    raise ViewError(f"no issue found for report id {report_id}")


def join_parts(report_id: str, bodies: Sequence[str]) -> str:
    """The page html from the issue's comment bodies: order, completeness and digest checked."""
    check_report_id(report_id)
    found: dict[int, str] = {}
    total = 0
    digest = ""
    for body in bodies:
        marker = _PART.search(body)
        if marker is None or marker.group("rid") != report_id:
            continue
        fence = _FENCE.search(body)
        if fence is None:
            raise ViewError(f"snapshot part {marker.group('i')} has no data block")
        index, count = int(marker.group("i")), int(marker.group("n"))
        if total and (count != total or marker.group("sha") != digest):
            raise ViewError("snapshot parts disagree on the part count or the digest")
        total, digest = count, marker.group("sha")
        found.setdefault(index, fence.group("data"))
    if not found:
        raise ViewError(f"no snapshot comments found for report id {report_id}")
    missing = [i for i in range(1, total + 1) if i not in found]
    if missing:
        raise ViewError(f"snapshot part(s) missing: {', '.join(map(str, missing))} of {total}")
    gz = base64.b64decode("".join(found[i] for i in range(1, total + 1)))
    if hashlib.sha256(gz).hexdigest() != digest:
        raise ViewError("snapshot digest mismatch: the comments were changed or are damaged")
    try:
        return gzip.decompress(gz).decode("utf-8")
    except (OSError, EOFError, UnicodeDecodeError):
        raise ViewError("snapshot is not valid gzip text") from None


def with_stylesheets(html: str) -> str:
    """Snapshots filed before T-FB34 carry no stylesheet link: add the app's, once, in the head."""
    if _STYLESHEET_LINK.search(html):
        return html
    return _HEAD_END.sub(lambda m: APP_STYLESHEETS + m.group(0), html, count=1)


def fetch_snapshot(report_id: str, number: int, run: Run = run_cmd) -> str:
    raw = run(["gh", "issue", "view", str(number), "--json", "comments"])
    comments = json.loads(raw or b"{}").get("comments", [])
    return join_parts(report_id, [str(c.get("body", "")) for c in comments])


def extract_static(ref: str, dest: Path, run: Run = run_cmd) -> None:
    """Check out ``STATIC_DIR`` at ``ref`` into ``dest/static`` (fetched when not local)."""
    try:
        data = run(["git", "archive", "--format=tar", ref, STATIC_DIR])
    except subprocess.CalledProcessError:
        run(["git", "fetch", "--quiet", "origin", ref])
        data = run(["git", "archive", "--format=tar", "FETCH_HEAD", STATIC_DIR])
    target = dest / "static"
    target.mkdir(parents=True, exist_ok=True)
    prefix = STATIC_DIR + "/"
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar.getmembers():
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            rel = Path(member.name[len(prefix) :])
            if rel.is_absolute() or ".." in rel.parts:
                continue
            out = target / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            extracted = tar.extractfile(member)
            if extracted is not None:
                out.write_bytes(extracted.read())


class _Handler(http.server.SimpleHTTPRequestHandler):
    """Serves ``/`` (the snapshot) and ``/static/...``; every response carries the CSP."""

    def end_headers(self) -> None:
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        if path.split("?", 1)[0] in ("/", ""):
            path = "/snapshot.html"
        return super().translate_path(path)

    def log_message(self, format: str, *args: object) -> None:
        del format, args  # quiet: the URL line is the only output


def make_server(root: Path, port: int = 0) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(_Handler, directory=str(root))
    return http.server.ThreadingHTTPServer((HOST, port), handler)


def prepare(report_id: str, root: Path, run: Run = run_cmd) -> str:
    """Fetch the snapshot and its CSS into ``root``; return the git ref used."""
    number, body = find_issue(report_id, run)
    ref = version_to_ref(parse_version(body, report_id))
    (root / "snapshot.html").write_text(
        with_stylesheets(fetch_snapshot(report_id, number, run)), encoding="utf-8"
    )
    extract_static(ref, root, run)
    return ref


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_id")
    parser.add_argument("--port", type=int, default=0, help="default: a free port")
    args = parser.parse_args(argv)
    try:
        with tempfile.TemporaryDirectory(prefix="feedback-view-") as tmp:
            root = Path(tmp)
            ref = prepare(args.report_id, root)
            server = make_server(root, args.port)
            print(f"report {args.report_id}: CSS from {ref}")
            print(f"http://{HOST}:{server.server_address[1]}/  (Ctrl-C to stop)")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                thread.join()
            except KeyboardInterrupt:
                server.shutdown()
    except (ViewError, subprocess.CalledProcessError) as exc:
        print(f"feedback-view: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
