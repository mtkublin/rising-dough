"""The copy dataclasses of the guide (ADR-0192): a point, a step's card lines, a page tour.

Split out of `guide_copy` (file size, G25) so the tour pins can live in `guide_copy_tours`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PinCopy:
    number: int
    target: str  # `data-guide-pin` value
    lead: str
    text: str
    starter_only: bool = False
    needs: str = ""  # the `guide_view.PIN_NEEDS` fact the point shows on; empty: always shown
    slot: int = 0  # the page's `data-guide-pin` the line lights; 0: the same as `number`
    phone_lead: str = ""  # the line's lead below 48rem, when the control sits in the row menu
    phone_text: str = ""  # and its text (D12); both empty: the same line at every width


@dataclass(frozen=True)
class StepCopy:
    title: str
    body: str
    done_body: str
    fed: str | None = None  # the starter milestone the step feeds
    pins: tuple[PinCopy, ...] = ()
    done_pins: tuple[PinCopy, ...] = ()  # shown once the step is done
    dialog: str = ""  # the card's line while the step's dialog is open (replaces the body)
    cancelled: str = ""  # the line after the dialog closed with nothing saved


@dataclass(frozen=True)
class PageTourCopy:
    step: str  # the step whose pin copy the page tour reuses (its own id when `pins` is set)
    title: str
    pins: tuple[PinCopy, ...] = ()  # a tour of its own, no step behind it (#350, #351)
    body: str = ""
    admin_only: bool = False  # a member gets no card, the page is not theirs (#352)
