"""Goals handoff as the second mockup root (T-GS22)."""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

from tests.e2e.mockup_target import design_handler, mockup_path
from tests.ui_map.mockup_routes import GOALS_ROOT, HANDOFF_ROOT, handoff_page, handoff_target


def test_goals_list_resolves_to_an_existing_goals_page() -> None:
    page = (HANDOFF_ROOT / handoff_page("/plan?tab=goals")).resolve()
    assert page == (GOALS_ROOT / "pages" / "goals" / "list.html").resolve()
    assert page.is_file()


def test_goal_detail_maps_to_the_envelope_page_in_the_goals_root() -> None:
    assert handoff_target("/goals/12") == (GOALS_ROOT, "pages/goals/detail--envelope.html")


def test_base_routes_keep_the_base_root() -> None:
    assert handoff_target("/plan?tab=budget") == (HANDOFF_ROOT, "pages/plan/budget.html")


def test_mockup_server_serves_goals_page_and_base_css_side_by_side() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), design_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urlopen(base + mockup_path("/plan?tab=goals")) as page:  # noqa: S310  # loopback test server
            assert page.status == 200
        with urlopen(base + "/rising-dough-frontend/static/css/main.css") as css:  # noqa: S310  # loopback test server
            assert css.status == 200
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
