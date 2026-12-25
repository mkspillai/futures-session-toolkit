"""Dependency-free futures market-data research building blocks."""
from .sessions import Bar, Session, SessionSummary, classify, summarize, running_vwap
from .risk import Contract, RiskEstimate, estimate_risk, max_contracts
from .drawdown import DrawdownRule, ReplayRow, replay_eod
from .journal import JournalStats, summarize_pnl
from .backtest import (
    BacktestConfig, BacktestResult, Side, Entry, Exit, Position, Context, Trade,
    EquityPoint, ExitReason, CollisionPolicy, run_backtest,
)

__version__ = "0.2.0"
__all__ = [
    "Bar", "Session", "SessionSummary", "classify", "summarize", "running_vwap",
    "Contract", "RiskEstimate", "estimate_risk", "max_contracts",
    "DrawdownRule", "ReplayRow", "replay_eod", "JournalStats", "summarize_pnl",
    "BacktestConfig", "BacktestResult", "Side", "Entry", "Exit", "Position",
    "Context", "Trade", "EquityPoint", "ExitReason", "CollisionPolicy", "run_backtest",
]
