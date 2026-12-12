"""Dashboard renderer (T-PD04, ADR-0185 section 5): ``dashboard.json`` to one static page.

Pure ``render(data) -> str``: inline CSS, no scripts, no external resources, light and dark
through ``prefers-color-scheme``. Every string that comes from GitHub goes through
``html.escape``; a URL is only emitted as a link when it starts with ``https://``.
A section that is ``{"unavailable": true, ...}`` or missing renders "unavailable".

Usage: render.py --in dashboard.json --out DIR/index.html
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1d2024;--mut:#5c6370;--line:#d9dde3;--card:#f6f7f9;
--link:#0b5cad;--bad:#b3261e;--ok:#1b6e3c;--warn:#8a5a00}
@media (prefers-color-scheme:dark){:root{--bg:#14161a;--fg:#e6e8eb;--mut:#9aa1ad;--line:#2d3138;
--card:#1c1f24;--link:#7db4f0;--bad:#f2928b;--ok:#6fcf97;--warn:#e0b04a}}
*{box-sizing:border-box}
body{margin:0;padding:1rem;background:var(--bg);color:var(--fg);
font:16px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:60rem;margin:0 auto}
h1{font-size:1.4rem;margin:0 0 .25rem}h2{font-size:1.1rem;margin:0 0 .5rem}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.75rem 1rem;
margin:1rem 0;overflow-wrap:anywhere}
a{color:var(--link)}ul{margin:0;padding-left:1.1rem}li{margin:.2rem 0}
.mut{color:var(--mut)}.bad{color:var(--bad)}.ok{color:var(--ok)}.warn{color:var(--warn)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(10rem,1fr));gap:.5rem}
.grid a{display:block;border:1px solid var(--line);border-radius:6px;padding:.5rem;
text-decoration:none}
.grid b{display:block;font-size:1.5rem}
"""

Item = dict[str, Any]


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def link(url: object, text: object) -> str:
    """An anchor for an https URL; plain escaped text for anything else."""
    u = str(url or "")
    if u.startswith("https://"):
        return f'<a href="{esc(u)}" rel="noopener noreferrer">{esc(text)}</a>'
    return esc(text)


def issue(i: Item) -> str:
    return link(i.get("url"), f"#{i.get('number')} {i.get('title', '')}")


def ul(rows: Sequence[str], empty: str = "none") -> str:
    if not rows:
        return f'<p class="mut">{esc(empty)}</p>'
    return "<ul>" + "".join(f"<li>{r}</li>" for r in rows) + "</ul>"


def milestones(items: list[Item]) -> str:
    rows = []
    for m in items:
        total = int(m.get("open", 0)) + int(m.get("closed", 0))
        slip = ' <span class="bad">slipping</span>' if m.get("slip") else ""
        due = f"due {esc(m['due'])}" if m.get("due") else "no due date"
        feats = ul([issue(f) for f in m.get("features", [])], "no features")
        rows.append(
            f"<li><b>{esc(m.get('title', ''))}</b> {esc(m.get('closed', 0))}/{total} closed, "
            f'<span class="mut">{due}</span>{slip}{feats}</li>'
        )
    return "<ul>" + "".join(rows) + "</ul>" if rows else '<p class="mut">none</p>'


def counts(items: dict[str, Item]) -> str:
    cells = []
    for key, c in items.items():
        inner = f"<b>{esc(c.get('count', 0))}</b>{esc(c.get('label', key))}"
        url = str(c.get("url", ""))
        if url.startswith("https://"):
            cells.append(f'<a href="{esc(url)}" rel="noopener noreferrer">{inner}</a>')
        else:
            cells.append(f"<span>{inner}</span>")
    return f'<div class="grid">{"".join(cells)}</div>'


def waiting(items: list[Item]) -> str:
    return ul(
        [f"{issue(i)} <span class='mut'>{esc(i.get('line', ''))}</span>" for i in items],
        "nothing waiting",
    )


def release(r: Item) -> str:
    ver = r.get("prod_version")
    head = (
        f"Prod: {link(r.get('status_url'), ver or 'unknown')} "
        f'<span class="mut">({esc(r.get("prod_state", ""))})</span>; '
        f"latest tag {link(r.get('tag_url'), r.get('latest_tag', ''))}"
    )
    merged = r.get("merged_since_tag", [])
    body = ul([issue(p) for p in merged], "nothing merged since the tag")
    more = link(r.get("merged_url"), f"Merged since the tag ({len(merged)})")
    return f"<p>{head}</p><p>{more}</p>{body}"


