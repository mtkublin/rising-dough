"""Starter tuning constants (requirements S1.1-S1.3, ADR-0128). Weights are constants, not schema.

Points are the value of an event or signal at full strength; a window is the number of days an
event fades over, counted from its date. A change here is a requirements §12.2 edit plus a
simulator rerun plus operator approval (decision GS3).
"""

from __future__ import annotations

# S1.1 feed events: (points, window in days)
SAVING_WEEK_POINTS = 10
SAVING_WEEK_WINDOW_DAYS = 14
CHECKIN_POINTS = 5
CHECKIN_WINDOW_DAYS = 7
RECONCILE_POINTS = 8
RECONCILE_WINDOW_DAYS = 30
RECONCILE_WEEKLY_CAP = 1
BUDGET_POINTS = 15
BUDGET_WINDOW_DAYS = 30
NETWORTH_POINTS = 12
NETWORTH_WINDOW_DAYS = 30
SETUP_POINTS = 10
SETUP_WINDOW_DAYS = 14
ACHIEVEMENT_POINTS = 30
ACHIEVEMENT_WINDOW_DAYS = 30
GOAL_FIRST_POINTS = 40
GOAL_LATER_POINTS = 20
GOAL_WINDOW_DAYS = 30
WELCOME_POINTS = 10
WELCOME_WINDOW_DAYS = 7

# S1.1 state signals (constant while true)
ACCOUNTS_IN_SYNC_POINTS = 8
NOTHING_OVERDUE_POINTS = 8

# S1.1 budget and net-worth events need check-in days on this share of the period
COVERAGE_SHARE_PERCENT = 50

# S1.2 states
BUBBLY_THRESHOLD = 25
RISING_THRESHOLD = 58
OVERFLOWING_THRESHOLD = 89
HYSTERESIS = 11
DORMANT_AFTER_DAYS = 14

# S1.3 comeback bonus and "nothing to log"
COMEBACK_GAP_DAYS = 7
COMEBACK_WINDOW_DAYS = 7
COMEBACK_MULTIPLIER = 1.75
NOTHING_TO_LOG_WINDOW_DAYS = 14
