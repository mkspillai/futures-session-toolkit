"""Timezone-aware research windows and OHLCV aggregation.

Windows are analyst-defined, not an exchange calendar. Timestamps denote bar
starts and must be timezone-aware. A bar is attributed as a whole to its start.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from math import isfinite
from decimal import Decimal
from typing import Iterable, Iterator
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


class Session(str, Enum):
    ASIA = "asia"
    LONDON = "london"
    PREMARKET = "premarket"
    RTH = "rth"
    POSTMARKET = "postmarket"
    MAINTENANCE = "maintenance"


@dataclass(frozen=True)
class Bar:
    timestamp: datetime
    open: float | Decimal
    high: float | Decimal
    low: float | Decimal
    close: float | Decimal
    volume: float

    def __post_init__(self):
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        if not all(v.is_finite() if isinstance(v, Decimal) else isfinite(v) for v in (self.open, self.high, self.low, self.close, self.volume)):
            raise ValueError("OHLCV values must be finite")
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close) or self.low > self.high:
            raise ValueError("OHLC prices are inconsistent")
        if self.volume < 0:
            raise ValueError("volume cannot be negative")


@dataclass(frozen=True)
class SessionSummary:
    trading_date: date
    session: Session
    open: float | Decimal
    high: float | Decimal
    low: float | Decimal
    close: float | Decimal
    volume: float
    bars: int
    vwap: float | None


def classify(timestamp: datetime) -> tuple[date, Session]:
    """Return the ET trading date and analyst-defined session (half-open)."""
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    local = timestamp.astimezone(ET)
    clock = local.time()
    day = local.date() + timedelta(days=int(clock >= time(18)))
    if clock >= time(18) or clock < time(3):
        return day, Session.ASIA
    if clock < time(7):
        return day, Session.LONDON
    if clock < time(9, 30):
        return day, Session.PREMARKET
    if clock < time(16):
        return day, Session.RTH
    if clock < time(17):
        return day, Session.POSTMARKET
    return day, Session.MAINTENANCE


def _ordered(bars: Iterable[Bar]) -> Iterator[Bar]:
    """Reject duplicate or out-of-order instants, including across DST folds."""
    previous = None
    for bar in bars:
        instant = bar.timestamp.astimezone(timezone.utc)
        if previous is not None and instant <= previous:
            raise ValueError("bars must be strictly increasing by timestamp")
        previous = instant
        yield bar


def _weighted_price(bar: Bar) -> float:
    # HLC3 is a bar-level approximation rather than trade-by-trade VWAP.
    return ((float(bar.high) + float(bar.low) + float(bar.close)) / 3.0) * float(bar.volume)


def running_vwap(bars: Iterable[Bar], reset: str = "trading_day") -> Iterator[tuple[datetime, float | None]]:
    """Yield each bar's cumulative HLC3-weighted VWAP with no future data.

    reset is 'session', 'trading_day', or 'none'. Zero cumulative volume
    produces None. Values are available only after the relevant bar closes.
    """
    if reset not in {"session", "trading_day", "none"}:
        raise ValueError("invalid reset")
    previous_key = None
    weighted = volume = 0.0
    for bar in _ordered(bars):
        day, session = classify(bar.timestamp)
        key = (day, session) if reset == "session" else day if reset == "trading_day" else None
        if key != previous_key:
            weighted = volume = 0.0
            previous_key = key
        weighted += _weighted_price(bar)
        volume += float(bar.volume)
        yield bar.timestamp, weighted / volume if volume else None


def summarize(bars: Iterable[Bar]) -> list[SessionSummary]:
    """Aggregate completed input bars into ET trading-date/session groups."""
    output = []
    current_key = None
    for bar in _ordered(bars):
        key = classify(bar.timestamp)
        if current_key != key:
            if current_key is not None:
                output.append(SessionSummary(*current_key, opening, high, low, closing, volume, count, weighted / volume if volume else None))
            current_key = key
            opening, high, low = bar.open, bar.high, bar.low
            volume = weighted = 0.0
            count = 0
        high = max(high, bar.high)
        low = min(low, bar.low)
        closing = bar.close
        volume += float(bar.volume)
        weighted += _weighted_price(bar)
        count += 1
    if current_key is not None:
        output.append(SessionSummary(*current_key, opening, high, low, closing, volume, count, weighted / volume if volume else None))
    return output
