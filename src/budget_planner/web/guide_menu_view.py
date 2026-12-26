"""The guide rows of the help menu, the page-tour ids and the preferences Guide card (#342).

Split out of `guide_view` (file size, G25), which re-exports them. Pure: no I/O, no clock.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final
from urllib.parse import quote

from budget_planner.domain import guide
from budget_planner.services.guide import GuideProgress
from budget_planner.web import (
    guide_copy as copy,
    guide_copy_overlay as overlay_copy,
    guide_copy_steps as steps_copy,
)
from budget_planner.web.guide_card import GUIDE_URL

_PLAN: Final = "/plan"
_GOALS: Final = "/goals/"


@dataclass(frozen=True)
class GuideMenu:
    """The guide rows of the help menu and the shortcuts sheet (#342).

    `tour_url` is `None` on a page without a tour (the row is hidden); `take_action` is the POST
    endpoint of the `take the guide` row.
    """

    tour_url: str | None
    tour_label: str
    take_label: str
    take_action: str


def tour_id(path: str, params: Mapping[str, str]) -> str | None:
    """The page-tour id of a page (route plus tab or view), `None` when it has no tour."""
    tab = params.get("tab", "")
    if path == _PLAN and not tab:
        key = copy.PLAN_TOUR_DEFAULT  # the plan opens on its budget tab
    elif path in (_PLAN, "/settings"):
        key = f"{path}?tab={tab}"
    elif path == "/ledger":
        view = params.get("view", "actual")
        key = path if view in ("", "actual") else f"{path}?view={view}"
    elif path.startswith(_GOALS) and path.removeprefix(_GOALS).isdecimal():
        key = copy.GOAL_TOUR_ID  # one tour for every goal's detail page (#351)
    else:
        key = path
    return key if key in copy.PAGE_TOURS else None


def menu_view(state: guide.GuideState, page: str | None) -> GuideMenu:
    """The guide rows for a page: `take the guide` resumes a run on a step, else starts one."""
    running = state.current_step is not None and state.status in ("in_progress", "paused")
    if state.status == "finished":
        label = steps_copy.MENU_TAKE_AGAIN
    elif state.current_step is not None and running:
        position = guide.STEP_KEYS.index(guide.resolve_step(state.current_step, state.scope)) + 1
        label = steps_copy.MENU_TAKE_N.format(n=position, total=len(guide.STEPS))
    else:
        label = steps_copy.MENU_TAKE
    return GuideMenu(
        f"{GUIDE_URL}/tour?page={quote(page, safe='/')}" if page else None,
        steps_copy.MENU_TOUR,
        label,
        f"{GUIDE_URL}/{'resume' if running else 'start'}",
    )


@dataclass(frozen=True)
class ChapterRow:
    number: int
    name: str
    where: str
    count: str
    complete: bool


@dataclass(frozen=True)
class PreferencesGuide:
    """The Guide card of Settings > preferences."""

    count: str
    chapters: tuple[ChapterRow, ...]
    resume_step: int | None
    start_label: str  # `start` before the first run, `start over` after
    tours_auto: bool = True  # the `page tours on first visit` switch (#784)
    tours_label: str = copy.PREFS_TOURS_LABEL
    tours_note: str = copy.PREFS_TOURS_NOTE
    reset_label: str = copy.PREFS_TOURS_RESET
    reset_done: str = copy.PREFS_TOURS_RESET_DONE
    tours_seen: str = ""  # `tours seen · n of N`, n counted over the catalogue


def preferences_view(progress: GuideProgress) -> PreferencesGuide:
    """Counts and labels of the preferences Guide card; the numbers come from the service."""
    catalogue = frozenset(copy.PAGE_TOURS) | frozenset(overlay_copy.OVERLAY_TOURS)
    rows = tuple(
        ChapterRow(
            c.number,
            c.name,
            copy.CHAPTER_WHERE[c.number],
            f"{c.done} of {c.total}" + (" done" if c.complete else ""),
            c.complete,
        )
        for c in progress.chapters
    )
    return PreferencesGuide(
        f"{progress.done} of {progress.total} steps done",
        rows,
        progress.resume_step,
        copy.PREFS_START_OVER if progress.started else copy.PREFS_START,
        tours_auto=progress.tours_auto,
        tours_seen=copy.PREFS_TOURS_SEEN.format(
            seen=len(progress.tours_seen & catalogue), total=len(catalogue)
        ),
    )
