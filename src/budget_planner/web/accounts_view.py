"""Accounts view-model values (T-Q256, Q-070, T-UR08).

One owner for credit-card utilisation so the card, the table row, the index
and the reconcile modal render the same precomputed numbers instead of doing
arithmetic in templates; also the handoff accounts page values (hero, row,
trend polyline). The percentage comes from the canonical
``domain.money.percent_of`` (whole percent, floored).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import cast

from budget_planner.domain.accounts import Account, AccountReferences, AccountStats
from budget_planner.domain.money import (
    ISO_4217_CURRENCIES,
    format_figure,
    format_major,
    format_money,
    percent_of,
)
from budget_planner.domain.snapshots import AccountSnapshot
from budget_planner.services.account_planned import AccountPlanned
from budget_planner.services.accounts import AccountGoalFigures
from budget_planner.services.balance import sparkline_points
from budget_planner.web.ledger_upcoming_view import upcoming_url
from budget_planner.web.paths import (
    DELETE_PATH,
    EDIT_PATH,
    GOALS_PATH,
    GOALS_TAB_URL,
    PLAN_RULES_PATH,
)
from budget_planner.web.view_models import ROW_BAR_CELLS, BarSpans, HeroFit, bar_spans, hero_fit

_FULL_BAR_PCT = 100
_SPARKLINE_WIDTH = 120
_SPARKLINE_HEIGHT = 32


@dataclass(frozen=True)
class CreditUtilisation:
    """Utilisation of a credit limit. Amounts are minor units, percents whole."""

    limit_minor: int
    used_minor: int
    available_minor: int
    over_limit_minor: int
    used_pct: int
    bar_pct: int


def credit_utilisation(account: Account, balance_minor: int) -> CreditUtilisation | None:
    """Utilisation for a liability with a positive credit limit, else ``None``.

    ``balance_minor`` is the derived balance (negative when money is owed).
    """
    limit = account.credit_limit_minor or 0
    if not account.is_liability or limit <= 0:
        return None
    used = max(-balance_minor, 0)
    used_pct = percent_of(used, limit)
    return CreditUtilisation(
        limit_minor=limit,
        used_minor=used,
        available_minor=max(limit - used, 0),
        over_limit_minor=max(used - limit, 0),
        used_pct=used_pct,
        bar_pct=min(used_pct, _FULL_BAR_PCT),
    )


def sparkline_fields(series: list[tuple[date, int]]) -> dict[str, object]:
    """Precomputed sparkline template values for one balance series (no template math)."""
    values = [v for _, v in series]
    points = sparkline_points(values, width=_SPARKLINE_WIDTH, height=_SPARKLINE_HEIGHT)
    area = (
        f"0,{_SPARKLINE_HEIGHT} {points} {_SPARKLINE_WIDTH},{_SPARKLINE_HEIGHT}" if points else ""
    )
    return {
        "sparkline_points": points,
        "sparkline_values": values,
        "sparkline_area_points": area,
        "sparkline_width": _SPARKLINE_WIDTH,
        "sparkline_height": _SPARKLINE_HEIGHT,
    }


# --- T-UR08: handoff accounts page view-models --------------------------------
_TREND_WIDTH = 100
_TREND_HEIGHT = 28
_TREND_MARGIN = 2
_TREND_POINTS = 11
_TREND_PLOT_HEIGHT = _TREND_HEIGHT - 2 * _TREND_MARGIN


@dataclass(frozen=True, slots=True)
class TrendView:
    """Sparkline polyline for the handoff 100x28 box (``charts/sparkline``)."""

    points: str
    negative: bool
    width: int = _TREND_WIDTH
    height: int = _TREND_HEIGHT
    margin: int = _TREND_MARGIN


def trend_view(series: list[tuple[date, int]], balance_minor: int) -> TrendView:
    """At most 11 evenly spaced points (x every 10), y inverted inside a 2 px margin.

    The polyline is drawn in a ``margin``-translated group, so ``points`` are plain
    ``x,y`` pairs of ``sparkline_points``; a series under two points yields no line.
    """
    values = [v for _, v in series]
    last = len(values) - 1
    if last + 1 > _TREND_POINTS:
        values = [values[int(i * last / (_TREND_POINTS - 1))] for i in range(_TREND_POINTS)]
    points = sparkline_points(values, width=_TREND_WIDTH, height=_TREND_PLOT_HEIGHT)
    return TrendView(points=points, negative=balance_minor < 0)


@dataclass(frozen=True, slots=True)
class CreditLine:
    """``used 16% \u00b7 available X of LIMIT`` with its 10-cell block bar."""

    used_pct: int
    available_minor: int
    limit_minor: int
    bar: BarSpans


def credit_line(util: CreditUtilisation) -> CreditLine:
    return CreditLine(
        used_pct=util.used_pct,
        available_minor=util.available_minor,
        limit_minor=util.limit_minor,
        bar=bar_spans(util.bar_pct, ROW_BAR_CELLS, is_over=util.over_limit_minor > 0),
    )


@dataclass(frozen=True, slots=True)
class AccountRow:
    """Everything one ``rows/account-row`` prints; the template does no logic."""

    id: int
    name: str
    kind: str
    subtitle: str
    currency: str
    balance_minor: int
    balance_text: str
    negative: bool
    txn_count: int
    checked: str
    trend: TrendView
    credit: CreditLine | None
    after_text: str | None
    aside: GoalAside | None
    menu_id: str
    menu_sub: str
    menu_items: tuple[dict[str, object], ...]
    guide_focus: bool = False  # the account the guide's pins sit on (the newest), see mark_focus
    guide_aside: bool = False  # pin 2: this row shows "set aside · free", see mark_focus
    guide_over: bool = False  # pin 3: this row shows the over-set-aside text


def mark_focus(rows: Sequence[AccountRow]) -> list[AccountRow]:
    """Flag the guide's account: the newest (highest id), the rule `GuideFacts.focus_account_id`
    uses, so view and facts agree without building the facts on every accounts request."""
    newest = max((r.id for r in rows), default=0)
    aside = _pin_row(
        rows, newest, lambda r: bool(r.aside and r.aside.held and not r.aside.over_text)
    )
    over = _pin_row(rows, newest, lambda r: bool(r.aside and r.aside.held and r.aside.over_text))
    return [
        replace(r, guide_focus=r.id == newest, guide_aside=r.id == aside, guide_over=r.id == over)
        for r in rows
    ]


def _pin_row(rows: Sequence[AccountRow], focus_id: int, shows: Callable[[AccountRow], bool]) -> int:
    """The row a point sits on: the focus row when it shows the text, else the first that does."""
    showing = [r.id for r in rows if shows(r)]
    return focus_id if focus_id in showing else next(iter(showing), 0)


def type_label(account_type: str | None) -> str:
    """Account type for display: free text with ``_`` shown as a space (``credit_card``)."""
    return (account_type or "").replace("_", " ")


def checked_label(checked_at: datetime | None) -> str:
    """Newest snapshot or reconciliation as ``01 APR``; ``never`` when the account has none."""
    return "never" if checked_at is None else checked_at.strftime("%d %b").upper()


@dataclass(frozen=True, slots=True)
class GoalAside:
    """The ``set aside for goals`` cell of one row (T-GS07, G1.5); ``held`` is False for a dash.

    ``over_text`` is set when the goals hold more than the balance. ``goals_href`` is empty
    when the goal cannot be linked.
    """

    held: bool
    blank: str
    allocated_text: str
    free_text: str
    over_text: str | None
    goals_label: str
    goals_href: str


@dataclass(frozen=True, slots=True)
class OverNotice:
    """Panel notice for one over-allocated account, with the link to release from its goals."""

    text: str
    release_href: str


def _goal_href(figures: AccountGoalFigures, goal_ids: Mapping[str, int]) -> str:
    """The one goal's page, else the goals tab (many goals, or a goal not found by name)."""
    if len(figures.goal_names) == 1 and figures.goal_names[0] in goal_ids:
        return f"{GOALS_PATH}/{goal_ids[figures.goal_names[0]]}"
    return GOALS_TAB_URL


