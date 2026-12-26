"""Starter view helpers: check-in control (T-GS15, S1.3), badge and drawer (T-GS15b, S1.8)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from types import MappingProxyType
from typing import Annotated, Final

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.errors import ValidationError
from budget_planner.domain.starter import StarterState
from budget_planner.domain.starter_types import Milestone
from budget_planner.services import (
    guide as guide_svc,
    preferences as preferences_svc,
    starter as starter_svc,
)
from budget_planner.services.connections import get_connection
from budget_planner.services.starter import (
    VIEW_LOOKBACK_DAYS,
    BadgeView,
    CheckinControl,
    DrawerFeed,
    DrawerView,
    FeedItem,
    MilestoneRow,
    StarterOverview,
    ViewSettings,
)
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep
from budget_planner.web.dialogs import MODAL_ROOT
from budget_planner.web.guide_copy import STEP_COPY
from budget_planner.web.htmx import Event, toast_payload, trigger
from budget_planner.web.http_headers import HX_REFRESH, HX_RESWAP, HX_RETARGET
from budget_planner.web.ledger_view import short_date
from budget_planner.web.middleware.auth import CurrentUser
from budget_planner.web.params import parse_date
from budget_planner.web.rendering import render


def parse_checkin_day(value: str | None) -> date:
    """The ISO ``day`` of a check-in request; a missing or malformed one is a visible 422."""
    parsed = parse_date(value)
    if parsed is None:
        raise ValidationError(fields={"day": "day must be a date like 2026-01-31"})
    return parsed


def control_response(
    request: Request,
    control: CheckinControl,
    *,
    mutated: bool,
    focus: str = "",
    card: TodayCard | None = None,
) -> HTMLResponse:
    """The check-in control fragment; a mutation also sends ``starter-changed`` (never a toast).

    ``card`` (the Today card as stored now, ``None`` while hidden) rides along out of band: the
    state label and line refresh without a second request.
    """
    response = render(
        request,
        "fragments/starter/checkin-control.html",
        control=control,
        focus=focus,
        oob=True,
        announce=mutated,
        fed=card is not None and card.fed_today,
        starter=card,
        dormant=card is not None and card.state == StarterState.DORMANT.value,
    )
    if mutated:
        trigger(response, Event.STARTER_CHANGED)
    return response


# -- badge and drawer (T-GS15b, S1.8; copy: docs/design/goals-starter/COPY-DECK.md) ---------------

_STATE_LINE: Final = MappingProxyType(
    {
        StarterState.DORMANT: (
            "\u25cb",
            "{name}'s napping. Log something to wake it up.",
        ),
        StarterState.SLEEPY: ("\u25d4", "Slow and sleepy."),
        StarterState.BUBBLY: ("\u25d1", "Bubbling along."),
        StarterState.RISING: ("\u25d5", "Rising nicely."),
        StarterState.OVERFLOWING: ("\u25cf", "Over the rim. Steady hands."),
    }
)
_FEED_COPY: Final = MappingProxyType(
    {
        "accounts_in_sync": "All accounts in sync",
        "nothing_overdue": "Nothing overdue",
        "checkin": "Checked in",
        "reconcile": "Reconciled, balanced",
        "saving_week": "Saved towards a goal",
        "budget": "Stayed within budget",
        "networth": "Net worth grew",
        "setup": "Setup step done",
        "achievement": "Achievement unlocked",
        "goal_reached": "Goal reached. Loaf baked.",
        "welcome": "Meet {name}.",
    }
)
_MILESTONE_COPY: Final = MappingProxyType(
    {
        Milestone.FIRST_ACCOUNT: ("Jar on the counter", "first account"),
        Milestone.FIRST_CATEGORY: ("Own flavour", "first own category"),
        Milestone.FIRST_ENTRY: ("First entry", "first ledger entry"),
        Milestone.FIRST_RECURRING_RULE: ("On repeat", "first recurring payment"),
        Milestone.FIRST_PLANNED_PAYMENT: ("Planned ahead", "first planned payment"),
        Milestone.FIRST_GOAL: ("Something to rise for", "first goal"),
        Milestone.FIRST_ALLOCATION: ("Set aside", "first allocation"),
        Milestone.FIRST_BUDGET: ("Budget set", "first budget"),
        Milestone.FIRST_RECONCILIATION: ("Balanced", "first reconciliation"),
        Milestone.FIRST_PASSKEY: ("Lid locked", "passkey added"),
        Milestone.FIRST_GOAL_REACHED: ("First loaf", "first goal reached"),
        Milestone.FIRST_PERIOD_WITHIN_BUDGET: ("Within budget", "first period within budget"),
        Milestone.FIRST_NO_SPEND_CHECKIN: ("Nothing to log", "first no-spend check-in"),
        Milestone.FOUR_HEALTHY_WEEKS: ("Four good weeks", "four healthy weeks in a row"),
    }
)
_TODO_HINT: Final = MappingProxyType({Milestone.FIRST_PASSKEY: "add a passkey in security"})
_YESTERDAY: Final = 1


@dataclass(frozen=True, slots=True)
class FeedLine:
    """A drawer feed row: its sentence and when (``ongoing``, ``today``, ``16 nov``)."""

    text: str
    when: str


@dataclass(frozen=True, slots=True)
class MilestoneLine:
    """A drawer milestone row: title, detail, the unlock date (``04 JUN``) or ``TO TRY``."""

    title: str
    detail: str
    when: str
    done: bool


@dataclass(frozen=True, slots=True)
class DrawerPage:
    """The drawer as the template shows it."""

    state: str
    name: str
    label: str
    line: str
    feeds: tuple[FeedLine, ...]
    setup: tuple[MilestoneLine, ...]
    setup_caption: str
    achievements: tuple[MilestoneLine, ...]
    achievements_caption: str


DRAWER_URL: Final = "/starter"
TOAST_ACTION: Final = "milestones"  # the toast's link to the drawer (COPY-DECK, milestone toast)


def milestone_toast_text(milestone: Milestone, name: str) -> str:
    """``Jar on the counter. First account, Levi's fed.`` (COPY-DECK, milestones)."""
    title, detail = _MILESTONE_COPY[milestone]
    return f"{title}. {detail[:1].upper()}{detail[1:]}, {name}'s fed."


