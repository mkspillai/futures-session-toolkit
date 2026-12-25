"""Exact arithmetic and common Python/Trading Diary regression scenarios."""
import contextlib
from datetime import date
from decimal import Decimal, localcontext
import io
import json
from pathlib import Path
import tempfile
import unittest

from futures_session_toolkit import (
    Contract, DrawdownRule, estimate_risk, max_contracts, replay_eod, summarize_pnl,
)
from futures_session_toolkit.cli import main
from futures_session_toolkit.risk import decimal

D = Decimal


class PrecisionTests(unittest.TestCase):
    def test_exact_journal_large_cancellation(self):
        row = summarize_pnl(["1e30", "0.01", "-1e30"])
        self.assertEqual(row.net_pnl, D("0.01"))
        self.assertEqual(row.gross_profit, D("1000000000000000000000000000000.01"))
        self.assertEqual(row.max_peak_to_trough_drawdown, D("1e30"))

    def test_risk_boundaries_under_small_decimal_context(self):
        with localcontext() as ctx:
            ctx.prec = 5
            c = Contract("0.1", "0.50")
            r = estimate_risk(c, "1.000000000001", "0.9", 3, "0.01")
            self.assertEqual(r.stop_ticks, 2)
            self.assertEqual(r.total_risk, D("3.03"))
            self.assertEqual(max_contracts(c, "1.0", "0.9", "0.999999999999"), 1)

    def test_drawdown_preserves_cent_and_touch(self):
        rows = replay_eod(DrawdownRule("1e30", "0.02"), [
            (date(2026, 12, 21), "0.01"),
            (date(2026, 12, 22), "-0.02"),
        ])
        self.assertEqual(rows[0].floor_after, D("999999999999999999999999999999.99"))
        self.assertTrue(rows[1].breached)
        self.assertEqual(rows[1].cushion, D(0))

    def test_malformed_and_excessive_decimal_inputs(self):
        for value in ("NaN", "Infinity", "no", "1e1001", "1e-1001", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decimal(value)
        with self.assertRaises(ValueError):
            DrawdownRule(100, 50, breach_on_touch="false")

    def test_backtest_cli_preserves_price_ticks_beyond_float_precision(self):
        with tempfile.TemporaryDirectory() as folder:
            bars = Path(folder) / "bars.csv"
            signals = Path(folder) / "signals.csv"
            times = ["2026-12-21T14:30:00Z", "2026-12-21T14:31:00Z", "2026-12-21T14:32:00Z"]
            prices = ["9007199254740992.01", "9007199254740992.02", "9007199254740992.03"]
            bars.write_text("timestamp,open,high,low,close,volume\n" + "\n".join(
                ",".join([ts, *([price] * 4), "1"]) for ts, price in zip(times, prices)
            ))
            signals.write_text("timestamp,action\n" + times[0] + ",long\n" + times[1] + ",exit\n")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main(["backtest", str(bars), "--signals", str(signals), "--tick-size", "0.01", "--tick-value", "0.50", "--fee", "0.01"])
            result = json.loads(output.getvalue())
            trade = result["trades"][0]
            self.assertEqual(trade["entry_price"], prices[1])
            self.assertEqual(trade["exit_price"], prices[2])
            self.assertEqual(D(trade["net_pnl"]), D("0.49"))
            self.assertEqual(D(result["ending_cash"]), D("50000.49"))

    def test_shared_eod_replay_fixtures(self):
        fixtures = json.loads((Path(__file__).parent / "fixtures" / "eod-replay.json").read_text())
        for f in fixtures:
            with self.subTest(fixture=f["name"]):
                totals = {}
                for t in f["trades"]:
                    totals[t["day"]] = totals.get(t["day"], 0) + t["gross"] - t["fee"]
                rows = replay_eod(DrawdownRule(D(f["start"])/100, D(f["distance"])/100),
                                  ((date.fromisoformat(day), D(net)/100) for day, net in totals.items()))
                results = [
                    dict(day=r.day.isoformat(), net=int(r.net_pnl*100), balance=int(r.balance*100),
                         before=int(r.floor_before*100), after=int(r.floor_after*100), breached=r.breached)
                    for r in rows
                ]
                self.assertEqual(results, f["daily"])


if __name__ == "__main__":
    unittest.main()
