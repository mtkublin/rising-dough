"""The guide's entry points on Today as view models (#340, ADR-0192): the welcome, the `later`
notice and the `paused` notice, plus the stop-confirm dialog's context.

Builders over the stored state; the copy lives in `guide_copy`. Reads go through the guide and
preferences services only.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Literal

from budget_planner.domain import guide
from budget_planner.services import guide as guide_svc, preferences as preferences_svc
from budget_planner.web import guide_copy as copy, guide_copy_steps as steps_copy


@dataclass(frozen=True)
class GuideNotice:
    kind: Literal["later", "paused", "reoffer"]
    text: str
    levi: bool  # the sleepy badge shows while the starter is shown
    resume: str = copy.NOTICE_RESUME  # the paused notice's button: `resume: Categories` (#777)

    @property
    def labels(self) -> dict[str, str]:
        """The notice's button labels (guide_copy owns them)."""
        return {
            "start": copy.NOTICE_START,
            "not_now": copy.NOTICE_NOT_NOW,
            "take": copy.NOTICE_REOFFER_TAKE,
            "resume": self.resume,
            "stop": copy.NOTICE_STOP,
        }

    @property
    def is_later(self) -> bool:
        return self.kind == "later"

    @property
    def is_reoffer(self) -> bool:
        return self.kind == "reoffer"


@dataclass(frozen=True)
class GuideEntry:
    welcome_unseen: bool  # Today carries the welcome loader (it answers 204 while Meet Levi is due)
    notice: GuideNotice | None


def _where(state: guide.GuideState) -> tuple[int, int, str] | None:
    """Position, scope size and lower-cased title of the step the run is on."""
    if state.current_step is None:
        return None
    keys = [s.key for s in guide.scope_steps(state.scope)]
    if state.current_step not in keys:
        return None
    title = copy.STEP_COPY[state.current_step].title
    return keys.index(state.current_step) + 1, len(keys), title[:1].lower() + title[1:]


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def _reoffer_text(changed: tuple[str, ...]) -> str:
    """`The guide has three new stops since you took it: a, b and c. About three minutes.`"""
    names = [_lower_first(copy.STEP_COPY[key].title) for key in changed]
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    count = len(changed)
    number = copy.NUMBER_WORDS[count] if count < len(copy.NUMBER_WORDS) else str(count)
    return copy.NOTICE_REOFFER.format(
        count=number,
        stops="stop" if count == 1 else "stops",
        names=listed,
        minutes=number,
        unit="minute" if count == 1 else "minutes",
    )


def notice_for(
    state: guide.GuideState,
    *,
    deferred: bool,
    starter_shown: bool,
    reoffer: tuple[str, ...] = (),
) -> GuideNotice | None:
    """`paused` while paused; `later` after the welcome's `later`; `reoffer` for a changed guide."""
    if reoffer:
        return GuideNotice("reoffer", _reoffer_text(reoffer), starter_shown)
    if state.status == "paused":
        where = _where(state)
        if where is None:
            return None
        number, total, label = where
        text = copy.NOTICE_PAUSED.format(number=number, total=total, step=label)
        route = next((st.route for st in guide.STEPS if st.key == state.current_step), "")
        page = steps_copy.PAGE_SHORT.get(route)
        resume = steps_copy.LABEL_RESUME_TO.format(page=page) if page else copy.NOTICE_RESUME
        return GuideNotice("paused", text, starter_shown, resume)
    if state.status == "not_started" and deferred:
        return GuideNotice("later", copy.NOTICE_LATER, starter_shown)
    return None


def entry_for(conn: sqlite3.Connection, user_id: int) -> GuideEntry:
    state = guide_svc.state_for(conn, user_id)
    notice = notice_for(
        state,
        deferred=guide_svc.is_deferred(conn, user_id),
        starter_shown=preferences_svc.get_show_starter(conn, user_id),
        reoffer=guide_svc.reoffer_steps(conn, user_id),
    )
    return GuideEntry(welcome_unseen=guide_svc.welcome_unseen(conn, user_id), notice=notice)


def welcome_due(conn: sqlite3.Connection, user_id: int) -> bool:
    """The welcome shows now: unseen, and Meet Levi (when due) has been answered first."""
    return guide_svc.welcome_unseen(conn, user_id) and not preferences_svc.welcome_pending(
        conn, user_id
    )


def welcome_context(conn: sqlite3.Connection, user_id: int) -> dict[str, object]:
    name = preferences_svc.get_starter_name(conn, user_id)
    return {
        "levi": preferences_svc.get_show_starter(conn, user_id),
        "levi_line": copy.WELCOME_LEVI.format(name=name),
        "band": copy.WELCOME_BAND,
        "title": copy.WELCOME_TITLE,
        "sub": copy.WELCOME_SUB,
        "start": copy.WELCOME_START,
        "later": copy.WELCOME_LATER,
        "name": name,
    }


def stop_confirm_context(conn: sqlite3.Connection, user_id: int) -> dict[str, object]:
    where = _where(guide_svc.state_for(conn, user_id))
    return {
        "title": copy.STOP_TITLE,
        "body": copy.STOP_BODY.format(number=where[0] if where else 1),
        "keep": copy.STOP_KEEP,
        "confirm": copy.STOP_CONFIRM,
    }