def _goals_label(figures: AccountGoalFigures) -> str:
    count = len(figures.goal_names)
    return figures.goal_names[0] if count == 1 else f"{count} goals"


def goal_aside(
    acc: Account, figures: AccountGoalFigures | None, goal_ids: Mapping[str, int]
) -> GoalAside:
    """Cell for one account once anything is allocated: dash for none, blank for a liability."""
    blank = "" if acc.is_liability else "\u2014"
    if figures is None or not (figures.allocated_minor or figures.goal_names):
        return GoalAside(False, blank, "", "", None, "", "")
    over = figures.over_allocated_by_minor
    return GoalAside(
        held=True,
        blank=blank,
        allocated_text=format_figure(figures.allocated_minor, acc.currency),
        free_text=format_figure(figures.free_minor, acc.currency),
        over_text=f"\u25b2 over by {format_figure(over, acc.currency)}" if over > 0 else None,
        goals_label=_goals_label(figures),
        goals_href=_goal_href(figures, goal_ids),
    )


def over_notice(
    acc: Account, figures: AccountGoalFigures, goal_ids: Mapping[str, int]
) -> OverNotice:
    amount = format_figure(figures.over_allocated_by_minor, acc.currency)
    return OverNotice(
        text=f"\u25b2 {acc.name} has {amount} {acc.currency} more set aside than it holds.",
        release_href=_goal_href(figures, goal_ids),
    )


