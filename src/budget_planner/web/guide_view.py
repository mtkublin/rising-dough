"""The guide card as a view model (ADR-0192, requirements §19 GU1.x).

One pure builder: user's guide state + facts + current path + starter view in, one frozen
`GuideCard` out (or `None` when no card shows). No I/O, no clock, no money: the router renders
the card; the copy lives in `guide_copy`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal
from urllib.parse import quote

from budget_planner.domain import guide
from budget_planner.services.guide import GuideProgress
from budget_planner.web import guide_copy as copy

Variant = Literal[
    "do", "tour", "done", "already_done", "off_path", "resumed", "chapter_done", "unavailable"
]
ActionKind = Literal["post", "link"]

GUIDE_URL: Final = "/guide"
_PLAN: Final = "/plan"
_GOALS: Final = "/goals/"
_RUNNING: Final = ("in_progress", "chapter_done")
_FED_SEPARATOR: Final = " \N{MIDDLE DOT} "  # joins title and starter clause (guide_copy.FED_LINE)


@dataclass(frozen=True)
class GuideStarter:
    """What the card needs of the starter: whether it is shown and its name."""

    show: bool
    name: str
    state: str = ""  # the starter's own `data-state`, read from the starter and never set here


@dataclass(frozen=True)
class CardTask:
    label: str
    hint: str
    done: bool


@dataclass(frozen=True)
class CardPin:
    number: int
    target: str
    lead: str
    text: str


@dataclass(frozen=True)
class CardAction:
    label: str
    kind: ActionKind
    target: str  # POST endpoint or link href
    primary: bool = False


@dataclass(frozen=True)
class GuideCard:
    variant: Variant
    step: str
    top_line: str
    title: str
    body: str
    tasks: tuple[CardTask, ...]
    pins: tuple[CardPin, ...]
    actions: tuple[CardAction, ...]
    ring: str | None  # `data-guide-ring` target; None off path and on done cards
    fed_line: str | None
    hint: str = ""
    note: str = ""
    pausable: bool = True  # a page tour is not a run: no pause control
    fed_state: str = ""  # the jar's `data-state` in the fed line; empty without a fed line

    @property
    def is_overlay(self) -> bool:
        """An overlay tour card: it rides in the top layer, above the dialog it explains (#599)."""
        return self.step.startswith(copy.OVERLAY_STEP_PREFIX)

    @property
    def dialog_line(self) -> str:
        """The step's line while its dialog is open; empty when the step has none."""
        text = copy.STEP_COPY.get(self.step)
        return text.dialog if text else ""

    @property
    def cancelled_line(self) -> str:
        """The line after the dialog closed unsaved: the step's own, else the generic one."""
        text = copy.STEP_COPY.get(self.step)
        return (text.cancelled if text else "") or copy.DIALOG_CANCELLED

    @property
    def fed_lead(self) -> str:
        """The milestone title of the fed line (``First entry``)."""
        return (self.fed_line or "").partition(_FED_SEPARATOR)[0]

    @property
    def fed_tail(self) -> str:
        """What follows the title in the fed line (`` · Levi's fed``)."""
        lead, sep, tail = (self.fed_line or "").partition(_FED_SEPARATOR)
        return f"{sep}{tail}" if lead else ""

    @property
    def pill_label(self) -> str:
        """The minimised card's text: the step counter of the top line (``2/12``)."""
        return f"guide \N{MIDDLE DOT} {self.top_line.split(' \N{MIDDLE DOT} ')[0]}"


def _post(verb: str, label: str, *, primary: bool = False) -> CardAction:
    return CardAction(label, "post", f"{GUIDE_URL}/{verb}", primary)


def _find_step(key: str) -> guide.Step:
    return next(s for s in guide.STEPS if s.key == key)


def _on_path(step: guide.Step, path: str) -> bool:
    return path == step.route or path in copy.EXTRA_PATHS.get(step.key, ())


def _pins(pins: tuple[copy.PinCopy, ...], starter: GuideStarter) -> tuple[CardPin, ...]:
    """Starter-only pins drop out while the starter is hidden; the rest are renumbered."""
    kept = [p for p in pins if starter.show or not p.starter_only]
    first = kept[0].number if kept else 0
    return tuple(CardPin(first + i, p.target, p.lead, p.text) for i, p in enumerate(kept))


def _tasks(step: str, starter: GuideStarter, *, done: bool) -> tuple[CardTask, ...]:
    if step != "make_it_yours" or not starter.show:
        return ()  # a single task is not a list: tasks show with 2 or more
    return (
        CardTask(copy.TASK_THEME, "", done),
        CardTask(copy.TASK_NAME.format(name=starter.name), copy.TASK_NAME_HINT, done),
    )


def _step_body(step: str, starter: GuideStarter) -> str:
    if step == "make_it_yours" and starter.show:
        return copy.STEP1_BODY_STARTER.format(name=starter.name)
    return copy.STEP_COPY[step].body


def _fed_line(step: str, starter: GuideStarter) -> str | None:
    fed = copy.STEP_COPY[step].fed
    if fed is None or not starter.show:
        return None
    return copy.FED_LINE.format(fed=fed, name=starter.name)


def _primary(key: str) -> CardAction | None:
    """The action that moves on by itself; steps waiting for the user's own action have none."""
    if key == "make_it_yours":
        return _post("next", copy.LABEL_KEEP_THESE, primary=True)
    if key == "accounts_tour":
        return _post("next", copy.LABEL_NEXT, primary=True)
    if key == "today":
        return _post("finish", copy.LABEL_FINISH, primary=True)
    return None


def _nav(state: guide.GuideState, key: str) -> tuple[CardAction, ...]:
    first = guide.scope_steps(state.scope)[0].key == key
    back = () if first else (_post("back", copy.LABEL_BACK),)
    return (*back, _post("skip", copy.LABEL_SKIP))


def _chapter_done(step: guide.Step) -> GuideCard:
    finished = guide.CHAPTERS[step.chapter - 2]
    upcoming = guide.CHAPTERS[step.chapter - 1]
    return GuideCard(
        "chapter_done",
        step.key,
        copy.CHAPTER_LINE.format(number=finished.number, total=len(guide.CHAPTERS)),
        copy.CHAPTER_DONE_TITLE.format(chapter=finished.name),
        copy.CHAPTER_DONE_BODY.format(next_chapter=upcoming.name),
        (),
        (),
        (_post("resume", copy.LABEL_KEEP_GOING, primary=True), _post("pause", copy.LABEL_PAUSE)),
        None,
        None,
    )


def _already_done(existing: str, key: str) -> str:
    if key == "account" and existing:
        return copy.ALREADY_DONE_ONE.format(existing=existing)
    return copy.ALREADY_DONE


def _done_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    key: str,
    top: str,
    starter: GuideStarter,
) -> GuideCard:
    text = copy.STEP_COPY[key]
    body = text.done_body
    offer: tuple[CardAction, ...] = ()
    if key == "salary" and not facts.income_anchor_set:
        body = copy.ANCHOR_OFFER
        offer = (
            _post("anchor", copy.LABEL_ANCHOR, primary=True),
            _post("anchor-skip", copy.LABEL_NOT_NOW),
        )
    fed_line = _fed_line(key, starter)
    return GuideCard(
        "done",
        key,
        top,
        text.title,
        body,
        _tasks(key, starter, done=True),
        _pins(text.done_pins, starter),
        (*_nav(state, key), *offer, _post("next", copy.LABEL_NEXT, primary=not offer)),
        None,
        fed_line,
        fed_state=starter.state if fed_line else "",
    )


