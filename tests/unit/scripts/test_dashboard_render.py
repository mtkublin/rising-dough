"""Dashboard renderer (T-PD04): every section's link and number, escaping, unavailable."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("render", ROOT / "scripts/dashboard/render.py")
assert _spec is not None and _spec.loader is not None
ren = importlib.util.module_from_spec(_spec)
sys.modules["render"] = ren
_spec.loader.exec_module(ren)

GH = "https://github.com/mtkublin/rising-dough"
EVIL = "<script>alert(1)</script>"


def data() -> dict[str, Any]:
    return {
        "generated_at": "2027-01-09T12:34:56+01:00",
        "milestones": {
            "items": [
                {
                    "title": "3.9.0 Guide",
                    "due": "2027-02-01",
                    "open": 1,
                    "closed": 3,
                    "slip": True,
                    "features": [{"number": 225, "title": "Guide", "url": f"{GH}/issues/225"}],
                }
            ]
        },
        "counts": {
            "items": {
                "open_bugs": {
                    "label": "Open bugs",
                    "count": 37,
                    "query": "q",
                    "url": f"{GH}/issues?q=bug",
                }
            }
        },
        "waiting": {
            "items": [
                {
                    "number": 630,
                    "title": EVIL,
                    "url": f"{GH}/issues/630",
                    "line": "Not before: 2027-01-10",
                    "due": True,
                }
            ]
        },
        "release": {
            "items": {
                "prod_version": "v3.7.1",
                "prod_state": "live",
                "status_url": "https://app.example.org/.well-known/bp-deploy-status.json",
                "latest_tag": "v3.7.1",
                "tag_url": f"{GH}/releases/tag/v3.7.1",
                "merged_since_tag": [{"number": 640, "title": "Fix", "url": f"{GH}/pull/640"}],
                "merged_url": f"{GH}/pulls?q=merged",
            }
        },
        "prs": {
            "items": [
                {
                    "number": 641,
                    "title": "Add x",
                    "url": f"{GH}/pull/641",
                    "draft": False,
                    "checks": "FAILURE",
                    "ready": False,
                }
            ]
        },
        "stuck": {
            "items": {
                "stale_in_progress": [
                    {
                        "number": 650,
                        "title": "Old",
                        "url": f"{GH}/issues/650",
                        "updated": "2026-11-01",
                    }
                ],
                "todo_failing_dor": [
                    {
                        "number": 651,
                        "title": "Vague",
                        "url": f"{GH}/issues/651",
                        "problems": ["no AC"],
                    }
                ],
            }
        },
        "health": {
            "items": [
                {
                    "name": "ci",
                    "label": "CI on main",
                    "conclusion": "success",
                    "date": "2027-01-09",
                    "url": f"{GH}/actions/runs/1",
                }
            ]
        },
        "guard_debt": {"items": {"entries": 123, "delta_7d": -4, "url": f"{GH}/blob/main/a"}},
    }


def test_each_section_link_and_number() -> None:
    out = ren.render(data())
    for needle in (
        f'href="{GH}/issues/225"',
        "#225 Guide",
        "3.9.0 Guide",
        "3/4 closed",
        "slipping",
        f'href="{GH}/issues?q=bug"',
        "<b>37</b>Open bugs",
        f'href="{GH}/issues/630"',
        "#630",
        "Not before: 2027-01-10",
        "v3.7.1",
        f'href="{GH}/releases/tag/v3.7.1"',
        f'href="{GH}/pull/640"',
        "Merged since the tag (1)",
        f'href="{GH}/pull/641"',
        "#641 Add x",
        "FAILURE",
        f'href="{GH}/issues/650"',
        "updated 2026-11-01",
        f'href="{GH}/issues/651"',
        "no AC",
        "CI on main: success",
        f'href="{GH}/actions/runs/1"',
        "123 allowlist entries",
        "-4",
        "Generated 2027-01-09 11:34 UTC",
    ):
        assert needle in out, needle
    assert "unavailable" not in out


def test_title_is_escaped() -> None:
    out = ren.render(data())
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    assert "<script" not in out


def test_quote_in_attribute_cannot_break_out() -> None:
    d = data()
    d["prs"]["items"][0]["url"] = 'https://x.example/"onmouseover="alert(1)'
    out = ren.render(d)
    assert 'href="https://x.example/&quot;onmouseover=&quot;alert(1)"' in out


def test_non_https_url_is_not_a_link() -> None:
    d = data()
    d["prs"]["items"][0]["url"] = "javascript:alert(1)"
    out = ren.render(d)
    assert 'href="javascript' not in out
    assert "#641 Add x" in out


def test_unavailable_and_missing_sections() -> None:
    d = data()
    d["prs"] = {"unavailable": True, "error": "boom"}
    del d["health"]
    out = ren.render(d)
    assert out.count("unavailable") == 2
    assert "boom" not in out
    assert "#225 Guide" in out


def test_empty_json_renders_all_unavailable() -> None:
    out = ren.render({})
    assert out.count("unavailable") == 8
    assert "Generated unknown" in out


def test_cli_writes_file(tmp_path: Path) -> None:
    src = tmp_path / "d.json"
    src.write_text(json.dumps(data()))
    dest = tmp_path / "site" / "index.html"
    assert ren.main(["--in", str(src), "--out", str(dest)]) == 0
    assert "#641 Add x" in dest.read_text()


def test_prod_badge_for_tag() -> None:
    assert ren.prod_badge(data()) == {
        "schemaVersion": 1,
        "label": "prod",
        "message": "v3.7.1",
        "color": "blue",
    }


def test_prod_badge_unavailable_release() -> None:
    d = data()
    d["release"] = {"unavailable": True, "error": "boom"}
    assert ren.prod_badge(d) == {
        "schemaVersion": 1,
        "label": "prod",
        "message": "unavailable",
        "color": "lightgrey",
    }


def test_prod_badge_missing_release() -> None:
    d = data()
    del d["release"]
    assert ren.prod_badge(d) == {
        "schemaVersion": 1,
        "label": "prod",
        "message": "unavailable",
        "color": "lightgrey",
    }


def test_prod_badge_null_version_is_unavailable() -> None:
    d = data()
    d["release"]["items"]["prod_version"] = None
    assert ren.prod_badge(d)["message"] == "unavailable"


def test_cli_writes_prod_badge_next_to_index(tmp_path: Path) -> None:
    src = tmp_path / "d.json"
    src.write_text(json.dumps(data()))
    dest = tmp_path / "site" / "index.html"
    assert ren.main(["--in", str(src), "--out", str(dest)]) == 0
    badge = json.loads((tmp_path / "site" / "badges" / "prod.json").read_text())
    assert badge == {"schemaVersion": 1, "label": "prod", "message": "v3.7.1", "color": "blue"}
