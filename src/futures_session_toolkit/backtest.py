"""Deterministic single-instrument OHLCV backtester for offline research.

Strategies receive only the just-completed bar and current state. Market
instructions are executed on the next supplied bar's open. Bracket orders
are evaluated against subsequent OHLC ranges using a documented fill policy.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Callable, Iterable

from .journal import JournalStats, summarize_pnl
from .risk import Contract, decimal
from ._decimal_math import add, sub, mul, ticks_exact
from .sessions import Bar, _ordered


class Side(str, Enum):
    LONG = "long"
    SHORT = "short"

    @property
    def sign(self) -> int:
        return 1 if self == Side.LONG else -1


class CollisionPolicy(str, Enum):
    STOP_FIRST = "stop_first"
    TARGET_FIRST = "target_first"


class ExitReason(str, Enum):
    SIGNAL = "signal"
    STOP = "stop"
    TARGET = "target"
    END_OF_DATA = "end_of_data"


@dataclass(frozen=True)
class Entry:
    side: Side
    contracts: int = 1
    stop_ticks: int | None = None
    target_ticks: int | None = None

    def __post_init__(self):
        object.__setattr__(self, "side", Side(self.side))
        for name in ("contracts", "stop_ticks", "target_ticks"):
            value = getattr(self, name)
            if name != "contracts" and value is None:
                continue
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class Exit:
    """Market exit instruction, effective at the next bar's open."""


Instruction = Entry | Exit | None


@dataclass(frozen=True)
class BacktestConfig:
    contract: Contract
    starting_balance: Decimal = Decimal("50000")
    round_trip_fee: Decimal = Decimal(0)
    slippage_ticks: int = 0
    collision_policy: CollisionPolicy = CollisionPolicy.STOP_FIRST
    liquidate_at_end: bool = True

    def __post_init__(self):
        if not isinstance(self.contract, Contract):
            raise TypeError("contract must be a Contract")
        balance, fee = decimal(self.starting_balance), decimal(self.round_trip_fee)
        if balance <= 0 or fee < 0:
            raise ValueError("starting_balance must be positive; fee cannot be negative")
        if type(self.slippage_ticks) is not int or self.slippage_ticks < 0:
            raise ValueError("slippage_ticks must be a nonnegative integer")
        if type(self.liquidate_at_end) is not bool:
            raise ValueError("liquidate_at_end must be a boolean")
        object.__setattr__(self, "starting_balance", balance)
        object.__setattr__(self, "round_trip_fee", fee)
        object.__setattr__(self, "collision_policy", CollisionPolicy(self.collision_policy))


@dataclass(frozen=True)
class Position:
    side: Side
    contracts: int
    entry_time: datetime
    entry_price: Decimal
    entry_fee: Decimal
    stop_price: Decimal | None
    target_price: Decimal | None


@dataclass(frozen=True)
class Trade:
    side: Side
    contracts: int
    entry_time: datetime
    exit_bar_time: datetime
    entry_price: Decimal
    exit_price: Decimal
    reason: ExitReason
    gross_pnl: Decimal
    fees: Decimal
    net_pnl: Decimal


@dataclass(frozen=True)
class Context:
    """Data available at bar close. Timestamp labels the bar's start."""
    bar: Bar
    bar_index: int
    position: Position | None
    cash: Decimal
    equity: Decimal


@dataclass(frozen=True)
class EquityPoint:
    bar_time: datetime
    cash: Decimal
    equity: Decimal
    unrealized_gross_pnl: Decimal
    open_contracts: int


@dataclass(frozen=True)
class BacktestResult:
    trades: tuple[Trade, ...]
    equity_curve: tuple[EquityPoint, ...]
    stats: JournalStats
    ending_cash: Decimal
    ending_equity: Decimal
    max_marked_drawdown: Decimal
    open_position: Position | None
    ignored_instructions: int
    unfilled_final_instruction: bool


Strategy = Callable[[Context], Instruction]


