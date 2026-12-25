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

from budget_planner.domain import guide, money, periods
from budget_planner.services.guide import GuideProgress
from budget_planner.web import guide_copy as copy, guide_copy_overlay as overlay_copy
from budget_planner.web.view_models import day_month, month_name

Variant = Literal[
    "do",
    "tour",
    "done",
    "already_done",
    "off_path",
    "resumed",
    "chapter_done",
    "unavailable",
    "finish",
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
    name_set: bool = False  # the user gave the starter a name of their own


@dataclass(frozen=True)
class CardTask:
    label: str
    hint: str
    done: bool
    key: str = ""  # `data-guide-task-aside`: the client may rewrite the aside of a ticked task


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
    fields: tuple[tuple[str, str], ...] = ()  # hidden form fields the post carries


@dataclass(frozen=True)
class SummaryRow:
    """One line of the finish summary: a tick, what was set up and the page it lives on."""

    done: bool
    text: str
    page: str
    url: str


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
    offer: tuple[CardAction, ...] = ()  # the step's own choices, on their own row above the nav
    pausable: bool = True  # a page tour is not a run: no pause control
    summary: tuple[SummaryRow, ...] = ()  # the finish card's ticks
    fed_state: str = ""  # the jar's `data-state` in the fed line; empty without a fed line

    @property
    def is_overlay(self) -> bool:
        """An overlay tour card: it rides in the top layer, above the dialog it explains (#599)."""
        return self.step.startswith(copy.OVERLAY_STEP_PREFIX)

    @property
    def close_label(self) -> str:
        return copy.LABEL_CLOSE

    @property
    def pause_label(self) -> str:
        return copy.LABEL_PAUSE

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
    def save_failed_line(self) -> str:
        """The line after a save failed on the server while the step's dialog was open."""
        return copy.SAVE_FAILED

    @property
    def dialog_ring(self) -> str:
        """The ring key while the dialog is open (the kind tab to pick); empty when it stays put."""
        return copy.DIALOG_RING.get(self.step, "")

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


def _post(
    verb: str, label: str, *, primary: bool = False, fields: tuple[tuple[str, str], ...] = ()
) -> CardAction:
    return CardAction(label, "post", f"{GUIDE_URL}/{verb}", primary, fields)


def _find_step(key: str) -> guide.Step:
    return next(s for s in guide.STEPS if s.key == guide.resolve_step(key))


def _on_path(step: guide.Step, path: str) -> bool:
    return path == step.route or path in copy.EXTRA_PATHS.get(step.key, ())


def _pins(pins: tuple[copy.PinCopy, ...], starter: GuideStarter) -> tuple[CardPin, ...]:
    """Starter-only pins drop out while the starter is hidden; the rest are renumbered."""
    kept = [p for p in pins if starter.show or not p.starter_only]
    first = kept[0].number if kept else 0
    return tuple(
        CardPin(first + i, p.target, p.lead.replace("{name}", starter.name), p.text)
        for i, p in enumerate(kept)
    )


def _goal_tasks(facts: guide.GuideFacts | None, currency: str) -> tuple[CardTask, ...]:
    """The goal step's two optional tasks; ticked from the goal and the money set aside."""
    if facts is None:
        return (
            CardTask(copy.TASK_GOAL_CREATE, copy.TASK_OPTIONAL, False),
            CardTask(copy.TASK_GOAL_ALLOCATE, copy.TASK_OPTIONAL, False),
        )
    made = facts.goals >= 1
    aside = facts.allocated_minor > 0
    return (
        CardTask(copy.TASK_GOAL_CREATE, facts.goal_name if made else copy.TASK_OPTIONAL, made),
        CardTask(
            copy.TASK_GOAL_ALLOCATE,
            money.format_figure(facts.allocated_minor, currency) if aside else copy.TASK_OPTIONAL,
            aside,
        ),
    )


def _tasks(
    step: str,
    starter: GuideStarter,
    *,
    done: bool,
    facts: guide.GuideFacts | None = None,
    currency: str = "",
    ticked: tuple[str, ...] = (),
) -> tuple[CardTask, ...]:
    """Step 1's tasks: theme (ticked by its record-only POST) and, with the starter, its name."""
    if step == "goal":
        return _goal_tasks(facts, currency)
    if step != "make_it_yours" or not starter.show:
        return ()  # a single task is not a list: tasks show with 2 or more
    named = done or starter.name_set
    return (
        CardTask(
            copy.TASK_THEME,
            copy.TASK_THEME_HINT,
            done or copy.TASK_KEY_THEME in ticked,
            copy.TASK_KEY_THEME,
        ),
        CardTask(
            copy.TASK_NAME.format(name=starter.name),
            starter.name if named else copy.TASK_NAME_HINT,
            named,
        ),
    )


def _step_body(step: str, starter: GuideStarter) -> str:
    if step == "make_it_yours" and starter.show:
        return copy.STEP1_BODY_STARTER.format(name=starter.name)
    if step == "make_it_yours":
        return copy.STEP1_BODY_HIDDEN.format(name=starter.name)
    return copy.STEP_COPY[step].body


def _fed_line(step: str, starter: GuideStarter, facts: guide.GuideFacts) -> str | None:
    fed = copy.STEP_COPY[step].fed
    if fed is None or not starter.show:
        return None
    if step == "goal" and facts.allocated_minor > 0:
        fed += copy.GOAL_FED_ALLOCATED
    return copy.FED_LINE.format(fed=fed, name=starter.name)


# the tours that tick by reading (v2, #775); ripple ticks when the forecast opens
_READ_ONLY_TOURS = frozenset({"accounts_tour", "rules", "one_month"})


def _primary(key: str) -> CardAction | None:
    """The action that moves on by itself; steps waiting for the user's own action have none."""
    if key in _READ_ONLY_TOURS:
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


_TEEN: Final = (11, 12, 13)
_ORDINAL_SUFFIX: Final = (
    "th",
    "st",
    "nd",
    "rd",
    "th",
    "th",
    "th",
    "th",
    "th",
    "th",
)  # by last digit


def _ordinal(day: int) -> str:
    """`7th`, `1st`, `22nd`, `11th`: a day of the month as the card says it."""
    suffix = "th" if day in _TEEN else _ORDINAL_SUFFIX[day % 10]
    return f"{day}{suffix}"


def _window(period: guide.AnchorPeriod) -> str:
    """`7 nov \u2192 7 dec, 17 days left`."""
    left = (
        copy.DAYS_LEFT_ONE
        if period.days_left == 1
        else copy.DAYS_LEFT.format(days=period.days_left)
    )
    return copy.PERIOD_WINDOW.format(
        start=day_month(period.start), end=day_month(period.end), left=left
    )


def _salary_done(
    facts: guide.GuideFacts, period: guide.AnchorPeriod | None
) -> tuple[str, tuple[CardAction, ...]]:
    """The salary step's done body and its anchor offer: the real window, or what it would be."""
    if facts.income_anchor_set:
        if period is None:
            return copy.ANCHOR_SET, ()
        label_month = periods.window_label_month(periods.PeriodWindow(period.start, period.end))
        first = copy.ANCHOR_FIRST.format(month=month_name(label_month[1]), window=_window(period))
        return f"{copy.ANCHOR_SET_DAY.format(day=_ordinal(period.day))} {first}", ()
    offer = (
        _post(
            "anchor",
            copy.LABEL_ANCHOR,
            primary=True,
            fields=(("category_id", str(facts.salary_category_id)),),
        ),
        _post("anchor-skip", copy.LABEL_NOT_NOW),
    )
    if period is None:
        return copy.ANCHOR_OFFER, offer
    ask = copy.ANCHOR_OFFER_DAY.format(day=_ordinal(period.day))
    return f"{ask} {copy.ANCHOR_THEN.format(window=_window(period))}", offer


def _done_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    key: str,
    top: str,
    starter: GuideStarter,
    *,
    period: guide.AnchorPeriod | None,
    currency: str,
) -> GuideCard:
    text = copy.STEP_COPY[key]
    body = text.done_body
    offer: tuple[CardAction, ...] = ()
    if (
        key == "pay"
    ):  # interim: the anchor offer rides on the pay done card until #778's step 7 card
        body, offer = _salary_done(facts, period)
    if key == "goal" and facts.allocated_minor > 0:
        body = copy.GOAL_DONE_ALLOCATED.format(
            amount=money.format_figure(facts.allocated_minor, currency),
            account=facts.allocated_account,
            goal=facts.goal_name,
        )
    fed_line = _fed_line(key, starter, facts)
    return GuideCard(
        "done",
        key,
        top,
        text.title,
        body,
        _tasks(key, starter, done=True, facts=facts, currency=currency),
        _pins(text.done_pins, starter),
        (*_nav(state, key), _post("next", copy.LABEL_NEXT, primary=not offer)),
        None,
        fed_line,
        fed_state=starter.state if fed_line else "",
        offer=offer,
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


def _ring(step: guide.Step, facts: guide.GuideFacts) -> str | None:
    """The ring key the card names; the budget step rings its first open category's control."""
    if step.key == "budget":
        return f"budget:{facts.budget_category_id}" if facts.budget_category_id else None
    return step.ring


def _plain_card(
    state: guide.GuideState,
    step: guide.Step,
    top: str,
    starter: GuideStarter,
    facts: guide.GuideFacts,
    *,
    resumed: bool,
    currency: str,
    ticked: tuple[str, ...] = (),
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
        _tasks(key, starter, done=False, facts=facts, currency=currency, ticked=ticked),
        _pins(text.pins, starter),
        (*nav, primary) if primary else nav,
        _ring(step, facts),
        None,
        copy.STEP1_PASSKEY_HINT if key == "make_it_yours" and starter.show else "",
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
    period: guide.AnchorPeriod | None = None,
    currency: str = "",
    ticked: tuple[str, ...] = (),
) -> GuideCard | None:
    """The card for `path`, or `None` when none shows (not running, paused, dismissed, finished).

    `existing` is the name of the user's first account, for the already-done line of the
    `account` step; `resumed` marks the first card after a resume; `period` is the pay period
    the salary step's done card names; `currency` formats the goal step's amounts; `ticked` are
    the recorded sub-tasks of the current step.
    """
    key = state.current_step
    if key is None or guide.display_status(state) not in _RUNNING:
        return None
    step = _find_step(key)
    if state.chapter_end:
        return _chapter_done(step)
    top = guide.top_line(state)
    if guide.step_status(state, key) == "done":
        return _done_card(state, facts, key, top, starter, period=period, currency=currency)
    interrupt = _interrupt(state, facts, step, path, starter, existing=existing)
    if interrupt is not None:
        return interrupt
    return _plain_card(
        state, step, top, starter, facts, resumed=resumed, currency=currency, ticked=ticked
    )


@dataclass(frozen=True)
class TodaySlots:
    """The Today page's slot numbers for the goals card and upcoming: they shift up by one
    while the starter is hidden, like the renumbered lines of the step 12 card."""

    goals: int
    upcoming: int


def today_slots(starter_shown: bool) -> TodaySlots:
    return TodaySlots(5, 6) if starter_shown else TodaySlots(4, 5)


def _plan_line(facts: guide.GuideFacts, currency: str) -> SummaryRow:
    parts = [
        copy.FINISH_PLAN_CATEGORIES.format(count=facts.own_categories)
        if facts.own_categories
        else "",
        copy.FINISH_PLAN_SALARY if facts.active_recurring_income else "",
        copy.FINISH_PLAN_BUDGET.format(
            amount=money.format_figure(facts.budget_total_minor, currency)
        )
        if facts.budget_this_period
        else "",
    ]
    shown = [p for p in parts if p]
    return SummaryRow(
        len(shown) == len(parts),
        ", ".join(shown) or copy.FINISH_PLAN,
        "plan",
        _find_step("budget").route,
    )


def _ledger_line(facts: guide.GuideFacts) -> SummaryRow:
    parts = [
        copy.FINISH_LEDGER_ENTRY if facts.actual_entries else "",
        copy.FINISH_LEDGER_PLANNED if facts.planned_entries else "",
        copy.FINISH_LEDGER_RULE if facts.recurring_expenses else "",
    ]
    shown = [p for p in parts if p]
    return SummaryRow(
        len(shown) == len(parts),
        ", ".join(shown) or copy.FINISH_LEDGER,
        "ledger",
        _find_step("entry").route,
    )


def finish_card(
    state: guide.GuideState,
    facts: guide.GuideFacts,
    starter: GuideStarter,
    *,
    account: str,
    currency: str,
) -> GuideCard:
    """The summary after `finish` (UG1): what the run set up, ticked from the user's data.

    Version 2 has no theme row: the theme and the starter's name moved into the welcome (#775).
    """
    del state, starter  # kept for the callers; the rows read the user's data only
    rows = (
        SummaryRow(
            facts.accounts >= 1,
            account or copy.FINISH_ACCOUNT,
            "accounts",
            _find_step("account").route,
        ),
        _plan_line(facts, currency),
        _ledger_line(facts),
        SummaryRow(
            facts.goals >= 1, facts.goal_name or copy.FINISH_GOAL, "goals", _find_step("goal").route
        ),
    )
    return GuideCard(
        "finish",
        "today",
        copy.FINISH_LINE,
        copy.FINISH_TITLE,
        copy.FINISH_BODY,
        (),
        (),
        (CardAction(copy.LABEL_DONE, "link", _find_step("today").route, True),),
        None,
        None,
        pausable=False,
        summary=rows,
    )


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
        copy.PAGE_TOUR_LINE.format(where=copy.PAGE_TOUR_WHERE[page]),
        tour.title,
        body,
        (),
        _pins(pins, starter),
        (CardAction(copy.LABEL_GOT_IT, "link", url or page, True),),
        None,
        None,
        pausable=False,
    )


def overlay_tour_card(overlay: str, starter: GuideStarter) -> GuideCard | None:
    """The tour card of an overlay (#599); `None` if unknown, or the starter's while it is hidden.

    `got it` posts to `/guide/tour/seen`: the tour is remembered for this user and the card closes.
    """
    tour = overlay_copy.OVERLAY_TOURS.get(overlay)
    entry = next((t for t in guide.GUIDE_OVERLAYS if t.tour_id == overlay), None)
    if tour is None or entry is None or (entry.needs_starter and not starter.show):
        return None
    return GuideCard(
        "tour",
        tour.step,
        overlay_copy.OVERLAY_TOP_LINES[overlay],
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
        position = guide.STEP_KEYS.index(guide.resolve_step(state.current_step, state.scope)) + 1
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
    start_label: str  # `start` before the first run, `start over` after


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
        f"{progress.done} of {progress.total} steps done",
        rows,
        progress.resume_step,
        copy.PREFS_START_OVER if progress.started else copy.PREFS_START,
    )
