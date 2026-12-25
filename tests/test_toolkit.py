from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
import contextlib
import io
import json
import unittest
from futures_session_toolkit import (
    Bar, Session, classify, summarize, running_vwap, Contract,
    estimate_risk, max_contracts, DrawdownRule, replay_eod, summarize_pnl,
)
from futures_session_toolkit.cli import main

D = Decimal
ET = ZoneInfo("America/New_York")

def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def make_bar(timestamp, price=100, volume=1):
    return Bar(stamp(timestamp), price, price, price, price, volume)


class SessionTests(unittest.TestCase):
    def test_evening_rollover_and_winter(self):
        self.assertEqual(classify(stamp("2026-12-21T23:00:00Z")), (date(2026,12,22), Session.ASIA))
        self.assertEqual(classify(stamp("2026-12-22T08:00:00Z")), (date(2026,12,22), Session.LONDON))

    def test_summer_rth_start(self):
        self.assertEqual(classify(stamp("2026-07-01T13:30:00Z"))[1], Session.RTH)
        self.assertEqual(classify(stamp("2026-07-01T13:29:59Z"))[1], Session.PREMARKET)

    def test_boundaries(self):
        for hour, minute, expected in [
            (2,59,Session.ASIA), (3,0,Session.LONDON), (7,0,Session.PREMARKET),
            (9,29,Session.PREMARKET), (9,30,Session.RTH), (16,0,Session.POSTMARKET),
            (17,0,Session.MAINTENANCE), (18,0,Session.ASIA)
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(classify(datetime(2026,12,22,hour,minute,tzinfo=ET))[1],expected)

    def test_reject_naive(self):
        with self.assertRaises(ValueError):
            classify(datetime(2026,12,22))

    def test_invalid_bar(self):
        for args in [(1,0,1,1,2), (1,2,0,1,-2), (1,2,0,float("nan"),2)]:
            with self.assertRaises(ValueError):
                Bar(stamp("2026-12-22T08:00:00Z"), *args)

    def test_aggregate_ohlcv(self):
        data = [
            Bar(stamp("2026-12-22T14:30:00Z"), 100,104,99,103,10),
            Bar(stamp("2026-12-22T14:31:00Z"), 103,105,102,104,30)
        ]
        row = summarize(data)[0]
        self.assertEqual((row.open,row.high,row.low,row.close,row.volume,row.bars),(100,105,99,104,40,2))
        self.assertAlmostEqual(row.vwap, (((104+99+103)/3)*10 + ((105+102+104)/3)*30)/40)

    def test_zero_volume(self):
        bars = [make_bar("2026-12-22T14:30:00Z", 100, 0)]
        self.assertIsNone(summarize(bars)[0].vwap)
        self.assertIsNone(list(running_vwap(bars))[0][1])

    def test_vwap_resets_and_no_lookahead(self):
        data = [make_bar("2026-12-22T07:59:00Z",100,1), make_bar("2026-12-22T08:00:00Z",110,3)]
        self.assertEqual([v for _,v in running_vwap(data,"trading_day")],[100,107.5])
        self.assertEqual([v for _,v in running_vwap(data,"session")],[100,110])
        self.assertEqual([v for _,v in running_vwap(data,"none")],[100,107.5])
        later = make_bar("2026-12-22T23:00:00Z",120,2)
        self.assertEqual(list(running_vwap(data+[later]))[-1][1],120)

    def test_reject_duplicates_and_unsorted(self):
        bar = make_bar("2026-12-22T08:00:00Z")
        earlier = make_bar("2026-12-22T07:00:00Z")
        with self.assertRaises(ValueError):
            summarize([bar,bar])
        with self.assertRaises(ValueError):
            list(running_vwap([bar,earlier]))

    def test_dst_folds_are_distinct_instants(self):
        first = Bar(datetime(2026,11,1,1,15,tzinfo=ET,fold=0),1,1,1,1,1)
        second = Bar(datetime(2026,11,1,1,15,tzinfo=ET,fold=1),2,2,2,2,1)
        self.assertEqual(summarize([first,second])[0].bars,2)

    def test_empty(self):
        self.assertEqual(summarize([]),[])
        self.assertEqual(list(running_vwap([])),[])


class RiskTests(unittest.TestCase):
    def setUp(self):
        self.contract = Contract("0.25","0.50")

    def test_tick_rounding_fee_slippage(self):
        row = estimate_risk(self.contract, "100", "98.9", 3, "1.20", 2)
        self.assertEqual(row.stop_ticks,5)
        self.assertEqual(row.risk_per_contract,D("4.70"))
        self.assertEqual(row.total_risk,D("14.10"))

    def test_short_is_symmetric(self):
        self.assertEqual(estimate_risk(self.contract,100,101).total_risk,D("2.00"))

    def test_budget_floor(self):
        self.assertEqual(max_contracts(self.contract,100,98,"10.99","1",0),2)
        self.assertEqual(max_contracts(self.contract,100,98,"4.99","1",0),0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            Contract(0,1)
        with self.assertRaises(ValueError):
            estimate_risk(self.contract,100,100)
        with self.assertRaises(ValueError):
            max_contracts(self.contract,100,98,-1)
        with self.assertRaises(ValueError):
            estimate_risk(self.contract,100,98,slippage_ticks=-1)


class DrawdownTests(unittest.TestCase):
    def test_floor_lock_and_breach(self):
        days = [(date(2026,12,21),500),(date(2026,12,22),-200),
                (date(2026,12,23),1500),(date(2026,12,24),-1800),
                (date(2026,12,25),100)]
        rows = replay_eod(DrawdownRule(50000,1000,50000),days)
        self.assertEqual([r.floor_after for r in rows],[D(49500),D(49500),D(50000),D(50000)])
        self.assertTrue(rows[-1].breached)
        self.assertEqual(len(rows),4)

    def test_touch_option(self):
        days = [(date(2026,12,21),-100)]
        self.assertTrue(replay_eod(DrawdownRule(1000,100),days)[0].breached)
        self.assertFalse(replay_eod(DrawdownRule(1000,100,breach_on_touch=False),days)[0].breached)

    def test_floor_never_decreases(self):
        rows = replay_eod(DrawdownRule(1000,100), [(date(2026,12,21),50),(date(2026,12,22),-25)])
        self.assertEqual(rows[0].floor_after,D(950))
        self.assertEqual(rows[1].floor_after,D(950))

    def test_invalid_dates(self):
        with self.assertRaises(ValueError):
            replay_eod(DrawdownRule(1000,100),[(date(2026,12,21),10),(date(2026,12,21),10)])


class JournalTests(unittest.TestCase):
    def test_realized_metrics(self):
        row = summarize_pnl([100,-80,0,150,-20])
        self.assertEqual((row.trades,row.wins,row.losses,row.breakeven),(5,2,2,1))
        self.assertEqual(row.net_pnl,D(150))
        self.assertEqual(row.win_rate,D("0.4"))
        self.assertEqual(row.profit_factor,D("2.5"))
        self.assertEqual(row.expectancy,D(30))
        self.assertEqual(row.max_peak_to_trough_drawdown,D(80))

    def test_drawdown_from_initial_zero(self):
        self.assertEqual(summarize_pnl([-20,-30,10]).max_peak_to_trough_drawdown,D(50))

    def test_undefined_metrics(self):
        self.assertIsNone(summarize_pnl([]).win_rate)
        self.assertIsNone(summarize_pnl([10]).profit_factor)


class CLITests(unittest.TestCase):
    def test_sessions(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["sessions","examples/bars.csv"])
        result = json.loads(out.getvalue())
        self.assertEqual([r["session"] for r in result],["asia","london","premarket","rth"])

    def test_risk(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["risk","--tick-size","0.25","--tick-value","0.50","--entry","100","--stop","99","--budget","10"])
        result = json.loads(out.getvalue())
        self.assertEqual(result["max_contracts"],5)


if __name__ == "__main__":
    unittest.main()
