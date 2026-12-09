"""Render the invite email for the fixed sample and check it against the design package (T-IE18).

``mail_preview.py [OUT]`` writes ``invite.txt``, ``invite.html`` and a multipart ``invite.eml``
(default ``build/mail-preview/``). ``--check`` also screenshots ``invite.html`` in Chromium at
680 px in light and emulated dark and compares each with ``docs/design/invite-email/pages/email/
invite.html`` at the same width and theme, using the handoff comparison
(``scripts/ci/check_handoff.py`` and ``tests/visual/handoff.py``: pixel ratio and largest
cluster; the package's ``[[deviation]]`` ratio applies when it sets one). The email uses system
font stacks (IE3), the package the vendored brand fonts, so the package page gets a
preview-only style that sets its font-family to the email's stacks (and hides the canvas
annotation chip, which is not email body); nothing is injected into the email. Also fails on any
network request, console error, horizontal scroll at 375 and 600 px, and when the
no-``<style>`` variant (Gmail-like clients) hides the CTA text or the raw link.

Exit 1 on any failure; one ``PASS|FAIL <check>: <detail>`` line per finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
import tomllib
from collections.abc import Sequence
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Final, Literal, cast

from playwright.sync_api import sync_playwright

from budget_planner.adapters.mail.render import JinjaInviteRenderer
from budget_planner.domain.ports import InviteMailContent, RenderedMail

ROOT: Final = Path(__file__).resolve().parents[1]
PACKAGE: Final = ROOT / "docs" / "design" / "invite-email"
PAGE: Final = "pages/email/invite.html"
DEFAULT_OUT: Final = Path("build/mail-preview")
THEMES: Final = ("light", "dark")
BOARD_WIDTH: Final = 680
SCROLL_WIDTHS: Final = (375, 600)
CTA_TEXT: Final = "[ accept invite ]"
SENDER: Final = "Rising Dough <noreply@rising-dough.eu>"
RECIPIENT: Final = "partner@example.test"
# The sample of the package page (pages/email/invite.html).
SAMPLE: Final = InviteMailContent(
    inviter="owner@example.test",
    link="https://rising-dough.example.test/invite/k3Td9xQ2mV7rLw8p",
    expires_on=date(2026, 12, 3),
    lifetime_days=7,
)
# The email's font stacks (templates/invite.html.jinja), applied to the package page only.
PACKAGE_FONT_OVERRIDE: Final = """
.ie-page, .ie-page * {
  font-family: ui-monospace, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace !important;
}
.ie-mark, .ie-title {
  font-family: system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif !important;
}
.ie-anno { display: none !important; }
html, body { background: var(--color-panel) !important; }
.ie-page { min-height: 0 !important; }
"""
_STYLE_BLOCK: Final = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)


def render_sample() -> RenderedMail:
    """The invite mail for ``SAMPLE`` from the production renderer."""
    return JinjaInviteRenderer().render(SAMPLE)


def build_eml(mail: RenderedMail) -> bytes:
    """A multipart/alternative message: plain text first, HTML second."""
    msg = EmailMessage()
    msg["Subject"] = mail.subject
    msg["From"] = SENDER
    msg["To"] = RECIPIENT
    msg.set_content(mail.text)
    msg.add_alternative(mail.html, subtype="html")
    return msg.as_bytes()


def strip_styles(html: str) -> str:
    """``html`` without its ``<style>`` blocks (what Gmail-like clients do to media queries)."""
    return _STYLE_BLOCK.sub("", html)


def write_files(out: Path, mail: RenderedMail) -> dict[str, Path]:
    """Write the preview files into ``out`` and return them by kind."""
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "txt": out / "invite.txt",
        "html": out / "invite.html",
        "eml": out / "invite.eml",
        "nostyle": out / "invite.nostyle.html",
    }
    files["txt"].write_text(mail.text, encoding="utf-8")
    files["html"].write_text(mail.html, encoding="utf-8")
    files["eml"].write_bytes(build_eml(mail))
    files["nostyle"].write_text(strip_styles(mail.html), encoding="utf-8")
    return files


def _load_check_handoff() -> Any:
    """``scripts/ci/check_handoff.py``, the owner of the handoff parity helpers."""
    spec = importlib.util.spec_from_file_location(
        "check_handoff", ROOT / "scripts" / "ci" / "check_handoff.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("scripts/ci/check_handoff.py not found")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _watch(pg: Any, own_url: str) -> list[str]:
    """Problems the page raises: console errors and any request but the page itself."""
    problems: list[str] = []
    pg.on("console", lambda m: problems.append(f"console {m.text}") if m.type == "error" else None)
    pg.on("pageerror", lambda exc: problems.append(f"console {exc}"))
    pg.on(
        "request",
        lambda r: None if r.url == own_url else problems.append(f"network request {r.url}"),
    )
    return problems


def check(out: Path, files: dict[str, Path]) -> list[tuple[bool, str, str]]:
    """Findings ``(ok, check, detail)`` for the rendered ``files``."""
    handoff = _load_check_handoff()
    visual = handoff.visual_handoff()
    manifest, _ = handoff.parse_manifest(tomllib.loads((PACKAGE / "handoff.toml").read_text()))
    ratio = manifest.ratios.get(PAGE, handoff.PARITY_RATIO)
    cluster = manifest.clusters.get(PAGE, visual.MAX_DIFF_CLUSTER_PX)
    findings: list[tuple[bool, str, str]] = []
    email_url = files["html"].resolve().as_uri()
    package_url = (PACKAGE / PAGE).resolve().as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=list(visual.CHROMIUM_ARGS))

        def context(width: int, theme: str) -> Any:
            return browser.new_context(
                viewport={"width": width, "height": 900},
                color_scheme=cast("Literal['light', 'dark']", theme),
                reduced_motion="reduce",
                device_scale_factor=1,
            )

        for theme in THEMES:
            shots: dict[str, Path] = {}
            for name, url in (("email", email_url), ("package", package_url)):
                ctx = context(BOARD_WIDTH, theme)
                pg = ctx.new_page()
                problems = _watch(pg, url) if name == "email" else []
                pg.goto(url, wait_until="load")
                if name == "package":
                    pg.add_style_tag(content=PACKAGE_FONT_OVERRIDE)
                pg.evaluate("document.fonts.ready.then(() => undefined)")
                shots[name] = out / f"{name}.{theme}.png"
                pg.screenshot(
                    path=str(shots[name]), full_page=True, animations="disabled", caret="hide"
                )
                ctx.close()
                if name == "email":
                    detail = "; ".join(problems) or "no request or console error"
                    findings.append((not problems, f"clean {theme}", detail))
            result = visual.compare(
                shots["package"], shots["email"], ratio_limit=ratio, cluster_cap=cluster
            )
            problem = handoff.parity_problem(
                visual,
                f"invite.html {theme} vs package",
                shots["package"],
                shots["email"],
                ratio_limit=ratio,
                cluster_cap=cluster,
            )
            detail = f"{result.ratio:.4%} differs (limit {ratio:.2%}), cluster {result.cluster}"
            findings.append((problem is None, f"parity {theme}", problem or detail))
        for theme in THEMES:
            for width in SCROLL_WIDTHS:
                ctx = context(width, theme)
                pg = ctx.new_page()
                pg.goto(email_url, wait_until="load")
                scroll = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                ctx.close()
                findings.append((scroll <= 0, f"scroll {width} {theme}", f"overflow {scroll} px"))
        ctx = context(375, "light")
        pg = ctx.new_page()
        pg.goto(files["nostyle"].resolve().as_uri(), wait_until="load")
        cta = pg.get_by_text(CTA_TEXT, exact=True).is_visible()
        raw = pg.get_by_text(SAMPLE.link, exact=True).is_visible()
        ctx.close()
        findings.append((cta and raw, "no-style", f"cta visible {cta}, raw link visible {raw}"))
        browser.close()
    return findings


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("out", nargs="?", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--check", action="store_true", help="compare with the package; exit 1 on a failure"
    )
    args = parser.parse_args(argv)
    files = write_files(args.out, render_sample())
    print(f"wrote {files['txt']}, {files['html']}, {files['eml']}")
    if not args.check:
        return 0
    findings = check(args.out, files)
    for ok, name, detail in findings:
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")
    return 0 if all(ok for ok, _, _ in findings) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