def account_row(card: Mapping[str, object]) -> AccountRow:
    """Row view-model from one ``accounts_data.card_context`` dict."""
    acc = cast(Account, card["account"])
    balance = cast(int, card["balance"])
    stats = cast(AccountStats, card["stats"])
    planned = cast(AccountPlanned | None, card["planned"])
    util = cast(CreditUtilisation | None, card["utilisation"])
    kind = "liability" if acc.is_liability else (type_label(acc.type) or "account")
    shows_after = planned is not None and planned.net_minor != 0
    return AccountRow(
        id=acc.id,
        name=acc.name,
        kind=kind,
        subtitle=f"{type_label(acc.type) or 'credit card'} · liability"
        if acc.is_liability
        else kind,
        currency=acc.currency,
        balance_minor=balance,
        balance_text=format_figure(balance, acc.currency),
        negative=balance < 0,
        txn_count=stats.txn_count,
        checked=checked_label(cast("datetime | None", card["checked_at"])),
        trend=trend_view(cast(list[tuple[date, int]], card["series"]), balance),
        credit=credit_line(util) if util is not None else None,
        after_text=(
            format_figure(planned.projected_minor, acc.currency)
            if planned is not None and shows_after
            else None
        ),
        aside=cast("GoalAside | None", card.get("aside")),
        menu_id=f"account-menu-{acc.id}",
        menu_sub=f"{kind} · {format_figure(balance, acc.currency, with_currency=True)}",
        menu_items=(
            {"label": "reconcile", "hx_get": f"/accounts/{acc.id}/reconcile", "phone": True},
            {"label": "edit", "hx_get": f"/accounts/{acc.id}{EDIT_PATH}"},
            {
                "label": "delete",
                "hx_get": f"/accounts/{acc.id}{EDIT_PATH}?intent=delete",
                "danger": True,
            },
        ),
    )


@dataclass(frozen=True, slots=True)
class AccountsHero:
    """Net-worth hero figures (base currency) as printed text."""

    count: int
    fit: HeroFit
    net_text: str
    assets_text: str
    liabilities_text: str
    planned_text: str
    set_aside_text: str | None


def accounts_hero(
    *,
    count: int,
    net_minor: int,
    assets_minor: int,
    liabilities_minor: int,
    planned_minor: int,
    currency: str,
    set_aside_minor: int | None = None,
) -> AccountsHero:
    """Hero values; ``liabilities_minor`` is the stored (positive) owed amount, shown negative.

    ``set_aside_minor`` (base currency) is given once anything is allocated (T-GS07).
    """
    return AccountsHero(
        count=count,
        fit=hero_fit(net_minor, currency),
        net_text=format_figure(net_minor, currency),
        assets_text=format_figure(assets_minor, currency),
        liabilities_text=format_figure(-liabilities_minor, currency),
        planned_text=format_figure(planned_minor, currency, plus=True),
        set_aside_text=(
            None
            if set_aside_minor is None
            else f"set aside for goals {format_figure(set_aside_minor, currency)}"
        ),
    )


@dataclass(frozen=True, slots=True)
class SnapshotLine:
    """One ``rows/reconcile-snapshot`` line: ``01 APR`` and the snapshot balance."""

    taken: str
    amount_minor: int


def snapshot_line(snapshot: AccountSnapshot) -> SnapshotLine:
    return SnapshotLine(
        taken=snapshot.taken_at.strftime("%d %b").upper(), amount_minor=snapshot.balance
    )


# --- T-UR08b: account dialogs (new, edit, delete) ------------------------------
ACCOUNT_TYPES = ("bank", "cash", "savings", "investment", "credit card")


@dataclass(frozen=True, slots=True)
class TypeOption:
    value: str
    label: str
    selected: bool


@dataclass(frozen=True, slots=True)
class AccountDialog:
    """Everything ``dialog-account`` prints for the new and edit dialogs (no template logic)."""

    editing: bool
    dialog_id: str
    title: str
    action: str
    target: str
    swap: str
    submit_label: str
    hero: dict[str, object] | None
    name: str
    currency: str
    type_options: tuple[TypeOption, ...]
    is_liability: bool
    counts_as: str  # "asset" or "liability": the read-only kind of an existing account
    credit_limit: str
    liability_hint: str
    as_of: str  # ISO date the opening balance is as of (the day of creation); "" when editing