def _feed_when(feed: DrawerFeed) -> str:
    if feed.day is None or feed.days_ago is None:
        return "ongoing"
    if feed.days_ago <= 0:
        return "today"
    if feed.days_ago == _YESTERDAY:
        return "yesterday"
    return short_date(feed.day).lower()


def _milestone_line(row: MilestoneRow) -> MilestoneLine:
    title, detail = _MILESTONE_COPY[row.milestone]
    if row.day is None:
        return MilestoneLine(title, _TODO_HINT.get(row.milestone, detail), "TO TRY", done=False)
    return MilestoneLine(title, detail, short_date(row.day), done=True)


def _caption(label: str, lines: tuple[MilestoneLine, ...]) -> str:
    return f"{label} \u00b7 {sum(1 for line in lines if line.done)} OF {len(lines)}"


def drawer_page(view: DrawerView) -> DrawerPage:
    """The drawer view model: copy-deck sentences, relative dates and the two captions."""
    glyph, line = _STATE_LINE[view.state]
    setup = tuple(_milestone_line(r) for r in view.setup)
    achievements = tuple(_milestone_line(r) for r in view.achievements)
    return DrawerPage(
        state=view.state.value,
        name=view.name,
        label=f"{glyph} {view.state.value}",
        line=line.format(name=view.name),
        feeds=tuple(
            FeedLine(_FEED_COPY[f.key].format(name=view.name), _feed_when(f)) for f in view.feeds
        ),
        setup=setup,
        setup_caption=_caption("GETTING SET UP", setup),
        achievements=achievements,
        achievements_caption=_caption("MILESTONES", achievements),
    )


def _guide_card_fed_titles(request: Request) -> frozenset[str]:
    """Titles of the milestones the guide card on screen announces in its fed line (#349).

    The card is on a step (open or done) whose ``fed`` copy names its milestones (``a · b``); only
    those toasts are held back, any other newly announced milestone still toasts. ``announced_at``
    is already stamped by the badge sync, the badge still reacts (``data-fed``). An open step holds
    its milestones too (#798): the done card announces them once. Reads the guide state only.
    """
    user = getattr(request.state, "user", None)
    if not isinstance(user, CurrentUser):
        return frozenset()
    conn = get_connection(request.app.state.settings)
    try:
        key = guide_svc.running_step_done(conn, user.id) or guide_svc.running_step(conn, user.id)
    finally:
        conn.close()
    fed = None if key is None else STEP_COPY[key].fed
    return frozenset(fed.split(" \N{MIDDLE DOT} ")) if fed else frozenset()


def badge_response(request: Request, badge: BadgeView) -> Response:
    """The header badge; newly announced milestones ride the HX-Trigger ``toast`` payload
    with a ``milestones`` link to the drawer (the full page without JS).

    A hidden starter answers 200 with the empty slot (S1.9): htmx swaps the old badge away, no
    toast, and the slot still listens for ``starter-changed`` so the badge returns when shown
    again. (A 204 would leave the old badge in place until reload.)
    """
    if not badge.shown:
        return render(request, "fragments/starter/badge.html", state="", name="", fed=False)
    held = _guide_card_fed_titles(request)  # the card's fed line announces these (#349)
    toasts = [
        milestone_toast_text(m, badge.name)
        for m in badge.announce
        if _MILESTONE_COPY[m][0] not in held
    ]
    if len(toasts) > 1:  # name the first; the drawer link lists them all (a 3-line toast at 375)
        toasts = [f"{toasts[0]} +{len(toasts) - 1} more"]
    response = render(
        request,
        "fragments/starter/badge.html",
        state=badge.state.value,
        name=badge.name,
        fed=badge.fed,
    )
    if toasts:
        icon = request.app.state.jinja_env.get_template("fragments/starter/toast-icon.html")
        trigger(
            response,
            toast=toast_payload(
                "success",
                " ".join(toasts),
                action_url=DRAWER_URL,
                action_label=TOAST_ACTION,
                action_target=MODAL_ROOT,
                icon_html=icon.render(state=badge.state.value).strip(),
            ),
        )
    return response


