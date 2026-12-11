"""feedback view: version and path resolution, static checkout, CSP on the served page (T-FB25)."""

from __future__ import annotations

import base64
import gzip
import hashlib
import importlib.util
import io
import json
import sys
import tarfile
import threading
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "feedback" / "view.py"
    spec = importlib.util.spec_from_file_location("feedback_view", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


M = _load()
RID = "abc_123-XY"


def _body(version: str = "v3.6.0", rid: str = RID) -> str:
    return (
        "text\n\n| field | value |\n| --- | --- |\n"
        f"| app version | {version} |\n| theme | dark |\n| report id | {rid} |\n"
    )


def _tar(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _parts(html: str, rid: str = RID, size: int = 20) -> list[str]:
    """Comment bodies as the server writes them, with a small part size to force several."""
    gz = gzip.compress(html.encode(), mtime=0)
    digest = hashlib.sha256(gz).hexdigest()
    text = base64.b64encode(gz).decode()
    chunks = [text[i : i + size] for i in range(0, len(text), size)]
    return [
        f"<!-- rd-snapshot:{rid} part {i}/{len(chunks)} sha256:{digest} -->\n"
        f"<details><summary>page snapshot (part {i}/{len(chunks)})</summary>\n\n"
        f"```\n{c}\n```\n\n</details>\n"
        for i, c in enumerate(chunks, start=1)
    ]


HTML = "<main><p>0000 xxxx</p></main>" * 5


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "a b", "x" * 65])
def test_bad_report_id_rejected(bad: str) -> None:
    with pytest.raises(M.ViewError):
        M.check_report_id(bad)


def test_join_parts_in_order_ignores_other_comments_and_reports() -> None:
    parts = _parts(HTML)
    assert len(parts) >= 3
    bodies = ["user-note: hello", _parts("<p>other</p>", rid="other")[0], *reversed(parts)]
    assert M.join_parts(RID, bodies) == HTML


def test_join_parts_digest_mismatch() -> None:
    parts = _parts(HTML)
    parts[1] = parts[1].replace("```\n", "```\nAAAA", 1)
    with pytest.raises(M.ViewError, match="digest mismatch"):
        M.join_parts(RID, parts)


def test_join_parts_missing_part() -> None:
    parts = _parts(HTML)
    with pytest.raises(M.ViewError, match=r"missing: 2 of"):
        M.join_parts(RID, [parts[0], *parts[2:]])


def test_join_parts_none_found() -> None:
    with pytest.raises(M.ViewError, match="no snapshot comments"):
        M.join_parts(RID, ["user-note: hi"])


def test_parse_version() -> None:
    assert M.parse_version(_body("v3.6.0"), RID) == "v3.6.0"
    with pytest.raises(M.ViewError):
        M.parse_version(_body(rid="other"), RID)
    with pytest.raises(M.ViewError):
        M.parse_version(f"| report id | {RID} |\n", RID)


@pytest.mark.parametrize(
    ("version", "ref"),
    [("v3.6.0", "v3.6.0"), ("sha-1a2b3c4", "1a2b3c4"), ("dev", "main")],
)
def test_version_to_ref(version: str, ref: str) -> None:
    assert M.version_to_ref(version) == ref


def test_unknown_version_rejected() -> None:
    with pytest.raises(M.ViewError):
        M.version_to_ref("--upload-pack=x")


def test_prepare_runs_read_only_commands_and_writes_files(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def run(argv: Sequence[str]) -> bytes:
        calls.append(list(argv))
        if argv[:3] == ["gh", "issue", "list"]:
            return json.dumps([{"number": 12, "body": _body()}]).encode()
        if argv[:3] == ["gh", "issue", "view"]:
            comments = [{"body": b} for b in ["note", *_parts("<p>page</p>")]]
            return json.dumps({"comments": comments}).encode()
        assert argv[:3] == ["git", "archive", "--format=tar"]
        return _tar({f"{M.STATIC_DIR}/app.css": b"body{}", "other/x": b"no"})

    ref = M.prepare(RID, tmp_path, run)

    assert ref == "v3.6.0"
    assert (tmp_path / "snapshot.html").read_text() == "<p>page</p>"
    assert (tmp_path / "static" / "app.css").read_bytes() == b"body{}"
    assert not (tmp_path / "static" / "x").exists()
    assert calls[1] == ["gh", "issue", "view", "12", "--json", "comments"]
    assert calls[2] == ["git", "archive", "--format=tar", "v3.6.0", M.STATIC_DIR]
    assert all(c[0] in ("gh", "git") and "POST" not in c and "PATCH" not in c for c in calls)


def test_with_stylesheets_injects_into_the_head_when_none() -> None:
    out = M.with_stylesheets("<html><head><meta charset=utf-8></head><body>x</body></html>")
    assert out == (
        "<html><head><meta charset=utf-8>"
        '<link rel="stylesheet" href="/static/rd/css/app.bundle.css">'
        '<link rel="stylesheet" href="/static/rd/app/overrides.css">'
        "</head><body>x</body></html>"
    )


def test_with_stylesheets_keeps_a_snapshot_that_has_them() -> None:
    html = '<head><link rel="stylesheet" href="/static/a.css"></head><body></body>'
    assert M.with_stylesheets(html) == html


def test_served_snapshot_has_script_blocking_csp(tmp_path: Path) -> None:
    (tmp_path / "snapshot.html").write_text("<p>hi</p><script>x()</script>")
    (tmp_path / "static").mkdir()
    (tmp_path / "static" / "app.css").write_text("a{}")
    server = M.make_server(tmp_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        for path, body in (("/", b"<p>hi</p><script>x()</script>"), ("/static/app.css", b"a{}")):
            url = f"http://127.0.0.1:{port}{path}"
            with urllib.request.urlopen(url) as resp:  # loopback test server
                assert resp.read() == body
                csp = resp.headers["Content-Security-Policy"]
                assert "script-src 'none'" in csp
                assert "sandbox" in csp
                assert "default-src 'none'" in csp
    finally:
        server.shutdown()
        server.server_close()


def test_csp_string_is_exact() -> None:
    assert M.CSP == (
        "default-src 'none'; script-src 'none'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'; sandbox allow-same-origin"
    )
