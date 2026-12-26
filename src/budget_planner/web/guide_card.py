"""The guide card's model (ADR-0192): the frozen `GuideCard` and its parts.

Split out of `guide_view` (file size, G25), which builds these and re-exports them. No logic
beyond the card's read-only properties; the copy lives in `guide_copy`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from budget_planner.domain import guide
from budget_planner.web import guide_copy as copy

GUIDE_URL: Final = "/guide"
Variant = Literal[
    "do",
    "tour",
    "done",
    "already_done",
    "off_path",
    "resumed",
    "chapter_done",
    "unavailable",
    "prerequisite",
    "finish",
    "skipped",
]
ActionKind = Literal["post", "link"]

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
    number: int  # the line's label, 1..k: presentation only, renumbered when a point drops
    target: str
    lead: str
    text: str
    slot: int = 0  # the page's `data-guide-pin` the line lights, never renumbered
    phone_lead: str = ""  # the phone wording (D12): the control is in the row menu
    phone_text: str = ""


@dataclass(frozen=True)
class CardAction:
    label: str
    kind: ActionKind
    target: str  # POST endpoint or link href
    primary: bool = False
    fields: tuple[tuple[str, str], ...] = ()  # hidden form fields the post carries
    nav: bool = (
        False  # sits in the nav row, the link style (`rd-btn--link`); a link follows the posts
    )
    dialog: str = ""  # a link that opens a dialog: its HTMX GET (the href stays the no-JS page)
    outline: bool = False  # an outline button, not a link button (the overlay tour's `got it`)


def find_step(key: str) -> guide.Step:
    """The catalogue step `key` names, after a renamed key resolves."""
    return next(s for s in guide.STEPS if s.key == guide.resolve_step(key))


@dataclass(frozen=True)
class WindowRow:
    """One line of the anchor step's window box (spec guide-rework D9): `On payday:` and its
    windows, then the muted `Calendar months:` line."""

    lead: str
    text: str
    muted: bool = False


@dataclass(frozen=True)
class CardDisclosure:
    """A collapsed `how it works` under the card body (spec guide-rework D9): closed by default,
    its text outside the card's word budget (wording v5: a collapsed disclosure is not counted)."""

    summary: str
    text: str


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
    seen_tour: str = ""  # a tour id: the card posts `/guide/tours/seen` once it loads (#784)
    pausable: bool = True  # a page tour is not a run: no pause control
    summary: tuple[SummaryRow, ...] = ()  # the finish card's ticks
    fed_state: str = ""  # the jar's `data-state` in the fed line; empty without a fed line
    disclosure: CardDisclosure | None = None  # fragments/guide/disclosure.html draws it
    window: tuple[WindowRow, ...] = ()  # the anchor step's window box
    where: str = ""  # `now on Categories` on arrival at the step's page (#777)
    phone_line: str = ""  # shown below 48rem only, on its own line under the body (#805)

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
