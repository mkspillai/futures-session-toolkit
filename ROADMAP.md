# Roadmap

The initial alpha prioritizes auditable primitives. The following are proposed, not shipped.

- [ ] Optional exchange-calendar integration for holidays, early closes and contract-specific windows.
- [ ] Configurable named sessions and validation for bars crossing session boundaries.
- [x] Timestamp-gap and duplicate diagnostics for imported OHLCV data (read-only Python API; CLI integration still planned).
- [ ] Trade-level VWAP and volume-at-price analytics when suitable licensed or synthetic tick data are provided.
- [ ] Streaming CSV processing and standardized output schema.
- [x] Initial event-driven research harness with explicit fill, fee, and look-ahead constraints.
- [ ] Parameter-sweep and walk-forward evaluation utilities with held-out time windows.
- [ ] Additional order types and richer execution assumptions without live trading.
- [ ] Independent user feedback on gap, collision and data-quality behavior.
- [ ] Optional intraday drawdown replay from timestamped equity observations.
- [ ] Expand fixture coverage and seek external feedback before a stable 1.0 release.

No live execution component is planned for the initial releases.
