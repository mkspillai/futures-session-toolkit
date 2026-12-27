"""Independent synthetic execution cases with hand checked values.

The contract moves in half point ticks worth two currency units each, so
one point is worth four currency units per contract. Every short entry is
signalled on the first bar and filled at the second bar open of 5000 with
one tick of adverse slippage, which gives an entry price of 4999.5. A stop
of twelve ticks therefore sits at 5005.5 and a target of twenty four ticks
sits at 4987.5. The round trip fee is 2.50 per contract.
"""

import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from futures_session_toolkit import (
    BacktestConfig,
    Bar,
    CollisionPolicy,
    Contract,
    Entry,
    Exit,
    ExitReason,
    Side,
    run_backtest,
)

START = datetime(2026, 1, 5, 14, 30, tzinfo=timezone.utc)
CONTRACT = Contract("0.50", "2.00")


def bar(minute, open_price, high, low, close):
    return Bar(
        START + timedelta(minutes=minute),
        open_price,
        high,
        low,
        close,
        "10",
    )


def bars_through(third_bar, fourth_bar=None):
    bars = [
        bar(0, "4998", "5000", "4996", "4999"),
        bar(1, "5000", "5001", "4999", "5000"),
        third_bar,
    ]
    if fourth_bar is not None:
        bars.append(fourth_bar)
    return bars


def run_case(bars, quantity=1, policy=CollisionPolicy.TARGET_FIRST, exit_index=None):
    def strategy(context):
        if context.bar_index == 0:
            return Entry(Side.SHORT, quantity)
        if context.bar_index == exit_index:
            return Exit()
        return None

    config = BacktestConfig(
        starting_balance="10000",
        stop_ticks=12,
        target_ticks=24,
        slippage_ticks=1,
        round_trip_fee="2.50",
        collision_policy=policy,
    )
    return run_backtest(bars, CONTRACT, config, strategy)


class ExecutionCasesTest(unittest.TestCase):
    def test_short_target_gap_fills_at_target_not_at_gap_open(self):
        # The third bar opens at 4980, already beyond the 4987.5 target. The
        # fill stays at the target, so the gain is twelve points. With two
        # contracts that is 12 * 4 * 2 = 96 before the 5.00 in fees.
        result = run_case(
            bars_through(bar(2, "4980", "4984", "4978", "4982")),
            quantity=2,
        )
    
        assert result.open_position is None
        assert len(result.trades) == 1
        trade = result.trades[0]
        assert trade.side is Side.SHORT
        assert trade.quantity == 2
        assert trade.entry_time == START + timedelta(minutes=1)
        assert trade.entry_price == Decimal("4999.5")
        assert trade.exit_time == START + timedelta(minutes=2)
        assert trade.exit_price == Decimal("4987.5")
        assert trade.exit_reason is ExitReason.TARGET
        assert trade.gross_pnl == Decimal("96")
        assert trade.fees == Decimal("5.00")
        assert trade.net_pnl == Decimal("91")
        assert result.realized_pnl == Decimal("91")
        assert result.final_balance == Decimal("10091")
    
    
    def test_short_bar_touching_both_levels_uses_target_first_policy(self):
        # The third bar reaches 5006 above the stop and 4987 below the target
        # while opening between them, so the order inside the bar is unknown.
        # Target first gives a twelve point gain worth 48 before 2.50 in fees.
        result = run_case(bars_through(bar(2, "5000", "5006", "4987", "4995")))
    
        assert result.open_position is None
        assert len(result.trades) == 1
        trade = result.trades[0]
        assert trade.entry_price == Decimal("4999.5")
        assert trade.exit_time == START + timedelta(minutes=2)
        assert trade.exit_price == Decimal("4987.5")
        assert trade.exit_reason is ExitReason.TARGET
        assert trade.gross_pnl == Decimal("48")
        assert trade.fees == Decimal("2.50")
        assert trade.net_pnl == Decimal("45.5")
        assert result.final_balance == Decimal("10045.5")
    
    
    def test_short_bar_touching_both_levels_uses_stop_first_policy(self):
        # The same bar under the opposite policy exits at the 5005.5 stop plus
        # one tick of slippage. The loss is six and a half points, which is
        # 6.5 * 4 = 26 before the 2.50 fee.
        result = run_case(
            bars_through(bar(2, "5000", "5006", "4987", "4995")),
            policy=CollisionPolicy.STOP_FIRST,
        )
    
        assert result.open_position is None
        assert len(result.trades) == 1
        trade = result.trades[0]
        assert trade.entry_price == Decimal("4999.5")
        assert trade.exit_time == START + timedelta(minutes=2)
        assert trade.exit_price == Decimal("5006")
        assert trade.exit_reason is ExitReason.STOP
        assert trade.gross_pnl == Decimal("-26")
        assert trade.fees == Decimal("2.50")
        assert trade.net_pnl == Decimal("-28.5")
        assert result.final_balance == Decimal("9971.5")
    
    
    def test_queued_short_exit_wins_over_adverse_gap_through_stop(self):
        # The strategy asks to exit on the third bar, then the fourth bar gaps
        # to 5010, beyond the 5005.5 stop. The queued exit still fills first at
        # that open plus one tick of slippage, giving 5010.5 and a signal exit.
        # The loss is eleven points on two contracts, which is 11 * 4 * 2 = 88
        # before the 5.00 in fees.
        result = run_case(
            bars_through(
                bar(2, "5001", "5003", "4999", "5002"),
                bar(3, "5010", "5012", "5008", "5011"),
            ),
            quantity=2,
            exit_index=2,
        )
    
        assert result.open_position is None
        assert len(result.trades) == 1
        trade = result.trades[0]
        assert trade.side is Side.SHORT
        assert trade.quantity == 2
        assert trade.entry_price == Decimal("4999.5")
        assert trade.exit_time == START + timedelta(minutes=3)
        assert trade.exit_price == Decimal("5010.5")
        assert trade.exit_reason is ExitReason.SIGNAL
        assert trade.gross_pnl == Decimal("-88")
        assert trade.fees == Decimal("5.00")
        assert trade.net_pnl == Decimal("-93")
        assert result.realized_pnl == Decimal("-93")
        assert result.final_balance == Decimal("9907")
