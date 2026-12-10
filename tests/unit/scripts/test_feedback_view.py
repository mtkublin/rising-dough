"""feedback view: version and path resolution, static checkout, CSP on the served page (T-FB25)."""

from __future__ import annotations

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


def test_snapshot_path_exact() -> None:
    assert M.snapshot_path(RID) == "snapshots/abc_123-XY.html"


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "a b", "x" * 65])
def test_bad_report_id_rejected(bad: str) -> None:
    with pytest.raises(M.ViewError):
        M.snapshot_path(bad)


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
            return json.dumps([{"body": _body()}]).encode()
        if argv[:2] == ["gh", "api"]:
            return b"<p>page</p>"
        assert argv[:3] == ["git", "archive", "--format=tar"]
        return _tar({f"{M.STATIC_DIR}/app.css": b"body{}", "other/x": b"no"})

    ref = M.prepare(RID, tmp_path, run)

    assert ref == "v3.6.0"
    assert (tmp_path / "snapshot.html").read_text() == "<p>page</p>"
    assert (tmp_path / "static" / "app.css").read_bytes() == b"body{}"
    assert not (tmp_path / "static" / "x").exists()
    assert calls[1][-1] == (
        "repos/{owner}/{repo}/contents/snapshots/abc_123-XY.html?ref=feedback-snapshots"
    )
    assert calls[2] == ["git", "archive", "--format=tar", "v3.6.0", M.STATIC_DIR]
    assert all(c[0] in ("gh", "git") and "POST" not in c and "PATCH" not in c for c in calls)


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