def _type_options(selected: str) -> tuple[TypeOption, ...]:
    """Type choices; a stored ``credit_card`` is the one ``credit card`` option, value kept."""
    values = [selected if v == type_label(selected) else v for v in ACCOUNT_TYPES]
    if selected and selected not in values:
        values.append(selected)
    options = [TypeOption(v, type_label(v), v == selected) for v in values]
    if not selected:
        options.insert(0, TypeOption("", "none", True))
    return tuple(options)


def _new_dialog(
    entered: Mapping[str, str], problems: Mapping[str, str], base: str, today: date
) -> AccountDialog:
    currency = entered.get("currency", "")
    typed = currency.strip().upper()
    hero: dict[str, object] = {
        # the chip follows a known typed code (an unknown one shows in the field error)
        "currency": typed if typed in ISO_4217_CURRENCIES else base,
        "amount_value": entered.get("opening_balance", "0.00"),
        "amount_label": "Opening balance",
        "amount_id": "field-opening_balance",
        "amount_name": "opening_balance",
        "note": "opening balance",
        "error": problems.get("opening_balance"),
    }
    return AccountDialog(
        editing=False,
        dialog_id="new-account",
        title="new account",
        action="/accounts",
        target="#account-form",
        swap="outerHTML",
        submit_label="[ create account ]",
        hero=hero,
        name=entered.get("name", ""),
        currency=currency,
        type_options=_type_options(entered.get("type", "bank")),
        is_liability=entered.get("is_liability", "") == "on",
        counts_as="",
        credit_limit=entered.get("credit_limit", ""),
        liability_hint="",
        as_of=today.isoformat(),
    )


def _edit_dialog(
    acc: Account, entered: Mapping[str, str], txn_count: int, *, rejected: bool
) -> AccountDialog:
    limit = format_major(acc.credit_limit_minor, acc.currency) if acc.credit_limit_minor else ""
    plural = "" if txn_count == 1 else "s"
    hint = f"\u25b2 {txn_count} transaction{plural}: this balance will count against net worth."
    return AccountDialog(
        editing=True,
        dialog_id="edit-account",
        title=f"edit account \u00b7 {acc.name}",
        action=f"/accounts/{acc.id}",
        target=f"#account-{acc.id}",
        swap="outerHTML",
        submit_label="[ save ]",
        hero=None,
        name=entered.get("name", acc.name),
        currency=acc.currency,
        type_options=_type_options(entered.get("type", acc.type or "")),
        is_liability=acc.is_liability,  # fixed at creation: never the entered value
        counts_as="liability" if acc.is_liability else "asset",
        credit_limit=entered.get("credit_limit", limit),
        liability_hint="" if rejected else hint,  # a 422 shows its errors, not the note
        as_of="",
    )


def account_dialog(
    acc: Account | None,
    *,
    values: Mapping[str, str] | None = None,
    base_currency: str,
    today: date,
    txn_count: int = 0,
    errors: Mapping[str, str] | None = None,
) -> AccountDialog:
    """New (``acc`` is ``None``) or edit dialog values; ``values`` refill a rejected submit."""
    entered = values or {}
    if acc is None:
        return _new_dialog(entered, errors or {}, base_currency, today)
    return _edit_dialog(acc, entered, txn_count, rejected=bool(errors))


@dataclass(frozen=True, slots=True)
class DeleteDialog:
    """The delete confirm or one of its blocked variants (handoff ``delete-account*``)."""

    blocked: bool
    title: str
    text: str
    action: str
    link_label: str
    link_href: str
    link2_label: str = ""
    link2_href: str = ""


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _blocking_phrases(refs: AccountReferences) -> list[str]:
    """The planned and recurring part of a blocked delete: one phrase per kind."""
    phrases: list[str] = []
    if refs.planned:
        phrases.append(_count(refs.planned, "planned item"))
    if refs.recurring:
        phrases.append(_count(refs.recurring, "recurring rule"))
    return phrases


def _blocked_by_transactions(
    acc: Account, refs: AccountReferences, title: str, action: str
) -> DeleteDialog:
    both = bool(refs.planned and refs.recurring)
    items = (
        [f"{refs.planned + refs.recurring} planned or recurring items"]
        if both
        else _blocking_phrases(refs)
    )
    extra = f" and {' and '.join(items)}" if items else ""
    text = f"It still has {_count(refs.transactions, 'transaction')}{extra}."
    return DeleteDialog(
        True,
        title,
        f"{text} Move or delete them first.",
        action,
        f"view {_count(refs.transactions, 'transaction')}",
        f"/ledger?account_id={acc.id}&view=actual",
    )


