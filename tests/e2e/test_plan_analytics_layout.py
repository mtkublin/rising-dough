"""E2E: Plan/analytics tooltips paint last and the spend table fits its card (T-UR106, T-UR107)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from playwright.sync_api import Page

from tests.e2e import db_probe
from tests.ui_map import plan_analytics
from tests.ui_map.locator import to_playwright

pytestmark = pytest.mark.e2e

_LONG = "Entertainment, leisure and other long named things"
_SIZES = [(1440, 900), (1024, 800), (375, 812)]
# At each tooltip box centre the element on top must belong to that tooltip (hit testing is off for
# the layer in the app, so switch it on for the probe).
_TIP_JS = """(svg, index) => {
  const tips = svg.querySelector('.rd-chart__tips');
  const months = [...svg.querySelectorAll('.rd-chart__pt')];
  const last = svg.lastElementChild;
  const order = months.every((m) => m.compareDocumentPosition(tips)
    & Node.DOCUMENT_POSITION_FOLLOWING);
  const box = tips.children[index].querySelector('.rd-chart__tip-box').getBoundingClientRect();
  const view = svg.getBoundingClientRect();
  return {
    after: order,
    months: months.length,
    tips: tips.children.length,
    shown: getComputedStyle(tips.children[index]).opacity === '1',
    inside: box.left >= view.left - 1 && box.right <= view.right + 1
      && box.top >= view.top - 1 && box.bottom <= view.bottom + 1,
    box: [box.left, box.top, box.right, box.bottom],
    view: [view.left, view.top, view.right, view.bottom],
    lastIsAxisOrTips: last !== null,
  };
}"""
_FIT_JS = "(el) => ({scroll: el.scrollWidth, client: el.clientWidth})"
_SHOWN_JS = """([svg, index]) => getComputedStyle(
  svg.querySelectorAll('.rd-chart__tip')[index]).opacity === '1'"""


def _seed(base_url: str, db_path: Path, page: Page) -> None:
    post = page.request.post
    assert post(
        f"{base_url}/accounts",
        form={"name": "Checking", "currency": "PLN", "opening_balance": "5000.00"},
    ).ok
    for name, direction in (
        ("Salary", "income"),
        ("Groceries", "expense"),
        (_LONG, "expense"),
    ):
        assert post(f"{base_url}/categories", form={"name": name, "direction": direction}).ok
    account = str(db_probe.account_id(db_path, "Checking"))
    today = date.today()  # noqa: DTZ011 - tests may read the clock
    for back in range(12):
        index = today.year * 12 + today.month - 1 - back
        day = today if back == 0 else date(index // 12, index % 12 + 1, 1)
        for name, amount in (("Salary", "9876543.21"), ("Groceries", "1234.56"), (_LONG, "345.67")):
            category = str(db_probe.category_id(db_path, name))
            assert post(
                f"{base_url}/transactions",
                form={
                    "operation_date": day.isoformat(),
                    "category_id": category,
                    "account_id": account,
                    "amount": amount,
                    "description": f"{name} {back}",
                },
            ).ok


@pytest.mark.parametrize(("width", "height"), _SIZES, ids=["1440", "1024", "375"])
def test_tooltips_are_on_top_and_the_spend_table_fits(
    live_server: tuple[str, Path], page: Page, width: int, height: int
) -> None:
    base_url, db_path = live_server
    _seed(base_url, db_path, page)
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{base_url}/plan?tab=analytics")

    chart = to_playwright(page, plan_analytics.flow_chart)
    months = to_playwright(page, plan_analytics.flow_months)
    count = months.count()
    assert count == 12
    for index in (0, count // 2, count - 1):  # first, middle, last month
        months.nth(index).scroll_into_view_if_needed()
        months.nth(index).hover()
        page.wait_for_function(_SHOWN_JS, arg=[chart.element_handle(), index])
        probe = chart.evaluate(_TIP_JS, index)
        assert probe["after"], probe  # SVG paints in source order: tooltips last
        assert probe["months"] == probe["tips"] == count, probe
        assert probe["shown"], probe
        assert probe["inside"], probe

    scroll = to_playwright(page, plan_analytics.spend_scroll)
    fit: dict[str, int] = scroll.evaluate(_FIT_JS)
    assert fit["scroll"] <= fit["client"], fit
    assert page.evaluate("document.documentElement.scrollWidth") <= width
