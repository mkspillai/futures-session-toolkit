"""Generic end-of-day trailing drawdown replay, not firm-specific rules."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable
from .risk import decimal
from ._decimal_math import add, sub


@dataclass(frozen=True)
class DrawdownRule:
    starting_balance: Decimal
    trailing_distance: Decimal
    lock_at: Decimal | None = None
    breach_on_touch: bool = True

    def __post_init__(self):
        start, distance = decimal(self.starting_balance), decimal(self.trailing_distance)
        lock = decimal(self.lock_at) if self.lock_at is not None else None
        if start <= 0 or distance <= 0:
            raise ValueError("starting_balance and trailing_distance must be positive")
        if lock is not None and lock < sub(start, distance):
            raise ValueError("lock_at cannot be below the initial floor")
        if type(self.breach_on_touch) is not bool:
            raise ValueError("breach_on_touch must be boolean")
        object.__setattr__(self, "starting_balance", start)
        object.__setattr__(self, "trailing_distance", distance)
        object.__setattr__(self, "lock_at", lock)


@dataclass(frozen=True)
class ReplayRow:
    day: date
    net_pnl: Decimal
    balance: Decimal
    floor_before: Decimal
    floor_after: Decimal
    cushion: Decimal
    breached: bool


def replay_eod(rule: DrawdownRule, daily_pnl: Iterable[tuple[date, object]]) -> list[ReplayRow]:
    """Replay net realized daily P&L, stopping at the first closing breach.

    Compare each close to the prior floor, then update the high-water mark.
    This does NOT model intraday losses, intraday liquidation, fees not already
    included in P&L, payouts, consistency rules, or exchange calendars.
    """
    balance = peak = rule.starting_balance
    floor = sub(balance, rule.trailing_distance)
    previous = None
    result = []
    for day, raw_pnl in daily_pnl:
        if type(day) is not date or (previous is not None and day <= previous):
            raise ValueError("days must be unique and strictly increasing")
        previous = day
        pnl = decimal(raw_pnl)
        balance = add(balance, pnl)
        breached = balance <= floor if rule.breach_on_touch else balance < floor
        before = floor
        if not breached:
            peak = max(peak, balance)
            candidate = sub(peak, rule.trailing_distance)
            if rule.lock_at is not None:
                candidate = min(candidate, rule.lock_at)
            floor = max(floor, candidate)
        result.append(ReplayRow(day, pnl, balance, before, floor, sub(balance, floor), breached))
        if breached:
            break
    return result
