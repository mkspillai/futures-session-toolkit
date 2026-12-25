from datetime import datetime, timedelta, timezone
from decimal import Decimal
import contextlib
import io
import json
import unittest
from futures_session_toolkit import (
    Bar, Contract, BacktestConfig, Side, Entry, Exit, CollisionPolicy,
    ExitReason, run_backtest,
)
from futures_session_toolkit.cli import main

D = Decimal
BASE = datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc)

def bar(i, o=100, h=100, l=100, c=100):
    return Bar(BASE + timedelta(minutes=i), o, h, l, c, 1)

def conf(**changes):
    return BacktestConfig(Contract("0.25", "0.5"), starting_balance=D(1000), **changes)

def instructions(mapping):
    return lambda ctx: mapping.get(ctx.bar_index)


class BacktestTests(unittest.TestCase):
    def test_next_open_no_lookahead(self):
        seen = []
        def strategy(ctx):
            seen.append((ctx.bar_index, ctx.position))
            return {0: Entry(Side.LONG, 2), 1: Exit()}.get(ctx.bar_index)
        result = run_backtest([bar(0),bar(1,101,103,99,102),bar(2,103,103,103,103)], strategy, conf())
        self.assertIsNone(seen[0][1])
        self.assertEqual(seen[1][1].entry_price,D(101))
        self.assertEqual(result.trades[0].entry_time, BASE+timedelta(minutes=1))
        self.assertEqual(result.trades[0].exit_price,D(103))
        self.assertEqual(result.trades[0].net_pnl,D(8))
        self.assertEqual(result.ending_cash,D(1008))

    def test_fees_and_slippage(self):
        result = run_backtest(
            [bar(0),bar(1,100,101,99,100),bar(2,102,102,102,102)],
            instructions({0:Entry("long",2),1:Exit()}),
            conf(round_trip_fee="1.20",slippage_ticks=1)
        )
        trade = result.trades[0]
        self.assertEqual((trade.entry_price,trade.exit_price),(D("100.25"),D("101.75")))
        self.assertEqual(trade.gross_pnl,D(6))
        self.assertEqual(trade.fees,D("2.40"))
        self.assertEqual(trade.net_pnl,D("3.60"))
        self.assertEqual(result.ending_cash,D("1003.60"))

    def test_short_pnl(self):
        result = run_backtest([bar(0),bar(1,102,103,100,101),bar(2,99,99,99,99)],
                              instructions({0:Entry("short"),1:Exit()}),conf())
        self.assertEqual(result.trades[0].net_pnl,D(6))

    def test_stop_first_collision(self):
        result = run_backtest([bar(0),bar(1,100,102,98,100)],
                              instructions({0:Entry("long",stop_ticks=4,target_ticks=4)}),conf())
        self.assertEqual(result.trades[0].reason,ExitReason.STOP)
        self.assertEqual(result.trades[0].exit_price,D(99))

    def test_target_first_collision_sensitivity(self):
        result = run_backtest([bar(0),bar(1,100,102,98,100)],
                              instructions({0:Entry("long",stop_ticks=4,target_ticks=4)}),
                              conf(collision_policy=CollisionPolicy.TARGET_FIRST))
        self.assertEqual(result.trades[0].reason,ExitReason.TARGET)
        self.assertEqual(result.trades[0].exit_price,D(101))

    def test_short_collision(self):
        result = run_backtest([bar(0),bar(1,100,102,98,100)],
                              instructions({0:Entry("short",stop_ticks=4,target_ticks=4)}),conf())
        self.assertEqual(result.trades[0].exit_price,D(101))

    def test_long_gap_stop_fill(self):
        result = run_backtest([bar(0),bar(1,100,100,100,100),bar(2,97,99,96,98)],
                              instructions({0:Entry("long",stop_ticks=4)}),conf(slippage_ticks=1))
        self.assertEqual(result.trades[0].reason,ExitReason.STOP)
        self.assertEqual(result.trades[0].exit_price,D("96.75"))

    def test_short_gap_stop_fill(self):
        result = run_backtest([bar(0),bar(1,100,100,100,100),bar(2,103,104,102,103)],
                              instructions({0:Entry("short",stop_ticks=4)}),conf(slippage_ticks=1))
        self.assertEqual(result.trades[0].exit_price,D("103.25"))

    def test_gap_target_conservative(self):
        result = run_backtest([bar(0),bar(1),bar(2,104,105,103,104)],
                              instructions({0:Entry("long",target_ticks=4)}),conf())
        self.assertEqual(result.trades[0].exit_price,D(101))

    def test_gap_target_prior_to_intrabar_stop(self):
        result = run_backtest([bar(0),bar(1),bar(2,102,103,98,99)],
                              instructions({0:Entry("long",stop_ticks=4,target_ticks=4)}),conf())
        self.assertEqual(result.trades[0].reason,ExitReason.TARGET)

    def test_open_position_and_unrealized_equity(self):
        result = run_backtest([bar(0),bar(1,100,102,100,102)],
                              instructions({0:Entry("long")}),conf(liquidate_at_end=False,round_trip_fee="2"))
        self.assertIsNotNone(result.open_position)
        self.assertEqual(result.ending_cash,D(999))
        self.assertEqual(result.ending_equity,D(1003))
        self.assertEqual(result.stats.trades,0)

    def test_force_liquidate_at_end(self):
        result = run_backtest([bar(0),bar(1,100,102,100,102)],
                              instructions({0:Entry("long")}),conf(round_trip_fee="2"))
        self.assertEqual(result.trades[0].reason,ExitReason.END_OF_DATA)
        self.assertEqual(result.ending_cash,D(1002))
        self.assertEqual(result.ending_equity,D(1002))

    def test_final_signal_never_filled(self):
        result = run_backtest([bar(0)],instructions({0:Entry("long")}),conf())
        self.assertTrue(result.unfilled_final_instruction)
        self.assertEqual(result.stats.trades,0)

    def test_invalid_transition_ignored(self):
        result = run_backtest([bar(0),bar(1),bar(2),bar(3)],
                              instructions({0:Exit(),1:Entry("long"),2:Entry("short")}),conf())
        self.assertEqual(result.ignored_instructions,2)
        self.assertEqual(result.stats.trades,1)

    def test_zero_bar_result(self):
        result = run_backtest([],instructions({}),conf())
        self.assertEqual(result.ending_equity,D(1000))
        self.assertEqual(result.max_marked_drawdown,D(0))
        self.assertFalse(result.unfilled_final_instruction)

    def test_marked_drawdown(self):
        result = run_backtest([bar(0),bar(1,100,102,100,102),bar(2,102,102,99,99),bar(3,100,100,100,100)],
                              instructions({0:Entry("long")}),conf())
        self.assertEqual(result.max_marked_drawdown,D(6))
        self.assertEqual(result.stats.max_peak_to_trough_drawdown,D(0))

    def test_invalid_prices_and_configs(self):
        with self.assertRaises(ValueError):
            run_backtest([bar(0,100.1,100.1,100.1,100.1)],instructions({}),conf())
        with self.assertRaises(ValueError):
            run_backtest([bar(1),bar(0)],instructions({}),conf())
        with self.assertRaises(ValueError):
            conf(round_trip_fee=-1)
        with self.assertRaises(ValueError):
            Entry("long",0)
        with self.assertRaises(ValueError):
            Entry("long",target_ticks=-1)
        with self.assertRaises(TypeError):
            run_backtest([bar(0)],lambda ctx: "buy",conf())

    def test_cli_signals(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["backtest","examples/bars.csv","--signals","examples/signals.csv",
                  "--tick-size","0.25","--tick-value","0.50","--start","1000"])
        result = json.loads(out.getvalue())
        self.assertEqual(result["stats"]["trades"],1)
        self.assertEqual(result["trades"][0]["reason"],"target")
        self.assertEqual(len(result["equity_curve"]),6)


if __name__ == "__main__":
    unittest.main()