def _blocked_by_scheduled(
    acc: Account, refs: AccountReferences, title: str, action: str
) -> DeleteDialog:
    """Planned items and/or rules: one link per kind (D5, board delete-account--blocked-*)."""
    account_id = str(acc.id)
    verb = "uses" if refs.planned + refs.recurring == 1 else "use"
    phrases = " and ".join(_blocking_phrases(refs))
    text = f"It has no transactions, but {phrases} still {verb} it. Move or delete them first."
    planned = ("view planned items", upcoming_url({}, {"all": "1", "account_id": account_id}))
    rules = ("view recurring rules", f"{PLAN_RULES_PATH}?account_id={account_id}")
    links = [planned] if refs.planned else []
    if refs.recurring:
        links.append(rules)
    first, second = links[0], (links[1] if len(links) > 1 else ("", ""))
    return DeleteDialog(True, title, text, action, *first, *second)


def _blocked(acc: Account, refs: AccountReferences, balance_minor: int) -> DeleteDialog:
    action = f"/accounts/{acc.id}{DELETE_PATH}"
    title = f"Can\u2019t delete {acc.name}"
    if refs.transactions:
        return _blocked_by_transactions(acc, refs, title, action)
    if refs.planned or refs.recurring:
        return _blocked_by_scheduled(acc, refs, title, action)
    figure = format_figure(balance_minor, acc.currency, with_currency=True)
    return DeleteDialog(
        True, title, f"Its balance is {figure}. Bring it to zero first.", action, "", ""
    )


def delete_dialog(acc: Account, refs: AccountReferences, balance_minor: int) -> DeleteDialog:
    """Confirm when nothing points at the account, else the blocked variant with counts.

    Mirrors ``services.accounts.archive_account``: a non-zero balance or any live
    transaction, planned or recurring row blocks the delete.
    """
    if refs.transactions or refs.planned or refs.recurring or balance_minor:
        return _blocked(acc, refs, balance_minor)
    return DeleteDialog(
        blocked=False,
        title=f"Delete {acc.name}?",
        text="Nothing points at it: no transactions, planned or recurring items. "
        "This can\u2019t be undone.",
        action=f"/accounts/{acc.id}{DELETE_PATH}",
        link_label="",
        link_href="",
    )


# --- T-UR08b: reconcile dialog ----------------------------------------------------
@dataclass(frozen=True, slots=True)
class ReconcileDialog:
    """Everything ``dialog-reconcile`` prints: the signed difference hero, facts and form."""

    title: str
    action: str
    hero_url: str
    target: str
    currency: str
    difference_text: str
    facts_text: str
    field_label: str
    hint: str
    hint_id: str
    value: str
    snapshots: tuple[SnapshotLine, ...]


def _dialog_snapshot(
    acc: Account, credit: CreditUtilisation | None, snapshot: AccountSnapshot
) -> SnapshotLine:
    """A snapshot line in the dialog's own language: available credit when reconciling by it."""
    line = snapshot_line(snapshot)
    if credit is None:
        return line
    after = credit_utilisation(acc, snapshot.balance)
    return line if after is None else SnapshotLine(line.taken, after.available_minor)


def reconcile_dialog(
    acc: Account,
    *,
    current_minor: int,
    difference_minor: int,
    value: str,
    credit: CreditUtilisation | None,
    snapshots: list[AccountSnapshot],
) -> ReconcileDialog:
    """Reconcile dialog values; ``credit`` is set when reconciling by available credit."""
    ccy = acc.currency
    if credit is None:
        field_label, hint = "balance in your bank", ""
    else:
        field_label = "remaining balance in your bank"
        hint = "enter what you can still spend (limit \u2212 spent)"
    return ReconcileDialog(
        title=f"reconcile \u00b7 {acc.name}",
        action=f"/accounts/{acc.id}/reconcile",
        hero_url=f"/accounts/{acc.id}/reconcile?hero=1",
        target=f"#account-{acc.id}",
        currency=ccy,
        difference_text=format_figure(difference_minor, ccy, plus=True),
        facts_text=format_money(current_minor, ccy),
        field_label=field_label,
        hint=hint,
        hint_id="rec-available-help",
        value=value,
        snapshots=tuple(_dialog_snapshot(acc, credit, s) for s in snapshots),
    )