def _interrupt(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    step: guide.Step,
    path: str,
    starter: GuideStarter,
    *,
    existing: str,
) -> GuideCard | None:
    """Unavailable, already-done (from data) and off-path cards; `None` for the plain step."""
    key = step.key
    title = copy.STEP_COPY[key].title
    top = guide.top_line(state)
    nav = _nav(state, key)
    if guide.step_status(state, key) == "unavailable":
        return GuideCard(
            "unavailable", key, top, title, copy.UNAVAILABLE_BODY, (), (), nav, None, None
        )
    if guide.is_done(key, facts):
        actions = (*nav, _post("next", copy.LABEL_NEXT, primary=True))
        return GuideCard(
            "already_done",
            key,
            top,
            title,
            _already_done(existing, key),
            (),
            (),
            actions,
            None,
            None,
        )
    if _on_path(step, path):
        return None
    actions = (
        CardAction(copy.TAKE_ME_BACK, "link", step.route, True),
        _post("pause", copy.LABEL_PAUSE),
    )
    return GuideCard(
        "off_path", key, top, title, _step_body(key, starter), (), (), actions, None, None
    )


def _plain_card(
    state: guide.GuideState,
    step: guide.Step,
    top: str,
    starter: GuideStarter,
    *,
    resumed: bool,
) -> GuideCard:
    """The step on its own page, waiting for the user."""
    key = step.key
    text = copy.STEP_COPY[key]
    nav = _nav(state, key)
    primary = _primary(key)
    variant: Variant = "resumed" if resumed else ("tour" if step.kind == "tour" else "do")
    return GuideCard(
        variant,
        key,
        top,
        text.title,
        _step_body(key, starter),
        _tasks(key, starter, done=False),
        _pins(text.pins, starter),
        (*nav, primary) if primary else nav,
        step.ring,
        None,
        copy.STEP1_PASSKEY_HINT if key == "make_it_yours" else "",
        copy.RESUMED_NOTE if resumed else "",
    )


