"""G43: an e2e test never navigates straight after a click or key press (#826).

``page.goto(...)`` as the statement right after ``.click(...)`` / ``.press(...)`` (same block, no
``expect(...)`` or ``quiesce(...)`` in between) abandons the htmx request the click started:
WebKit then drops or half-applies it. The fix is a wait (``expect`` on the result, or
``quiesce(page)``), never an allowlist.
"""

from __future__ import annotations

import ast
import itertools
from pathlib import Path

from tests.architecture._ratchet import REPO_ROOT

E2E = REPO_ROOT / "tests" / "e2e"
ACTS = {"click", "press"}
WAITS = {"expect", "quiesce"}


def _calls(stmt: ast.stmt) -> list[ast.Call]:
    """Calls of one statement, not looking into nested statement blocks."""
    found: list[ast.Call] = []
    stack: list[ast.AST] = [stmt]
    while stack:
        node = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                continue
            if isinstance(child, ast.Call):
                found.append(child)
            stack.append(child)
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
        found.append(stmt.value)
    return found


def _name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else ""


def _blocks(tree: ast.AST) -> list[list[ast.stmt]]:
    blocks: list[list[ast.stmt]] = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            if isinstance(block, list) and block and isinstance(block[0], ast.stmt):
                blocks.append(block)
    return blocks


def goto_after_act(source: str, name: str = "<src>") -> list[str]:
    """``file:line`` of every ``goto`` whose previous statement clicked or pressed."""
    hits: list[str] = []
    for block in _blocks(ast.parse(source)):
        for prev, stmt in itertools.pairwise(block):
            names = [_name(c) for c in _calls(stmt)]
            before = {_name(c) for c in _calls(prev)}
            if "goto" not in names or not ACTS & before:
                continue
            waited = WAITS & (before | set(names[: names.index("goto")]))
            if not waited:
                hits.append(f"{name}:{stmt.lineno}")
    return sorted(hits)


def test_goto_after_click_is_detected_and_waits_clear_it() -> None:
    bad = "def t(page):\n    page.get_by_role('button').click()\n    page.goto('/x')\n"
    waited = "def t(page):\n    page.locator('a').click()\n    quiesce(page)\n    page.goto('/x')\n"
    expecting = (
        "def t(page):\n    a.press('Enter')\n    expect(a).to_be_visible()\n    page.goto('/x')\n"
    )
    inline = "def t(page):\n    a.click()\n    page.goto('/x')  # nothing between\n"
    nested = "def t(page):\n    if x:\n        a.click()\n        page.goto('/x')\n"

    assert goto_after_act(bad, "f.py") == ["f.py:3"]
    assert goto_after_act(inline, "f.py") == ["f.py:3"]
    assert goto_after_act(nested, "f.py") == ["f.py:4"]
    assert goto_after_act(waited) == []
    assert goto_after_act(expecting) == []


def test_no_e2e_test_navigates_straight_after_a_click_or_key_press() -> None:
    hits: list[str] = []
    for path in sorted(E2E.rglob("*.py")):
        rel = Path(path).relative_to(REPO_ROOT).as_posix()
        hits += goto_after_act(path.read_text(), rel)

    assert hits == [], (
        "page.goto right after .click()/.press() with no expect(...) or quiesce(...) between "
        "(the click's request is abandoned, WebKit race, #826): " + ", ".join(hits)
    )
