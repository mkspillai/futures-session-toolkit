"""Generic realized P&L statistics using exact Decimal arithmetic."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable
from .risk import decimal
from ._decimal_math import add, sub


@dataclass(frozen=True)
class JournalStats:
    trades: int
    wins: int
    losses: int
    breakeven: int
    net_pnl: Decimal
    gross_profit: Decimal
    gross_loss: Decimal
    win_rate: Decimal | None
    profit_factor: Decimal | None
    expectancy: Decimal | None
    max_peak_to_trough_drawdown: Decimal


def summarize_pnl(pnl: Iterable[object]) -> JournalStats:
    """Metrics from chronological net realized trade P&L, not mark-to-market."""
    values = [decimal(value) for value in pnl]
    gross_profit = gross_loss = Decimal(0)
    for value in values:
        if value > 0:
            gross_profit = add(gross_profit, value)
        elif value < 0:
            gross_loss = sub(gross_loss, value)
    wins = sum(x > 0 for x in values)
    losses = sum(x < 0 for x in values)
    count = len(values)
    equity = peak = max_drawdown = Decimal(0)
    for value in values:
        equity = add(equity, value)
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, sub(peak, equity))
    return JournalStats(
        count, wins, losses, count - wins - losses, equity, gross_profit, gross_loss,
        Decimal(wins) / count if count else None,
        gross_profit / gross_loss if gross_loss else None,
        equity / count if count else None,
        max_drawdown,
    )
