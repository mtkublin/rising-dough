"""Plan > Rules: an open override row keeps its month label clear of the amount (T-MT27, #426)."""

from __future__ import annotations

import pytest

from tests.e2e.journeys._world import World, today
from tests.ui_map import plan_rules
from tests.ui_map.locator import role

pytestmark = pytest.mark.e2e

_BOXES_JS = """
detail => Array.from(detail.querySelectorAll('.rd-ovr__item')).map(li =>
  Array.from(li.children).slice(0, 3).map(el => {
    const r = el.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top, bottom: r.bottom};
  })
)
"""


def _overlap(a: dict[str, float], b: dict[str, float]) -> bool:
    return (
        a["left"] < b["right"]
        and b["left"] < a["right"]
        and a["top"] < b["bottom"]
        and b["top"] < a["bottom"]
    )


@pytest.mark.parametrize("width", [375, 1024, 1440])
def test_override_row_label_amount_and_delta_do_not_overlap(world: World, width: int) -> None:
    account = world.account()
    category = world.category("Rent")
    rule = world.rule(account, category, "99999.00", "big-rule", start=today().isoformat())
    world.post(
        f"/recurring/{rule}/overrides",
        {"year": str(today().year), "month": str(today().month), "amount": "16213.97"},
    )
    world.page.set_viewport_size({"width": width, "height": 812})
    world.goto("/plan/rules")
    row = plan_rules.row(rule)
    world.find(role("button", "Show formula and overrides").inside(row)).click()
    boxes = world.page.eval_on_selector(f"#rule-{rule} + tr", _BOXES_JS)
    assert len(boxes) == 1
    label, amount, delta = boxes[0]
    assert not _overlap(label, amount)
    assert not _overlap(label, delta)
    assert not _overlap(amount, delta)
    assert world.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
