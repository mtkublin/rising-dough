"""base.html must work under the strict prod CSP (T-D140a, ADR-0113)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag
from fastapi.testclient import TestClient

_SELF_HOSTS = ("", "testserver")


def test_base_has_no_external_assets_or_inline_script(client: TestClient) -> None:
    r = client.get("/today")
    assert r.status_code == 200
    soup = BeautifulSoup(r.text, "html.parser")
    # Scope: scripts owned by base.html (direct children of head/body). Inline
    # scripts inside page partials are covered by T-D140b / the e2e CSP guard.
    base_scripts = [
        s
        for s in soup.find_all("script")
        if s.parent is not None and s.parent.name in ("head", "body")
    ]
    assert base_scripts
    for script in base_scripts:
        src = str(script.get("src") or "")
        assert src, "inline <script> in base.html"
    for script in soup.find_all("script", src=True):
        assert urlparse(str(script["src"])).netloc in _SELF_HOSTS
    for link in soup.find_all("link", rel="stylesheet"):
        assert urlparse(str(link.get("href", ""))).netloc in _SELF_HOSTS
    for tag in (*soup.find_all("script", src=True), *soup.find_all("link", href=True)):
        url = str(tag.get("src") or tag.get("href"))
        assert "fonts.googleapis.com" not in url
        assert "unpkg.com" not in url


def test_base_declares_htmx_config_and_today_attribute(client: TestClient) -> None:
    soup = BeautifulSoup(client.get("/today").text, "html.parser")
    meta = soup.find("meta", attrs={"name": "htmx-config"})
    assert isinstance(meta, Tag)
    assert '"allowEval": false' in str(meta["content"])
    config = json.loads(str(meta["content"]))
    assert config["attributesToSettle"] == ["class", "width", "height"]
    body = soup.body
    assert body is not None
    assert body.get("data-today-local")


_WEB = Path(__file__).resolve().parents[3] / "src" / "budget_planner" / "web"
_CSSOM_FILES = {"row-menu.js", "app-year-cell.js", "guide-spotlight.js"}


def test_no_inline_style_in_templates_or_js() -> None:
    """Our markup stays free of inline styles (ADR-0113 2026-12-03, WEBKIT).

    The CSP allows ``style-src-attr 'unsafe-inline'`` only for WebKit's own select styling.
    """
    templates = (_WEB / "templates").rglob("*.html")
    assert [p.name for p in templates if re.search(r"\sstyle\s*=", p.read_text())] == []
    offenders: list[str] = []
    for js in (_WEB / "static").rglob("*.js"):
        text = js.read_text()
        if re.search(r"setAttribute\(\s*['\"]style|cssText", text):
            offenders.append(js.name)
        if js.name not in _CSSOM_FILES and re.search(r"\.style\.", text):
            offenders.append(js.name)
    assert offenders == []
