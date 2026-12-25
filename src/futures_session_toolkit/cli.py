"""Command-line interface for research CSV data."""
import argparse
import csv
from dataclasses import asdict
from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Iterator
from .sessions import Bar, summarize, running_vwap
from .risk import Contract, estimate_risk, max_contracts, decimal
from .drawdown import DrawdownRule, replay_eod
from .journal import summarize_pnl
from .backtest import BacktestConfig, Entry, Exit, run_backtest


def _rows(path: str) -> Iterator[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        yield from csv.DictReader(source)


def _bars(path: str, *, exact_prices: bool = False) -> Iterator[Bar]:
    price = decimal if exact_prices else float
    for row in _rows(path):
        yield Bar(datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")),
                  *(price(row[key]) for key in ("open", "high", "low", "close")), float(row["volume"]))


def _signal_map(path: str):
    signals = {}
    for row in _rows(path):
        ts = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        if ts.tzinfo is None or ts.utcoffset() is None:
            raise ValueError("signal timestamps must be timezone-aware")
        ts = ts.astimezone(timezone.utc)
        if ts in signals:
            raise ValueError("signal timestamps must be unique")
        if row["action"] == "exit":
            signals[ts] = Exit()
        else:
            signals[ts] = Entry(
                row["action"], int(row.get("contracts") or 1),
                int(row["stop_ticks"]) if row.get("stop_ticks") else None,
                int(row["target_ticks"]) if row.get("target_ticks") else None,
            )
    return signals


def _emit(value):
    print(json.dumps(value, default=str, indent=2, allow_nan=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Futures session and research toolkit")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("sessions", "vwap", "journal", "drawdown"):
        sub = subs.add_parser(name)
        sub.add_argument("csv")
        if name == "vwap":
            sub.add_argument("--reset", choices=["session", "trading_day", "none"], default="trading_day")
        if name == "drawdown":
            sub.add_argument("--start", required=True)
            sub.add_argument("--distance", required=True)
            sub.add_argument("--lock-at")
            sub.add_argument("--allow-touch", action="store_true")
    backtest = subs.add_parser("backtest")
    backtest.add_argument("csv")
    backtest.add_argument("--signals", required=True)
    backtest.add_argument("--tick-size", required=True)
    backtest.add_argument("--tick-value", required=True)
    backtest.add_argument("--start", default="50000")
    backtest.add_argument("--fee", default="0", help="round-trip fee per contract")
    backtest.add_argument("--slippage-ticks", type=int, default=0)
    backtest.add_argument("--collision-policy", choices=["stop_first", "target_first"], default="stop_first")
    backtest.add_argument("--leave-open", action="store_true")
    risk = subs.add_parser("risk")
    for name in ("tick-size", "tick-value", "entry", "stop"):
        risk.add_argument(f"--{name}", required=True)
    risk.add_argument("--contracts", type=int, default=1)
    risk.add_argument("--budget")
    risk.add_argument("--fee", default="0", help="round-trip fee per contract")
    risk.add_argument("--slippage-ticks", default=0, type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "sessions":
            _emit([asdict(item) for item in summarize(_bars(args.csv))])
        elif args.command == "vwap":
            _emit([{"timestamp": ts, "vwap": value} for ts, value in running_vwap(_bars(args.csv), args.reset)])
        elif args.command == "journal":
            _emit(asdict(summarize_pnl(row["net_pnl"] for row in _rows(args.csv))))
        elif args.command == "drawdown":
            rule = DrawdownRule(args.start, args.distance, args.lock_at, not args.allow_touch)
            _emit([asdict(row) for row in replay_eod(rule, (
                (date.fromisoformat(row["date"]), row["net_pnl"]) for row in _rows(args.csv)
            ))])
        elif args.command == "backtest":
            signals = _signal_map(args.signals)
            config = BacktestConfig(
                Contract(args.tick_size, args.tick_value), args.start, args.fee,
                args.slippage_ticks, args.collision_policy, not args.leave_open,
            )
            def strategy(ctx):
                return signals.pop(ctx.bar.timestamp.astimezone(timezone.utc), None)
            result = run_backtest(_bars(args.csv, exact_prices=True), strategy, config)
            if signals:
                raise ValueError("one or more signal timestamps do not match a bar")
            _emit(asdict(result))
        elif args.command == "risk":
            contract = Contract(args.tick_size, args.tick_value)
            result = asdict(estimate_risk(contract, args.entry, args.stop, args.contracts, args.fee, args.slippage_ticks))
            if args.budget is not None:
                result["max_contracts"] = max_contracts(contract, args.entry, args.stop, args.budget, args.fee, args.slippage_ticks)
            _emit(result)
    except (ValueError, KeyError, OSError, ArithmeticError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
