# Futures Session Toolkit

Small, dependency-free Python building blocks for reproducible futures market-data research and backtesting.

Futures analysis often requires combining a timezone-aware session model, bar-based VWAP,
contract arithmetic, realized equity statistics, and explicit fill assumptions. This toolkit brings those components
together in an inspectable, testable package that runs locally without a commercial data
feed, brokerage login, or paid service. It does not contain a trading signal, proprietary
strategy, or order-execution integration.

**Status:** early alpha (0.2.0). The included example data are synthetic. This project has
not yet established external adoption, production readiness, or third-party validation.

## Open Trading Diary

A free, local-first trading journal companion for personal, funded and evaluation accounts. [Open the web diary](https://mkspillai.github.io/futures-session-toolkit/) or [read the setup and offline instructions](apps/trading-diary/README.md). The early alpha supports manual and standard CSV closed-trade import, performance analytics (including streaks, payoff and side breakdowns), journal notes and configurable realized drawdown estimates. Direct broker connections are planned, not yet implemented.

## Install from source

Python 3.10+; no runtime package dependencies. Systems without the IANA timezone database
may need to install the standard `tzdata` Python package separately.

```sh
python -m pip install .
python -m unittest discover -s tests -v
```

## Features

| Module | Functionality |
| --- | --- |
| Sessions | ET trading-day rollover, session classification, OHLCV summaries |
| Data quality | Read-only UTC timestamp diagnostics for duplicates, order, gaps and cadence |
| VWAP | Cumulative HLC3 × volume estimates, optional session or trading-day reset |
| Risk arithmetic | User-supplied contract tick metadata, estimated transaction costs and integer sizing |
| Drawdown | Replay a configurable end-of-day trailing floor against net daily P&L |
| Journal | Realized trade count, win/loss, expectancy, profit factor and peak-to-trough drawdown |
| Backtesting | Next-bar market execution, long/short positions, brackets, transaction costs, and marked equity |
| CLI | Read CSV and emit JSON for all major workflows |

## Session conventions

These are analyst-defined half-open time windows expressed in America/New_York, with
daylight saving handled by the IANA timezone database. They are not official exchange
schedules. "Asia" and "London" are illustrative research labels, not local-market trading hours.

| Window | ET start | ET end |
| --- | ---: | ---: |
| Asia | 18:00 previous day | 03:00 |
| London | 03:00 | 07:00 |
| Premarket | 07:00 | 09:30 |
| Regular hours (RTH) | 09:30 | 16:00 |
| Postmarket | 16:00 | 17:00 |
| Maintenance | 17:00 | 18:00 |

The trading date advances at 18:00 ET, even on weekends; exchange holidays,
early closes, contract rolls, and non-trading intervals are not inferred. Users
must apply the appropriate instrument calendar independently.

## CLI examples

From your local checkout, after installation:

```sh
futures-session sessions examples/bars.csv
futures-session vwap examples/bars.csv --reset session
futures-session journal examples/trades.csv
futures-session drawdown examples/daily.csv --start 50000 --distance 1000 --lock-at 50000
futures-session risk --tick-size 0.25 --tick-value 0.50 --entry 100 --stop 98 --contracts 2 --fee 1.20 --slippage-ticks 2
futures-session backtest examples/bars.csv --signals examples/signals.csv --tick-size 0.25 --tick-value 0.50 --start 1000
```

All output is JSON. Decimal monetary values are emitted as strings to avoid
binary floating-point rounding. Backtest CSV prices are parsed directly as Decimal;
provide Decimal or decimal strings to the Python monetary APIs when precision matters.
Finite monetary sums, differences, products and integral tick counts are exact;
ratios (win rate, profit factor, expectancy) are rounded by the Decimal context.
Decimal inputs are limited to 1,000 digits and exponent magnitude 1,000.
Session/VWAP CLI research output remains approximate floating point. Undefined
statistics are emitted as null.

### CSV formats

- Bars: `timestamp,open,high,low,close,volume`. ISO 8601 timestamp with explicit offset
  (e.g. UTC Z); strictly ascending unique instants, one instrument per file.
- Daily P&L: `date,net_pnl`. ISO dates strictly ascending and unique.
- Trade P&L: `net_pnl`, chronological trade order; include costs in the supplied net values.

### Backtesting engine

The engine exposes an event-driven Python interface and a CSV-signal CLI. It uses
next-supplied-bar execution, deterministic bracket collision policies, Decimal accounting,
realized trade stats, and a close-marked equity curve.
See [execution assumptions and examples](docs/backtesting.md) before running it.

### Python API

```python
from datetime import datetime, timezone
from futures_session_toolkit import Bar, summarize, running_vwap, Contract, estimate_risk

bars = [
    Bar(datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc), 100, 104, 99, 103, 10),
    Bar(datetime(2026, 12, 22, 14, 31, tzinfo=timezone.utc), 103, 105, 102, 104, 30),
]
print(summarize(bars))
print(list(running_vwap(bars, reset="session")))

spec = Contract(tick_size="0.25", tick_value="0.50")
print(estimate_risk(spec, entry="100", stop="98", contracts=2, round_trip_fee="1.20"))
```

### Inspecting bar cadence

Call the read-only diagnostic before aggregation or backtesting if you want to
inspect malformed or irregular input rather than stop at the first ordering error.

```python
from datetime import timedelta
from futures_session_toolkit import diagnose_intervals

report = diagnose_intervals(bars, timedelta(minutes=1))
for finding in report.findings:
    print(finding.kind.value, finding.index, finding.elapsed, finding.potential_missing_bars)
```

The helper accepts any iterable of `Bar` objects and does not sort, mutate, or
fill the data. It returns immutable findings with zero-based input indices and
UTC timestamps. Duplicate timestamps are compared to their first occurrence,
including non-adjacent duplicates and equivalent timezone offsets. Adjacent
equal or reversed instants are also reported as non-increasing.

For positive adjacent steps, a gap means a duration longer than the supplied
interval; an irregular step means the duration is not a whole multiple of that
interval. A long off-cadence step is reported as both. A gap that is an exact
multiple has a potential missing-bar count (multiple minus one); otherwise
the count is unknown (`None`). Counts assume continuous sampling, **not**
confirmed missing market observations. A weekend or deliberate market closure
can produce the same finding as absent data. No exchange calendar, opening or
closing boundary, or expected range is inferred; compare findings against an
independent instrument calendar, and inspect input order before using gap counts.
Daylight-saving folds are compared by UTC instants, not local wall-clock time.

## Methodology and limitations

- OHLCV bars are attributed to their start timestamp. Use bars aligned to session
  boundaries; the toolkit does not split a bar across a boundary.
- HLC3-weighted VWAP uses (high + low + close) / 3 as a price proxy and is not
  trade-by-trade VWAP. No value is returned until cumulative volume is positive.
  Running values incorporate only the current and previous bars; a bar's values
  become known only after the bar closes. Session summaries are retrospective.
- Contract risk uses absolute stop distance rounded upward to whole ticks, plus specified
  slippage and round-trip fees per contract. Sizing is arithmetic only: stops can
  experience gaps, greater slippage, and losses can exceed estimates. Verify tick
  metadata and costs with the applicable broker or exchange.
- EOD replay compares net closing balance against the previously established floor and
  moves the floor after a non-breaching close, stopping at the first breach. An
  optional lock caps the floor. The diary uses the same closing logic for supplied
  calendar-day net totals, without the optional lock; it separately displays
  observed intraday touches and all recorded balances. The latest day is provisional.
  It does not model intraday breaches, real-time liquidation, payouts, fees not already
  in the supplied P&L, or any specific provider's evaluation rules.
- Journal drawdown uses the sequence of realized net P&L from an initial baseline of zero,
  not intratrade equity. Win rate counts all trades including breakevens in the denominator;
  profit factor is undefined with no gross losses. No performance claims are made.
- Backtests require tick-aligned OHLC data. They cannot model intrabar path, realistic
  liquidity, margin restrictions or order book dynamics. They simulate a single instrument
  and one position at a time and default to a conservative stop-first collision policy.
- No live trade execution, automatic data sourcing, recommendation, or guarantee of profits.

## Contributing

We welcome reproducible bug reports, data-format ideas, test cases, and pull requests.
Please read [CONTRIBUTING.md](CONTRIBUTING.md) before contributing.

See [ROADMAP.md](ROADMAP.md) for intended improvements and [CHANGELOG.md](CHANGELOG.md)
for released changes, and [maintainer guide](docs/maintainer.md) for release setup. Please do not share credentials, private broker data or proprietary
strategies in issues or pull requests.

## License

MIT. See [LICENSE](LICENSE).

This is research and engineering software, not investment advice.