def prs(items: list[Item]) -> str:
    rows = []
    for p in items:
        checks = str(p.get("checks", "NONE"))
        cls = {"SUCCESS": "ok", "FAILURE": "bad", "PENDING": "warn"}.get(checks, "mut")
        state = "draft" if p.get("draft") else ("ready" if p.get("ready") else "open")
        rows.append(
            f'{issue(p)} <span class="{cls}">{esc(checks)}</span> <span class="mut">{state}</span>'
        )
    return ul(rows, "no open pull requests")


def stuck(s: Item) -> str:
    stale = [
        f"{issue(i)} <span class='mut'>updated {esc(i.get('updated', ''))}</span>"
        for i in s.get("stale_in_progress", [])
    ]
    dor = [
        f"{issue(i)} <span class='bad'>{esc('; '.join(map(str, i.get('problems', []))))}</span>"
        for i in s.get("todo_failing_dor", [])
    ]
    return (
        f"<h3>Stale in progress</h3>{ul(stale)}"
        f"<h3>Todo failing the definition of ready</h3>{ul(dor)}"
    )


def health(items: list[Item]) -> str:
    rows = []
    for h in items:
        concl = h.get("conclusion")
        cls = "ok" if concl == "success" else ("mut" if concl is None else "bad")
        text = f"{h.get('label', h.get('name', ''))}: {concl or 'no run'}"
        date = f" <span class='mut'>{esc(h['date'])}</span>" if h.get("date") else ""
        rows.append(f'<span class="{cls}">{link(h.get("url"), text)}</span>{date}')
    return ul(rows)


def guard_debt(g: Item) -> str:
    delta = g.get("delta_7d")
    d = "n/a" if delta is None else f"{delta:+d}"
    text = f"{g.get('entries', 0)} allowlist entries"
    return f"<p>{link(g.get('url'), text)}, 7-day change {esc(d)}</p>"


SECTIONS: list[tuple[str, str, Callable[[Any], str]]] = [
    ("release", "Release", release),
    ("milestones", "Milestones", milestones),
    ("counts", "Counts", counts),
    ("prs", "Pull requests", prs),
    ("stuck", "Stuck work", stuck),
    ("waiting", "Waiting", waiting),
    ("health", "Pipeline health", health),
    ("guard_debt", "Guard debt", guard_debt),
]


def section_html(data: dict[str, Any], key: str, title: str, fn: Callable[[Any], str]) -> str:
    sec = data.get(key)
    if not isinstance(sec, dict) or sec.get("unavailable") or "items" not in sec:
        body = '<p class="mut">unavailable</p>'
    else:
        try:
            body = fn(sec["items"])
        except (KeyError, TypeError, ValueError, AttributeError):
            body = '<p class="mut">unavailable</p>'
    return f'<section id="{esc(key)}"><h2>{esc(title)}</h2>{body}</section>'


def generated(data: dict[str, Any]) -> str:
    raw = str(data.get("generated_at", ""))
    try:
        stamp = dt.datetime.fromisoformat(raw).astimezone(dt.UTC)
    except ValueError:
        return "unknown"
    return stamp.strftime("%Y-%m-%d %H:%M UTC")


def render(data: dict[str, Any]) -> str:
    body = "".join(section_html(data, k, t, f) for k, t, f in SECTIONS)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Project dashboard</title>"
        f"<style>{CSS}</style></head><body><main><h1>Project dashboard</h1>"
        f'<p class="mut">Generated {esc(generated(data))}</p>{body}</main></body></html>\n'
    )


def prod_version(data: dict[str, Any]) -> str | None:
    """The bare prod tag from the release section, or None when it is missing or unavailable."""
    sec = data.get("release")
    if not isinstance(sec, dict) or sec.get("unavailable") or "items" not in sec:
        return None
    items = sec["items"]
    ver = items.get("prod_version") if isinstance(items, dict) else None
    return ver if isinstance(ver, str) and ver else None


def prod_badge(data: dict[str, Any]) -> dict[str, str | int]:
    """Shields endpoint JSON for the prod badge (T-PD07): the bare tag, or unavailable."""
    ver = prod_version(data)
    if ver is None:
        return {"schemaVersion": 1, "label": "prod", "message": "unavailable", "color": "lightgrey"}
    return {"schemaVersion": 1, "label": "prod", "message": ver, "color": "blue"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="src", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    data = json.loads(args.src.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(data), encoding="utf-8")
    badges = args.out.parent / "badges"
    badges.mkdir(parents=True, exist_ok=True)
    (badges / "prod.json").write_text(json.dumps(prod_badge(data)) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
