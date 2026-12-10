"""Snapshot decode, sanitize and mask (T-FB13)."""

from __future__ import annotations

import gzip
from pathlib import Path

from budget_planner.domain.snapshot import decode, mask, sanitize

FIXTURE = Path(__file__).parents[2] / "fixtures" / "snapshots" / "ledger.html"


def test_decode_roundtrip() -> None:
    result = decode(gzip.compress("héllo".encode()))
    assert (result.status, result.text) == ("ok", "héllo")


def test_decode_exact_limit_ok_and_over_is_too_large() -> None:
    assert decode(gzip.compress(b"a" * 100), max_raw=100).status == "ok"
    assert decode(gzip.compress(b"a" * 101), max_raw=100).status == "too_large"


def test_decode_bomb_is_too_large() -> None:
    bomb = gzip.compress(b"\0" * (50 * 1024 * 1024))
    assert len(bomb) < 100 * 1024
    assert decode(bomb).status == "too_large"


def test_decode_invalid() -> None:
    assert decode(b"not gzip").status == "invalid"
    assert decode(gzip.compress(b"abcdef" * 50)[:-10]).status == "invalid"
    assert decode(gzip.compress(b"\xff\xfe")).status == "invalid"


def test_sanitize_removes_secrets_and_scripts() -> None:
    out = sanitize(FIXTURE.read_text())
    for gone in (
        "CSRFSECRET123",
        "NONCEVAL9",
        "hunter2pass",
        "HIDDENTOKEN",
        "alert(1)",
        "steal()",
        "javascript:",
        "<script",
        "<iframe",
        "evil.example",
        "Secret draft",
        "inner",
        "<dialog",
    ):
        assert gone not in out
    assert '<link rel="stylesheet" href="/static/app.css">' in out
    assert "<p>after</p>" in out
    assert "5,014.55" in out


def test_mask_ledger_fragment() -> None:
    out = mask(sanitize(FIXTURE.read_text()))
    assert "<td>0,000.00</td>" in out
    assert "<td>xxxxxxxx</td>" in out
    assert '<td title="xxxx x0">xxxxxx xxxx</td>' in out
    assert '<div class="rd-tab">actual 000</div>' in out
    assert "<th>Amount</th>" in out
    assert "<h1>Ledger 0000</h1>" in out
    assert 'data-view="xxxxxx.xxxxxx"' in out
    assert "<p>xxxxx</p>" in out
    assert 'rel="stylesheet"' in out


def test_mask_keeps_entities_and_style() -> None:
    assert (
        mask("<p>a &amp; b 7</p><style>.a{color:red}</style>")
        == "<p>x &amp; x 0</p><style>.a{color:red}</style>"
    )
