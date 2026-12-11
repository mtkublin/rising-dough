"""First-party static assets carry the release in their URL (T-FB30, #573).

The static mount sends ETag and Last-Modified but no Cache-Control, so Chrome may keep the previous
release's CSS bundle next to new HTML: the help menu then rendered in the flow and grew the header.
Every template link to ``/static`` goes through the ``asset`` filter, which appends
``?v=<app version>``.
"""

from __future__ import annotations

import re
from pathlib import Path

from budget_planner.config import Settings
from budget_planner.web.templating import build_jinja_env, versioned_asset_url

TEMPLATES = Path(__file__).resolve().parents[3] / "src" / "budget_planner" / "web" / "templates"
STATIC_REF = re.compile(r"url_for\('static', path='[^']+'\)(?P<tail>[^}]*)\}\}")


def test_versioned_asset_url_appends_the_version_query() -> None:
    assert versioned_asset_url("/static/rd/css/app.bundle.css", "3.6.1") == (
        "/static/rd/css/app.bundle.css?v=3.6.1"
    )
    assert versioned_asset_url("/static/a.js?x=1", "3.6.1") == "/static/a.js?x=1&v=3.6.1"
    assert versioned_asset_url("/static/a.js", "1 2") == "/static/a.js?v=1%202"


def test_asset_filter_uses_the_app_version_setting() -> None:
    env = build_jinja_env(Settings(_env_file=None, app_version="9.9.9"))
    html = env.from_string("<link href=\"{{ '/static/rd/css/app.bundle.css' | asset }}\">").render()
    assert html == '<link href="/static/rd/css/app.bundle.css?v=9.9.9">'


def test_every_static_link_in_the_templates_is_versioned() -> None:
    seen = 0
    unversioned: list[str] = []
    for path in sorted(TEMPLATES.rglob("*.html")):
        for match in STATIC_REF.finditer(path.read_text(encoding="utf-8")):
            seen += 1
            if match.group(0).count(".woff2") and "| asset" not in match.group("tail"):
                continue  # font preloads must equal the @font-face URLs in the CSS (LCP budget)
            if "| asset" not in match.group("tail"):
                unversioned.append(f"{path.relative_to(TEMPLATES)}: {match.group(0)}")
    assert seen >= 40  # the layouts and pages link css and js this way
    assert unversioned == []
