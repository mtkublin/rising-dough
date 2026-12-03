"""TEMPORARY WebKit CSP probe (T-UR99 regression); deleted before the fix lands."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from budget_planner.web.middleware.csrf import CSRF_DEV_COOKIE_NAME, CSRF_FORM_FIELD
from tests.auth_support import TEST_EMAIL, TEST_PASSWORD

_EV = """
const ST = () => new Error().stack.split(String.fromCharCode(10)).slice(1, 4).join(' | ');
const _sa = Element.prototype.setAttribute;
Element.prototype.setAttribute = function (n, v) {
  if (String(n).toLowerCase() === 'style') {
    console.error('SETATTR style ' + this.tagName + '#' + this.id + ' ' + ST());
  }
  return _sa.call(this, n, v);
};
const _sp = CSSStyleDeclaration.prototype.setProperty;
CSSStyleDeclaration.prototype.setProperty = function (n, v, i) {
  console.error('SETPROP ' + n + ' ' + ST());
  return _sp.call(this, n, v, i);
};
new MutationObserver((ms) => ms.forEach((m) => {
  console.error('MUT style ' + m.target.tagName + '#' + m.target.id);
})).observe(document, {attributes: true, attributeFilter: ['style'], subtree: true});
document.addEventListener('securitypolicyviolation', (e) => {
  console.error('EV ' + e.effectiveDirective + ' line=' + e.lineNumber + ' ' + e.target.tagName);
});
"""


def _run(
    browser: Any, base_url: str, path: str, *, abort: tuple[str, ...] = (), js: bool = True
) -> list[str]:
    ctx = browser.new_context(java_script_enabled=js)
    ctx.request.get(f"{base_url}/healthz")
    token = next(c["value"] for c in ctx.cookies() if c["name"] == CSRF_DEV_COOKIE_NAME)
    ctx.request.post(
        f"{base_url}/auth/login",
        form={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "next": "/today",
            CSRF_FORM_FIELD: token,
        },
        headers={"Origin": base_url},
        max_redirects=0,
    )
    ctx.add_init_script(_EV)
    pg = ctx.new_page()
    msgs: list[str] = []
    pg.on(
        "console",
        lambda m: msgs.append(
            f"{m.type}: {m.text[:90]} @ {m.location.get('url')}:{m.location.get('lineNumber')}"
        ),
    )
    for pat in abort:
        pg.route(pat, lambda r: r.abort())
    pg.goto(f"{base_url}{path}")
    pg.wait_for_timeout(800)
    if path == "/ledger":
        pg.set_viewport_size({"width": 375, "height": 800})
        pg.wait_for_timeout(300)
    out = list(msgs)
    ctx.close()
    return out


def test_probe(
    request: pytest.FixtureRequest, _browser: Any, live_server: tuple[str, Path]
) -> None:
    if request.config.getoption("--e2e-browser") != "webkit":
        pytest.skip("webkit only")
    base_url, _ = live_server
    report = []
    cases: list[tuple[str, dict[str, Any]]] = [
        ("plain", {}),
        ("no htmx core", {"abort": ("**/htmx-2*.js",)}),
        ("no htmx-csrf", {"abort": ("**/htmx-csrf.js",)}),
        ("no csrf.js", {"abort": ("**/rd/js/csrf.js",)}),
    ]
    for label, kw in cases:
        for path in ("/ledger",):
            report.append(f"== {label} {path}")
            report += _run(_browser, base_url, path, **kw)
    pytest.fail("\n".join(report))