def _prices(bar: Bar, tick: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    prices = tuple(decimal(value) for value in (bar.open, bar.high, bar.low, bar.close))
    for price in prices:
        ticks_exact(price, tick)
    return prices


def run_backtest(bars: Iterable[Bar], strategy: Strategy, config: BacktestConfig) -> BacktestResult:
    """Simulate at most one long or short position; no real orders are submitted.

    Bar timestamps are start times. Execution uses the next bar open after
    a strategy instruction. See docs/backtesting.md for exact assumptions.
    """
    tick = config.contract.tick_size
    tick_value = config.contract.tick_value
    slip = mul(tick, config.slippage_ticks)
    side_fee = mul(config.round_trip_fee, Decimal("0.5"))
    cash = config.starting_balance
    position = None
    pending: Instruction = None
    trades: list[Trade] = []
    curve: list[EquityPoint] = []
    ignored = 0
    peak = config.starting_balance
    max_drawdown = Decimal(0)
    last_bar: Bar | None = None
    last_close: Decimal | None = None

    def gross_at(price: Decimal) -> Decimal:
        if position is None:
            return Decimal(0)
        ticks = ticks_exact(sub(price, position.entry_price), tick)
        return mul(tick_value, ticks * position.contracts * position.side.sign)

    def close_position(timestamp: datetime, price: Decimal, reason: ExitReason):
        nonlocal cash, position
        assert position is not None
        gross = gross_at(price)
        exit_fee = mul(side_fee, position.contracts)
        fees = add(position.entry_fee, exit_fee)
        cash = add(cash, sub(gross, exit_fee))
        trades.append(Trade(
            position.side, position.contracts, position.entry_time, timestamp,
            position.entry_price, price, reason, gross, fees, sub(gross, fees),
        ))
        position = None

    def mark(bar: Bar, close: Decimal) -> EquityPoint:
        nonlocal peak, max_drawdown
        unrealized = gross_at(close)
        equity = add(cash, unrealized)
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, sub(peak, equity))
        return EquityPoint(bar.timestamp, cash, equity, unrealized, position.contracts if position else 0)

    for index, bar in enumerate(_ordered(bars)):
        opening, high, low, closing = _prices(bar, tick)
        last_bar, last_close = bar, closing

        # Execute market instructions before checking the new bar's brackets.
        if isinstance(pending, Exit):
            if position is not None:
                close_position(bar.timestamp, sub(opening, mul(slip, position.side.sign)), ExitReason.SIGNAL)
            else:
                ignored += 1
        elif isinstance(pending, Entry):
            if position is not None:
                ignored += 1
            else:
                sign = pending.side.sign
                fill = add(opening, mul(slip, sign))
                fee = mul(side_fee, pending.contracts)
                cash = sub(cash, fee)
                position = Position(
                    pending.side, pending.contracts, bar.timestamp, fill, fee,
                    sub(fill, mul(tick, sign * pending.stop_ticks)) if pending.stop_ticks else None,
                    add(fill, mul(tick, sign * pending.target_ticks)) if pending.target_ticks else None,
                )
        pending = None

        if position is not None:
            sign = position.side.sign
            stop, target = position.stop_price, position.target_price
            # At a gap, the open is the first known price. Target sells/buys
            # conservatively get the limit, never the improved opening price.
            gap_stop = stop is not None and (opening <= stop if sign == 1 else opening >= stop)
            gap_target = target is not None and (opening >= target if sign == 1 else opening <= target)
            if gap_stop:
                close_position(bar.timestamp, sub(opening, mul(slip, sign)), ExitReason.STOP)
            elif gap_target:
                assert target is not None
                close_position(bar.timestamp, target, ExitReason.TARGET)
            else:
                hit_stop = stop is not None and (low <= stop if sign == 1 else high >= stop)
                hit_target = target is not None and (high >= target if sign == 1 else low <= target)
                if hit_stop and (not hit_target or config.collision_policy == CollisionPolicy.STOP_FIRST):
                    assert stop is not None
                    close_position(bar.timestamp, sub(stop, mul(slip, sign)), ExitReason.STOP)
                elif hit_target:
                    assert target is not None
                    close_position(bar.timestamp, target, ExitReason.TARGET)

        point = mark(bar, closing)
        curve.append(point)
        pending = strategy(Context(bar, index, position, cash, point.equity))
        if pending is not None and not isinstance(pending, (Entry, Exit)):
            raise TypeError("strategy must return Entry, Exit, or None")
        # Invalid state transitions are ignored at the decision time rather
        # than letting an invalid instruction change a later position.
        if (position is None and isinstance(pending, Exit)) or (position is not None and isinstance(pending, Entry)):
            pending = None
            ignored += 1

    unfilled = pending is not None
    if config.liquidate_at_end and position is not None:
        assert last_bar is not None and last_close is not None
        close_position(last_bar.timestamp, sub(last_close, mul(slip, position.side.sign)), ExitReason.END_OF_DATA)
        # Replace the final mark with post-liquidation cash. Realized exit
        # costs are included; prior intrabar paths are still unknown.
        curve[-1] = mark(last_bar, last_close)
        # Recompute using only the final emitted marks.
        peak = config.starting_balance
        max_drawdown = Decimal(0)
        for point in curve:
            peak = max(peak, point.equity)
            max_drawdown = max(max_drawdown, sub(peak, point.equity))

    return BacktestResult(
        tuple(trades), tuple(curve), summarize_pnl(trade.net_pnl for trade in trades),
        cash, curve[-1].equity if curve else cash, max_drawdown, position, ignored, unfilled,
    )
