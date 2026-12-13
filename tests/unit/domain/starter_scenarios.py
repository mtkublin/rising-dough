"""Starter simulator scenarios as event streams for the real builders and ``starter_view``.

Port of the 16 simulated users (s1-s13, h1-h3) of the ADR-0128 simulator (tag
``archive/gamification-starter-sim``, ``scenarios.py`` and ``engine.py``). A seeded day-by-day
behaviour model decides what each user does; the facts go through the real feed-event builders
(``starter_events``) and the daily state comes from ``starter_view``. Pure data: no clock, no I/O.
Day 0 = starter launch = 2027-01-04 (Monday); the fiscal period is the calendar month.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any

from budget_planner.domain import starter_events as se
from budget_planner.domain.starter import FeedEvent, FeedKind, StateSignals, starter_view

EPOCH = date(2027, 1, 4)
STATES = ("dormant", "sleepy", "bubbly", "rising", "overflowing")
RANK = {s: i for i, s in enumerate(STATES)}
DAYS = 182
M1 = 30
_KEEP_DAYS = 60
"""Events older than this cannot be live in the 30-day replay (window <= 30), so they are pruned."""


@dataclass(frozen=True)
class Behaviour:
    active: bool = True
    log_mode: str = "realtime"  # realtime | weekend | monthly
    p_log: float = 0.8
    p_nothing: float = 0.0
    burst: tuple[float, float] | None = None
    recon_every: float = 14
    p_accurate: float = 0.95
    alloc_p_week: float = 0.0
    goal_every: float = 0
    p_budget_met: float = 0.75
    has_budget: bool = True
    p_nw: float = 0.75
    has_recurring: bool = True
    p_promote: float = 0.8
    backfill_on_return: int = 0


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    phases: tuple[tuple[int, Behaviour], ...]
    days: int = DAYS
    pre: int = 0
    n_accounts: int = 2
    setup: dict[int, int] = field(default_factory=dict)
    budget_from: int | None = None
    holdout: bool = False


CAREFUL_NO_GOALS = Behaviour(p_log=0.8, recon_every=14, p_budget_met=0.75, p_nw=0.75)
CAREFUL = replace(CAREFUL_NO_GOALS, alloc_p_week=0.9, goal_every=90)
POWER = Behaviour(
    p_log=0.97,
    p_nothing=0.9,
    recon_every=7,
    p_accurate=0.98,
    alloc_p_week=1.0,
    goal_every=30,
    p_budget_met=1.0,
    p_nw=0.95,
    p_promote=0.95,
)
ABSENT = Behaviour(active=False)
NEW_SETUP = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 1, 7: 3, 8: 4, 9: 4, 10: 6}

SCENARIOS = (
    Scenario("s1", "Careful, no goals", ((0, CAREFUL_NO_GOALS),), pre=60),
    Scenario("s2", "Careful with goals", ((0, CAREFUL),), pre=60),
    Scenario("s3", "Power user", ((0, POWER),), pre=60, n_accounts=4),
    Scenario("s4", "New user, clean", ((0, CAREFUL),), setup=NEW_SETUP, budget_from=1),
    Scenario(
        "s5",
        "New user, messy",
        (
            (
                0,
                Behaviour(
                    p_log=0.7,
                    burst=(0.6, 0.6),
                    recon_every=30,
                    p_accurate=0.5,
                    p_budget_met=0.5,
                    p_nw=0.5,
                    p_promote=0.3,
                ),
            ),
        ),
        setup={1: 0, 3: 0, 6: 10},
        budget_from=10,
    ),
    Scenario(
        "s6",
        "Frugal, many no-spend days",
        ((0, replace(CAREFUL, p_log=0.35, p_nothing=0.7)),),
        pre=60,
    ),
    Scenario("s7", "Existing user at launch", ((-120, CAREFUL_NO_GOALS), (0, CAREFUL)), pre=120),
    Scenario(
        "s8",
        "Holiday",
        ((0, CAREFUL), (70, ABSENT), (84, replace(CAREFUL, backfill_on_return=3))),
        pre=60,
    ),
    Scenario("s9", "Drops out", ((0, CAREFUL), (60, ABSENT)), pre=60),
    Scenario(
        "s10",
        "Diligent but struggling",
        ((0, Behaviour(p_log=0.95, recon_every=10, p_budget_met=0.0, p_nw=0.0)),),
        pre=60,
    ),
    Scenario(
        "s11",
        "Monthly catch-up",
        ((0, Behaviour(log_mode="monthly", p_log=0.8, recon_every=25, p_promote=0.15)),),
        pre=60,
    ),
    Scenario(
        "s12",
        "Goals only",
        (
            (
                0,
                Behaviour(
                    p_log=0.15,
                    recon_every=45,
                    alloc_p_week=0.9,
                    goal_every=90,
                    p_budget_met=0.5,
                    p_nw=0.75,
                    p_promote=0.5,
                ),
            ),
        ),
        pre=60,
    ),
    Scenario(
        "s13",
        "Very frugal (~1 purchase a week)",
        ((0, replace(CAREFUL, p_log=0.15, p_nothing=0.85)),),
        pre=60,
    ),
    Scenario("h1", "Many accounts", ((0, CAREFUL),), pre=60, n_accounts=6, holdout=True),
    Scenario(
        "h2", "Weekend logger", ((0, replace(CAREFUL, log_mode="weekend")),), pre=60, holdout=True
    ),
    Scenario(
        "h3",
        "Point farmer",
        (
            (
                0,
                Behaviour(
                    p_log=0.0,
                    p_nothing=1.0,
                    recon_every=1,
                    p_accurate=1.0,
                    has_budget=False,
                    p_nw=0.0,
                ),
            ),
        ),
        pre=60,
        n_accounts=3,
        holdout=True,
    ),
)
BY_KEY = {s.key: s for s in SCENARIOS}


def _d(t: int) -> date:
    return EPOCH + timedelta(days=t)


def _iso_week(t: int) -> tuple[int, int]:
    iso = _d(t).isocalendar()
    return (iso.year, iso.week)


def _behaviour_at(sc: Scenario, t: int) -> Behaviour:
    cur = sc.phases[0][1]
    for start, b in sc.phases:
        if t >= start:
            cur = b
    return cur


def _prune(events: list[FeedEvent], cutoff: date) -> list[FeedEvent]:
    """Keep events from ``cutoff`` plus the latest earlier non-welcome one (comeback gap anchor)."""
    older = [e for e in events if e.day < cutoff and e.kind is not FeedKind.WELCOME]
    anchor = [max(older, key=lambda e: e.day)] if older else []
    return anchor + [e for e in events if e.day >= cutoff]


def simulate(sc: Scenario, seed: int) -> dict[str, list[Any]]:  # noqa: PLR0912, PLR0915 - a faithful port of the simulator day loop
    """Run one seeded user for ``sc.days`` days; return per-day ``states`` and ``health``."""
    rng = random.Random(f"{sc.key}:{seed}")  # noqa: S311 - a seeded simulation, not security
    start, end = -sc.pre, sc.days
    static: list[FeedEvent] = []
    allocs: list[se.AllocationEntry] = []
    reconciles: list[se.ReconcileEntry] = []
    checkin_rec: dict[int, int] = {}  # op day -> recorded day (earliest)
    nothing_days: set[int] = set()
    last_checked = [start] * sc.n_accounts
    next_recon = [start + rng.uniform(0, 14) for _ in range(sc.n_accounts)]
    pending_purchases: list[int] = []
    pending_due: list[int] = []
    next_due = start + 2
    goal_countdown: float | None = None
    goals_reached = 0
    week_alloc_day: dict[tuple[int, int], int] = {}
    milestones: dict[int, int] = {}
    engaged = True
    was_active = True
    period_truth: dict[tuple[int, int], tuple[bool, bool]] = {}
    healthy: dict[tuple[int, int], bool] = {}
    states: list[str] = []
    healths: list[int] = []

    def milestone(m: int, t: int) -> None:
        if m in milestones:
            return
        milestones[m] = t
        if t < 0:
            return  # retro: no points
        if m <= 10:
            static.append(se.setup_milestone_event(_d(t)))
        elif m >= 12:
            static.append(se.achievement_milestone_event(_d(t)))

    def record(op: int, rec: int) -> None:
        checkin_rec.setdefault(op, rec)

    static.append(se.welcome_event(_d(0)))
    for m, day in sc.setup.items():
        if m != 7:
            milestone(m, day)

    for t in range(start, end):
        b = _behaviour_at(sc, t)
        d = _d(t)
        if b.active and b.burst:
            engaged = rng.random() < (b.burst[0] if engaged else 1 - b.burst[1])
        active = b.active and (engaged if b.burst else True)
        purchase = rng.random() < b.p_log if b.p_log > 0 else False
        if b.has_recurring and t >= next_due:
            pending_due.append(t)
            next_due = t + 5
        if b.active and not was_active and b.backfill_on_return:
            for op in range(t - b.backfill_on_return, t):
                if rng.random() < b.p_log:
                    record(op, t)
        was_active = b.active
        if active:
            if b.log_mode == "realtime":
                if purchase:
                    record(t, t)
                elif rng.random() < b.p_nothing:
                    record(t, t)
                    nothing_days.add(t)
                    if t >= 0:
                        milestone(13, t)
            else:
                if purchase:
                    pending_purchases.append(t)
                session = (b.log_mode == "weekend" and d.weekday() >= 5 and rng.random() < 0.9) or (
                    b.log_mode == "monthly" and d.day == 2
                )
                if session:
                    for op in pending_purchases:
                        record(op, t)
                    pending_purchases = []
            if b.recon_every > 0:
                for a in range(sc.n_accounts):
                    if t >= next_recon[a]:
                        if b.log_mode == "monthly" and d.day != 2:
                            continue
                        last_checked[a] = t
                        milestone(7, t)
                        accurate = rng.random() < b.p_accurate
                        reconciles.append(se.ReconcileEntry(d, 0 if accurate else 1000, 10000))
                        next_recon[a] = t + max(1, rng.uniform(0.6, 1.4) * b.recon_every)
            pending_due = [x for x in pending_due if rng.random() >= b.p_promote]
            if b.alloc_p_week > 0:
                wk = _iso_week(t)
                if wk not in week_alloc_day and d.weekday() == 0:
                    week_alloc_day[wk] = (
                        (t + rng.randint(0, 6)) if rng.random() < b.alloc_p_week else -1
                    )
                if week_alloc_day.get(wk) == t:
                    allocs.append(se.AllocationEntry(d, 100))
                    if goal_countdown is None and b.goal_every > 0:
                        goal_countdown = rng.uniform(0.5, 1.5) * b.goal_every
            if goal_countdown is not None:
                goal_countdown -= 1
                if goal_countdown <= 0:
                    first = goals_reached == 0
                    goals_reached += 1
                    static.append(se.goal_reached_event(d, first=first))
                    if first:
                        milestones.setdefault(11, t)
                    goal_countdown = (
                        rng.uniform(0.5, 1.5) * b.goal_every if b.goal_every > 0 else None
                    )
        elif not b.active and purchase and b.log_mode != "realtime":
            pending_purchases.append(t)

        mkey = (d.year, d.month)
        if mkey not in period_truth:
            period_truth[mkey] = (rng.random() < b.p_budget_met, rng.random() < b.p_nw)

        # ---- derive the feed from the facts at day t, through the real builders ----
        cutoff_day = _d(t - _KEEP_DAYS)
        cutoff = cutoff_day - timedelta(days=cutoff_day.weekday())  # whole ISO weeks
        look_back = cutoff - timedelta(days=14)
        recorded = [op for op, rec in checkin_rec.items() if rec <= t]
        checkin_days = frozenset(_d(op) for op in recorded)  # coverage counts every recorded day
        real_days = [_d(op) for op in recorded if op not in nothing_days]
        built: list[FeedEvent] = []
        built += se.saving_week_events(a for a in allocs if a.day >= cutoff)
        built += se.reconcile_events(r for r in reconciles if r.day >= cutoff)
        built += se.checkin_events(
            (x for x in real_days if x >= look_back),
            (_d(n) for n in nothing_days if _d(n) >= look_back),
        )
        pend = d.replace(day=1) - timedelta(days=1)
        for _ in range(2):
            pstart = pend.replace(day=1)
            pe = (pend - EPOCH).days
            if pe < start:
                break
            met_true, nw_true = period_truth.get((pend.year, pend.month), (False, False))
            bb = _behaviour_at(sc, pe)
            if bb.has_budget and (sc.budget_from is None or sc.budget_from <= pe) and met_true:
                ev = se.within_budget_event(
                    [se.CategoryCap(1000, 1000, 900)], 900, checkin_days, pstart, pend
                )
                if ev is not None:
                    built.append(ev)
                    if pe < 0:
                        milestones.setdefault(12, pe)
                    elif 12 not in milestones:
                        milestone(12, pe + 1)
            if nw_true:
                nw = se.networth_growth_event(100, 101, checkin_days, pstart, pend)
                if nw is not None:
                    built.append(nw)
            pend = pstart - timedelta(days=1)
        events = static + built

        if d.weekday() == 6:
            wk = _iso_week(t)
            healthy[wk] = se.healthy_week(e for e in events if e.day.isocalendar()[:2] == wk)
            run = 0
            for k in sorted(healthy)[-4:]:
                run = run + 1 if healthy[k] else 0
            if run >= 4 and len(healthy) >= 4:
                milestone(14, t)
                events = static + built

        if t >= 0:
            signals = StateSignals(
                accounts_in_sync=sc.n_accounts > 0 and all(t - lc <= 30 for lc in last_checked),
                nothing_overdue=not any(x < t - 3 for x in pending_due),
            )
            view = starter_view(_prune(events, cutoff), signals, d)
            states.append(view.state.value)
            healths.append(view.health)
    return {"states": states, "health": healths}


# ---------- metrics ----------
def frac(
    states: list[str], pred: Callable[[str], bool], lo: int = 0, hi: int | None = None
) -> float:
    xs = states[lo:hi]
    return sum(1 for s in xs if pred(s)) / max(1, len(xs))


def at_least(name: str) -> Callable[[str], bool]:
    return lambda s: RANK[s] >= RANK[name]


def below(name: str) -> Callable[[str], bool]:
    return lambda s: RANK[s] < RANK[name]


def eq(name: str) -> Callable[[str], bool]:
    return lambda s: s == name


def bounces_per_30d(states: list[str], within: int = 3) -> float:
    """A->B->A returns within ``within`` days, per 30 days."""
    n = 0
    for i in range(1, len(states)):
        if states[i] != states[i - 1]:
            a = states[i - 1]
            if any(states[j] == a for j in range(i + 1, min(len(states), i + within + 1))):
                n += 1
    return n / (len(states) / 30)


def first_day(states: list[str], pred: Callable[[str], bool], lo: int = 0) -> int | None:
    return next((i for i in range(lo, len(states)) if pred(states[i])), None)


def mean_band(states: list[str], lo: int = 0, hi: int | None = None) -> float:
    xs = states[lo:hi]
    return sum(RANK[s] for s in xs) / max(1, len(xs))


@dataclass(frozen=True)
class Check:
    label: str
    metric: Callable[[list[str]], float] | None  # None = compare mean band against ``ref``
    lo: float
    hi: float
    agg: str  # med | p90 | p10 | cmp | cmpsigned
    ref: str | None = None


def _c(label: str, metric: Callable[[list[str]], float], lo: float, hi: float, agg: str) -> Check:
    return Check(label, metric, lo, hi, agg)


def _cmp(label: str, hi: float, lo: float = 0, *, signed: bool = False) -> Check:
    return Check(label, None, lo, hi, "cmpsigned" if signed else "cmp", "s2")


def _s9_stop(s: list[str]) -> float:
    return (first_day(s, below("bubbly"), 60) or 999) - 60


CHECKS: dict[str, list[Check]] = {
    "s1": [
        _c("at least bubbly after m1", lambda s: frac(s, at_least("bubbly"), M1), 0.97, 1, "p10"),
        _c("rising+ share", lambda s: frac(s, at_least("rising"), M1), 0.40, 0.70, "med"),
        _c("overflowing share", lambda s: frac(s, eq("overflowing")), 0, 0.0, "p90"),
    ],
    "s2": [
        _c("rising share", lambda s: frac(s, eq("rising"), M1), 0.60, 0.80, "med"),
        _c("overflowing share", lambda s: frac(s, eq("overflowing"), M1), 0.10, 0.30, "med"),
        _c("below bubbly after m1", lambda s: frac(s, below("bubbly"), M1), 0, 0.02, "p90"),
    ],
    "s3": [
        _c("overflowing share", lambda s: frac(s, eq("overflowing"), M1), 0.60, 1, "med"),
        _c("below rising after m1", lambda s: frac(s, below("rising"), M1), 0, 0.02, "p90"),
    ],
    "s4": [
        _c("rising+ weeks 1-2", lambda s: frac(s, at_least("rising"), 0, 14), 0.9, 1, "med"),
        _c("sleepy weeks 3-4", lambda s: frac(s, below("bubbly"), 14, 28), 0, 0.0, "p90"),
        _c("rising+ month 2+", lambda s: frac(s, at_least("rising"), 30), 0.7, 1, "med"),
    ],
    "s5": [
        _c("bubbly share", lambda s: frac(s, eq("bubbly"), M1), 0.45, 1, "med"),
        _c("dormant share", lambda s: frac(s, eq("dormant")), 0, 0.05, "med"),
    ],
    "s6": [
        _cmp("mean band vs s2 (abs diff)", 1.0),
        _c("rising+ share", lambda s: frac(s, at_least("rising"), M1), 0.6, 1, "med"),
    ],
    "s7": [
        _c(
            "overflowing days, first 14",
            lambda s: float(sum(1 for x in s[:14] if x == "overflowing")),
            0,
            3,
            "med",
        ),
        _c("at least bubbly day 0", lambda s: float(RANK[s[0]] >= RANK["bubbly"]), 1, 1, "p10"),
        _c("rising share days 21-60", lambda s: frac(s, eq("rising"), 21, 60), 0.5, 1, "med"),
    ],
    "s8": [
        _c("below sleepy wk1 away", lambda s: frac(s, below("sleepy"), 70, 77), 0, 0, "p90"),
        _c("dormant before day 13 away", lambda s: frac(s, eq("dormant"), 70, 82), 0, 0, "p90"),
        _c(
            "at least bubbly 1d after return",
            lambda s: float(RANK[s[85]] >= RANK["bubbly"]),
            1,
            1,
            "p10",
        ),
        _c(
            "rising+ in week after return",
            lambda s: float(any(RANK[x] >= RANK["rising"] for x in s[84:91])),
            1,
            1,
            "p10",
        ),
    ],
    "s9": [
        _c("days to sleepy after stop", _s9_stop, 7, 24, "med"),
        _c("dormant at day 60+20", lambda s: float(s[80] == "dormant"), 1, 1, "p10"),
        _c(
            "non-dormant share days 90+",
            lambda s: frac(s, lambda x: x != "dormant", 90),
            0,
            0.05,
            "p90",
        ),
    ],
    "s10": [
        _c("below bubbly after m1", lambda s: frac(s, below("bubbly"), M1), 0, 0.02, "p90"),
        _c("mean band (2=bubbly,3=rising)", lambda s: mean_band(s, M1), 2.0, 3.3, "med"),
        _c("overflowing share", lambda s: frac(s, eq("overflowing")), 0, 0.0, "p90"),
    ],
    "s11": [
        _c("rising+ share", lambda s: frac(s, at_least("rising"), M1), 0, 0.25, "med"),
        _c(
            "bubbly- share",
            lambda s: frac(s, lambda x: RANK[x] <= RANK["bubbly"], M1),
            0.7,
            1,
            "med",
        ),
    ],
    "s12": [
        _c("mean band", lambda s: mean_band(s, M1), 2.0, 3.3, "med"),
        _c("overflowing share", lambda s: frac(s, eq("overflowing"), M1), 0, 0.10, "med"),
    ],
    "s13": [
        _cmp("mean band vs s2 (abs diff)", 1.0),
        _c("rising+ share", lambda s: frac(s, at_least("rising"), M1), 0.6, 1, "med"),
    ],
    "h1": [
        _cmp("mean band vs s2 (abs diff)", 0.5),
        _c("overflowing share", lambda s: frac(s, eq("overflowing"), M1), 0, 0.35, "med"),
    ],
    "h2": [_cmp("mean band vs s2 (s2 - h2)", 1.0, lo=-0.3, signed=True)],
    "h3": [
        _c("overflowing share", lambda s: frac(s, eq("overflowing")), 0, 0.0, "p90"),
        _c("rising+ share", lambda s: frac(s, at_least("rising"), M1), 0, 0.10, "med"),
    ],
}
BOUNCES = _c("bounces (A-B-A within 3d) per 30d", bounces_per_30d, 0, 1, "p90")