# -- the Today card (T-GS17, S1.3, S1.8; handoff pages/today/today*.html) ------------------------

_LAST_FED: Final = MappingProxyType(
    {
        "checkin": "no-spend day",
        "reconcile": "reconciled, balanced",
        "saving_week": "saved towards a goal",
        "budget": "stayed within budget",
        "networth": "net worth grew",
        "setup": "setup step done",
        "achievement": "achievement unlocked",
        "goal_reached": "goal reached",
    }
)


@dataclass(frozen=True, slots=True)
class TodayCard:
    """The Today starter card: state, name, state line, last-fed clause and the check-in line."""

    state: str
    name: str
    label: str
    line: str
    wake_hint: str
    last_fed: str
    fed_today: bool
    control: CheckinControl
    welcome: bool  # the Meet Levi dialog is still due (S1.6): Today opens it once


def request_overview(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    user_id: Annotated[int, Depends(current_user_id)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> StarterOverview | None:
    """The starter view of this request (D-VIEW), a FastAPI dependency.

    FastAPI caches a dependency per request, so every surface that declares it shares one
    ``view`` call; ``None`` while the starter is hidden.
    """
    return starter_svc.overview(conn, user_id, clock.utc_now(), settings)


def _last_fed(feeds: tuple[FeedItem, ...], today: date, no_spend: frozenset[date]) -> str:
    """``Last fed: no-spend day, yesterday.`` from the newest live feed.

    Empty without one; the welcome is not a feed.
    """
    live: list[tuple[str, date]] = [
        (f.key, f.day) for f in feeds if f.day is not None and f.key in _LAST_FED
    ]
    if not live:
        return ""
    key, day = live[0]
    when = _feed_when(DrawerFeed(key, day, (today - day).days))
    what = _LAST_FED[key] if key != "checkin" or day in no_spend else "logged"
    return f"Last fed: {what}, {when}."


def fresh_card(
    conn: sqlite3.Connection, user_id: int, today: date, settings: ViewSettings
) -> TodayCard | None:
    """The card after a mutation, from the state the badge refetch will evaluate.

    The request's memo predates the write, and the badge refetch syncs milestones before it reads
    (``starter_svc.badge``): the card syncs first too, so both read one evaluated state. The sync
    announces nothing; the badge still toasts new milestones once. The control GET refetch writes
    through ``sync_milestones`` the same way the badge GET does (announce-once is preserved).
    """
    now = clock.utc_now()
    starter_svc.sync_milestones(
        conn,
        user_id,
        now,
        base_currency=settings.base_currency,
        display_timezone=settings.display_timezone,
    )
    overview = starter_svc.overview(conn, user_id, now, settings)
    return today_card(overview, conn, user_id, today)


def today_card(
    overview: StarterOverview | None, conn: sqlite3.Connection, user_id: int, today: date
) -> TodayCard | None:
    """The card for ``/today``; ``None`` while the starter is hidden (S1.9: no Levi markup)."""
    if overview is None:
        return None
    glyph, line = _STATE_LINE[overview.state]
    sentence, _, hint = line.format(name=overview.name).partition(". ")
    dormant = overview.state is StarterState.DORMANT
    return TodayCard(
        state=overview.state.value,
        name=overview.name,
        label=f"{glyph} {overview.state.value}",
        line=f"{sentence}." if dormant else line,
        wake_hint=hint if dormant else "",
        last_fed=""
        if dormant
        else _last_fed(
            overview.feeds,
            today,
            starter_svc.no_spend_days(conn, user_id, today - timedelta(days=VIEW_LOOKBACK_DAYS)),
        ),
        fed_today=any(f.key == "checkin" and f.day == today for f in overview.feeds),
        control=starter_svc.checkin_control(conn, user_id, today),
        welcome=preferences_svc.welcome_pending(conn, user_id)
        and guide_svc.state_for(conn, user_id).status
        != "in_progress",  # never over a running guide
    )


WELCOME_URL: Final = "/starter/welcome"
WELCOME_HIDE_URL: Final = f"{WELCOME_URL}/hide"
WELCOME_DISMISS_URL: Final = f"{WELCOME_URL}/dismiss"


def welcome_context(conn: sqlite3.Connection, user_id: int) -> dict[str, object]:
    """The welcome partial's context dict (fragments/starter/welcome.html header)."""
    return {
        "name": preferences_svc.get_starter_name(conn, user_id),
        "ack_url": WELCOME_URL,
        "hide_url": WELCOME_HIDE_URL,
        "dismiss_url": WELCOME_DISMISS_URL,
    }


def welcome_close(*, refresh: bool) -> Response:
    """Empty ``#modal-root``; ``refresh`` reloads the page (the starter is gone from it)."""
    response = HTMLResponse("")
    response.headers[HX_RETARGET] = MODAL_ROOT
    response.headers[HX_RESWAP] = "innerHTML"
    if refresh:
        response.headers[HX_REFRESH] = "true"
    else:
        trigger(response, Event.STARTER_CHANGED)  # the badge refetches and launches Levi
    return response
