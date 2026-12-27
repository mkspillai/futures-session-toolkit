# Open Trading Diary (alpha 0.1.0)

A free, MIT-licensed, dependency-free, local-first browser journal for futures traders, personal trading accounts, and funded/evaluation accounts. It is a companion application to Futures Session Toolkit.

## Run it

Use the [hosted diary](https://mkspillai.github.io/futures-session-toolkit/) or follow these offline instructions. On an empty diary, select **Try sample data** on the overview and confirm to explore clearly labeled synthetic records. The shortcut is unavailable when accounts or records already exist; Settings still offers explicit sample/reset controls with a replacement warning. You do not need to share trading records.

1. Open the repository's [index.html](index.html) and download the raw file.
2. Open the downloaded HTML in a modern desktop browser. No installation, login, server or internet connection is required.
3. Create an account with your starting balance, or load the clearly labeled synthetic dataset from Settings.
4. Record closed trades or import a CSV, and write journal entries.
5. Export regular JSON backups. Keep backups securely.

Alternatively, from a clone run `python -m http.server 8000 --directory apps/trading-diary` and open http://localhost:8000. Browser storage is specific to the file path/origin and browser; back up before switching. Local storage is **not encrypted**, may be disabled, and is not a substitute for backups. This app makes no network requests and does not accept broker credentials. No market data or orders are transmitted.

## Current features

- Separate accounts (evaluation, funded, personal)
- Closed-trade gross/net P&L, total fees, win rate (flat trades included in denominator), profit factor, average net trade, realized peak-to-trough drawdown, cumulative P&L and setup/day grouping, average and largest winners/losers, win/loss streaks, payoff ratio, average hold duration and long/short breakdown
- Trade notes, setup labels, daily mindset, plan adherence and journal notes
- Account and date filters, edit/delete, CSV preview and duplicate detection, CSV export by account, validated JSON backup/restore
- Simple configurable profit targets and static or calendar-day end-of-day trailing drawdown estimates
- Explicit demo data and empty-state controls

All money is USD. P&L is supplied from a statement or manually; the app does not infer contract multipliers or reconstruct fills. Reporting defaults to America/New_York, customizable in Settings. Manual times use device time; CSV timestamps must have offsets. Each drawdown estimate uses realized close P&L and is not a live brokerage balance. It does not handle deposits/payouts, open equity, intraday drawdown, exchange-session rollover, trailing-floor locks or firm-specific restrictions. The last recorded day's floor and estimated next-day floor are separately shown. EOD replay aggregates net P&L by reporting-calendar day, compares the closing balance to the prior floor, advances the floor only after a non-breaching close, and freezes it at the first closing breach. The latest recorded day is provisional, even if there are no more trades recorded. Intraday threshold touches are separately flagged even when a day recovers. All recorded trades still contribute to the displayed balance; after a simulated closing breach, later balances are history only, not an active rule simulation. Static mode flags recorded touches. None of these flags asserts actual firm compliance. Filtered drawdown starts the curve at zero.

## CSV format

One row per **closed trade**, not fill. Use unique broker IDs and one account per file. Convert a native platform export to this schema if necessary. Mandatory columns: `instrument,side,quantity,entry_time,exit_time,gross_pnl`. Optional: `id,entry_price,exit_price,fees,setup,notes`. Fees are positive; gross P&L is signed and before fees. Quotes, CRLF, UTF-8 BOM and quoted multiline fields are supported.

```csv
id,instrument,side,quantity,entry_time,exit_time,entry_price,exit_price,gross_pnl,fees,setup,notes
example-001,MNQ,long,1,2026-12-21T09:35:00-05:00,2026-12-21T09:45:00-05:00,21000,21025,50.00,1.80,VWAP retest,Example only
```

Reimports skip external IDs matching that account; rows without IDs are compared by identical trade fields, so unique IDs are essential for legitimately identical trades. Invalid rows are reported in preview; no data is added until confirmation. CSV exported text cells starting with spreadsheet formula characters are neutralized; use JSON for exact backups.

## Connection roadmap

**No direct broker/prop connections are implemented in 0.1.0.** The initial import is a standard CSV schema, not a claim of native export compatibility. We welcome sanitized, representative export fixtures and contributors to build read-only connectors, after checking platform terms and validating real access.

1. NinjaTrader: test native CSV adapter and a read-only desktop execution-event capture bridge; historical import remains distinct.
2. Tradovate and ProjectX/TopstepX: investigate approved account/trade history API access, authentication, rate limits, deduplication and reconciliation.
3. Rithmic and Interactive Brokers: investigate approved read-only access and reporting formats.

Third-party API access may cost money or require subscriptions/approval. The app itself is free. Never submit passwords, access tokens, account numbers or personal trade statements to public issues. No order placement or modifications are planned.

## Development

```sh
python build.py
node --test test-core.cjs test-analytics.cjs
# Optional real-browser tests:
python -m pip install playwright
python -m playwright install chromium
python smoke-test.py
```

Source: `core.js` (pure model and CSV helpers), `analytics.js` (closed-trade averages, streaks, payoff, and side breakdowns), `app.html` (UI template), `build.py` (embeds core and analytics; generated `index.html`). The generated app has no third-party dependencies, and browser network connections are disabled via CSP. See the root MIT LICENSE.

Integer-cent aggregates are exact, including totals outside JavaScript’s safe integer range (returned as BigInt by analytics helpers). Averages, ratios and chart coordinates are approximate numeric displays; the stored JSON/CSV format is unchanged. The diary runs locally and does not track live equity or certify prop-firm compliance.

This is an early alpha, not an audited financial recordkeeping system. Use reconciled broker statements as your source of truth.

## Security checks

The standalone build embeds exact SHA-256 hashes for the three script blocks and does not allow arbitrary inline scripts or network connections. Inline styles remain allowed for layout and charts. Regenerate the HTML after changing the scripts, and run `python3 test-security.py` from the diary directory. The browser smoke test checks that unapproved scripts, event handlers and connections are blocked while normal journal operations work. See the [security policy](../../SECURITY.md) for reporting and privacy limitations.
