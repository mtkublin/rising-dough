"""Fortune aggregation — Assets / Liabilities / Net worth split.

See ADR-0024. ``derive_balance`` + ``signed_legs`` arithmetic (ADR-0008) is
untouched; this module is a pure reporting composition that groups per-account
balances by ``is_liability``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from budget_planner.domain.accounts import Account
from budget_planner.repositories import accounts as accounts_repo
from budget_planner.services import balance as balance_service, fx as fx_service


@dataclass(frozen=True, slots=True)
class FortuneTotals:
    """Per-currency buckets + base-currency selections (ADR-0024)."""

    assets_by_ccy: dict[str, int]
    liabilities_by_ccy: dict[str, int]
    net_by_ccy: dict[str, int]
    assets_base: int
    liabilities_base: int
    net_base: int
    unconverted_ccys: tuple[str, ...] = ()


def _accounts_and_balances(
    conn: sqlite3.Connection, user_id: int
) -> tuple[Sequence[Account], Mapping[int, int]]:
    accounts = accounts_repo.list_all(conn, user_id)
    return accounts, balance_service.derive_balances(conn, user_id, accounts)


def compute_fortune(
    conn: sqlite3.Connection,
    user_id: int,
    converter: fx_service.FxConverter,
    *,
    skip_unconvertible: bool = False,
    loaded: tuple[Sequence[Account], Mapping[int, int]] | None = None,
) -> FortuneTotals:
    """Return the Assets / Liabilities / Net split over live accounts (ADR-0139, Q-009).

    Per-currency buckets stay native; ``*_base`` fields sum each account at the latest cached
    rate; a missing rate raises ``FxUnavailableError`` unless ``skip_unconvertible`` (T-UR69)
    leaves the account out and lists its currency in ``unconverted_ccys``. ``loaded`` is the
    caller's already read ``(accounts, balances)`` of the same user (skips both reads).
    """
    assets_by_ccy: dict[str, int] = {}
    liabilities_by_ccy: dict[str, int] = {}
    net_by_ccy: dict[str, int] = {}
    assets_base = 0
    liabilities_base = 0
    net_base = 0
    unconverted: set[str] = set()
    accounts, balances = loaded or _accounts_and_balances(conn, user_id)
    for account in accounts:
        bal = balances[account.id]
        ccy = account.currency
        if account.is_liability:
            liabilities_by_ccy[ccy] = liabilities_by_ccy.get(ccy, 0) + abs(bal)
        else:
            assets_by_ccy[ccy] = assets_by_ccy.get(ccy, 0) + bal
        net_by_ccy[ccy] = net_by_ccy.get(ccy, 0) + bal
        if skip_unconvertible and not converter.has_rate(ccy):
            unconverted.add(ccy)
            continue
        in_base, owed_base = converter.to_base(bal, ccy), converter.to_base(abs(bal), ccy)
        if account.is_liability:
            liabilities_base += owed_base
        else:
            assets_base += in_base
        net_base += in_base
    return FortuneTotals(
        assets_by_ccy=assets_by_ccy,
        liabilities_by_ccy=liabilities_by_ccy,
        net_by_ccy=net_by_ccy,
        assets_base=assets_base,
        liabilities_base=liabilities_base,
        net_base=net_base,
        unconverted_ccys=tuple(sorted(unconverted)),
    )


def net_in_currency(
    conn: sqlite3.Connection, user_id: int, converter: fx_service.FxConverter, currency: str
) -> int | None:
    """Today's net (assets minus liabilities) in ``currency``; None when a rate is missing."""
    totals = compute_fortune(conn, user_id, converter, skip_unconvertible=True)
    base = converter.base_currency
    if not (converter.has_rate(base) and converter.has_rate(currency)):
        return None
    return converter.to_currency(totals.net_base, base, currency)


__all__ = ["FortuneTotals", "compute_fortune", "net_in_currency"]