def card_view(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    path: str,
    starter: GuideStarter,
    *,
    existing: str = "",
    resumed: bool = False,
) -> GuideCard | None:
    """The card for `path`, or `None` when none shows (not running, paused, dismissed, finished).

    `existing` is the name of the user's first account, for the already-done line of the
    `account` step; `resumed` marks the first card after a resume.
    """
    key = state.current_step
    if key is None or guide.display_status(state) not in _RUNNING:
        return None
    step = _find_step(key)
    if state.chapter_end:
        return _chapter_done(step)
    top = guide.top_line(state)
    if guide.step_status(state, key) == "done":
        return _done_card(state, facts, key, top, starter)
    interrupt = _interrupt(state, facts, step, path, starter, existing=existing)
    if interrupt is not None:
        return interrupt
    return _plain_card(state, step, top, starter, resumed=resumed)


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


def page_tour_card(page: str, starter: GuideStarter, url: str | None = None) -> GuideCard | None:
    """The tour card of a page (its step tour's lines, no pause, a `done` link back), or `None`.

    `page` is the tour id; `url` is the page itself when its id is a pattern (a goal's detail).
    """
    tour = copy.PAGE_TOURS.get(page)
    if tour is None:
        return None
    if tour.pins:
        pins, body = tour.pins, tour.body
    else:
        text = copy.STEP_COPY[tour.step]
        step = _find_step(tour.step)
        pins = (*text.pins, *text.done_pins)
        body = _step_body(tour.step, starter) if step.kind == "tour" else copy.PAGE_TOUR_BODY
    return GuideCard(
        "tour",
        tour.step,
        copy.PAGE_TOUR_LINE,
        tour.title,
        body,
        (),
        _pins(pins, starter),
        (CardAction(copy.LABEL_DONE, "link", url or page, True),),
        None,
        None,
        pausable=False,
    )


def overlay_tour_card(overlay: str, starter: GuideStarter) -> GuideCard | None:
    """The tour card of an overlay (#599); `None` if unknown, or the starter's while it is hidden.

    `got it` posts to `/guide/tour/seen`: the tour is remembered for this user and the card closes.
    """
    tour = copy.OVERLAY_TOURS.get(overlay)
    entry = next((t for t in guide.GUIDE_OVERLAYS if t.tour_id == overlay), None)
    if tour is None or entry is None or (entry.needs_starter and not starter.show):
        return None
    return GuideCard(
        "tour",
        tour.step,
        copy.OVERLAY_TOP_LINES[overlay],
        tour.title,
        "",
        (),
        _pins(tour.pins, starter),
        (CardAction(copy.LABEL_GOT_IT, "post", f"{GUIDE_URL}/tour/seen?overlay={overlay}"),),
        None,
        None,
        pausable=False,
    )


def menu_view(state: guide.GuideState, page: str | None) -> GuideMenu:
    """The guide rows for a page: `take the guide` resumes a run on a step, else starts one."""
    running = state.current_step is not None and state.status in ("in_progress", "paused")
    if state.status == "finished":
        label = copy.MENU_TAKE_AGAIN
    elif state.current_step is not None and running:
        position = guide.STEP_KEYS.index(state.current_step) + 1
        label = copy.MENU_TAKE_N.format(n=position, total=len(guide.STEPS))
    else:
        label = copy.MENU_TAKE
    return GuideMenu(
        f"{GUIDE_URL}/tour?page={quote(page, safe='/')}" if page else None,
        copy.MENU_TOUR,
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


def preferences_view(progress: GuideProgress) -> PreferencesGuide:
    """Counts and labels of the preferences Guide card; the numbers come from the service."""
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
        f"{progress.done} of {progress.total} steps done", rows, progress.resume_step
    )
