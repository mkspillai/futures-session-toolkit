# Backtesting: execution contract

This release provides an offline, deterministic OHLCV backtest harness for
a single instrument and a single net position (multiple contracts allowed).
It performs simulated accounting; it cannot place real orders. All examples
use synthetic fixtures to illustrate the API, not profitable strategies.

## Start with a synthetic test

```bash
futures-session backtest examples/bars.csv --signals examples/signals.csv --tick-size 0.25 --tick-value 0.50 --start 1000 --fee 1.20 --slippage-ticks 1
```

The signal CSV contains completed-bar timestamps and instructions:

```csv
timestamp,action,contracts,stop_ticks,target_ticks
2026-12-22T07:59:00Z,long,1,16,8
```

The next bar's open, not the signal bar's close, is used for the market entry.
Use `long`, `short`, or `exit` as actions. Empty stop or target fields disable
that bracket leg. Signal times must match exactly one supplied bar's timestamp
as an instant; duplicate, naive, and unmatched timestamps are rejected.

## Python API

```python
from datetime import datetime, timezone
from futures_session_toolkit import (
    Bar, Contract, BacktestConfig, Entry, Exit, run_backtest
)

bars = [
    Bar(datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc), 100, 101, 99, 100, 10),
    Bar(datetime(2026, 12, 22, 14, 31, tzinfo=timezone.utc), 101, 102, 100, 102, 12),
    Bar(datetime(2026, 12, 22, 14, 32, tzinfo=timezone.utc), 103, 104, 102, 103, 11),
]

def synthetic_strategy(ctx):
    # Demonstration of the instruction protocol, not a trading strategy.
    if ctx.bar_index == 0:
        return Entry("long", contracts=1)
    if ctx.bar_index == 1 and ctx.position:
        return Exit()
    return None

config = BacktestConfig(Contract("0.25", "0.50"), starting_balance="1000")
result = run_backtest(bars, synthetic_strategy, config)
print(result.trades)
print(result.stats)
```

A stateful strategy may maintain its own bounded indicator history. Do not
precompute future-dependent labels or inspect later bars in the callback.
The engine exposes only the current completed bar, but cannot prevent a
user-written callback from referencing external future data.

## Order and fill chronology

1. At each bar open, execute the previous completed bar's market instruction.
2. Bracket prices are offsets from the simulated entry fill (whole ticks).
3. Evaluate attached bracket orders using the current bar's OHLC range.
4. Mark open positions using the current close and call the strategy.
5. At end of data, discard unfilled instructions. By default, close any open
   position at the last supplied close with market slippage; this is a special
   end-of-test convention rather than a strategy signal.

No pyramiding, partial exits, or immediate reversals: an entry while already
in a position or exit while flat is ignored and counted in results.

| Order | Fill convention |
| --- | --- |
| Market entry/exit | Next supplied bar's open plus adverse slippage |
| Stop reached intrabar | Stop price plus adverse slippage |
| Opening gap through stop | Opening price plus adverse slippage |
| Target limit reached | Target price without assumed price improvement |
| Both stop and target reached within same bar | Stop-first by default; configurable target-first sensitivity |
| Already beyond a protective order at open | Opening gap takes priority over later extremes |
| Queued market exit at open | Processed before evaluating brackets |

OHLC does not reveal the actual sequence of intrabar prices. Comparing
stop-first and target-first outcomes is an ambiguity sensitivity check,
not a probability model. Simulated prices with slippage can fall outside
the observed OHLC range; real liquidity and fills may differ.

The engine does not model exchange sessions or holidays automatically,
contract roll, order book, quote priority, intrabar mark-to-market,
partial fills, margin calls, leverage limits, portfolio risk, or broker
liquidation. All input OHLC prices must conform to the instrument tick grid.
A chronological dataset with gaps means that the next **supplied** bar
is used; check data completeness before testing a real strategy.

## Accounting

Signed price movement in ticks × contract tick value × quantity determines
gross P&L. Round-trip fees are split equally between entry and exit;
market orders and stops use the configured adverse slippage ticks. Target
limits have no added slippage. Cash subtracts entry fees immediately.
Equity = cash + unrealized gross P&L; estimated exit fees are not deducted
until exit. Cash may go below zero because no margin restriction is simulated.

The report contains all trades, timestamped cash/equity marks, realized
journal statistics and maximum peak-to-trough close-marked drawdown from
the initial balance. A realized closed-trade drawdown is a separate value.
Bar timestamps denote starts, and exit_bar_time identifies the relevant
bar, not an inferred intrabar execution time.

The `--leave-open` flag retains the final position and reports marked equity.
An unfilled final instruction is identified separately.

Neither backtests nor example outputs establish real-world investment performance.

## Numeric accuracy

The backtest command parses OHLC CSV price fields directly as Decimal values before tick alignment. Python callers should pass Decimal prices for precision-sensitive data; float inputs may already have lost information. Tick alignment and whole-tick boundaries use exact rational arithmetic, and monetary balances, fees and realized P&L use exact finite decimal operations rather than context-rounded sums. Ratios remain context-rounded. Session and HLC3 VWAP research outputs are approximate.
