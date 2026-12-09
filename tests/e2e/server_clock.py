"""The live e2e server's "today": the host clock in the display timezone (ADR-0007).

The server runs in a subprocess on the real clock, while the test process runs under the
suite's frozen clock (T-Q311), so seeded dates must come from the system clock, not
``clock.today``. UTC "today" is wrong between Warsaw and UTC midnight (T-IE22).
"""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from budget_planner import clock


def today() -> date:
    """Today's date in the display timezone, read from the host clock."""
    zone = ZoneInfo(clock.DEFAULT_DISPLAY_TIMEZONE)
    return clock.SYSTEM_CLOCK.now().astimezone(zone).date()
