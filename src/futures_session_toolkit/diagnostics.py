"""Read-only checks of bar timestamps against an explicitly supplied cadence."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Iterable

from .sessions import Bar


class TimestampIssue(str, Enum):
    DUPLICATE = "duplicate"
    NON_INCREASING = "non_increasing"
    GAP = "gap"
    IRREGULAR = "irregular"


@dataclass(frozen=True)
class IntervalFinding:
    kind: TimestampIssue
    index: int
    reference_index: int
    timestamp: datetime
    reference_timestamp: datetime
    elapsed: timedelta
    potential_missing_bars: int | None = None


@dataclass(frozen=True)
class IntervalReport:
    expected_interval: timedelta
    bar_count: int
    findings: tuple[IntervalFinding, ...]


def diagnose_intervals(bars: Iterable[Bar], expected_interval: timedelta) -> IntervalReport:
    """Inspect bar starts in input order, without sorting or filling any bars.

    Indices are zero-based and timestamps are normalized to UTC. Duplicate
    findings refer to the first occurrence; all other findings refer to the
    preceding input bar. Equal adjacent timestamps are both duplicates and
    non-increasing. Positive steps longer than the cadence are gaps; steps
    not divisible by the cadence are also irregular. Only exact-multiple
    gaps have a potential missing-bar count, assuming uninterrupted sampling.
    No exchange calendar, overall date range, or closure is inferred.
    """
    if not isinstance(expected_interval, timedelta):
        raise TypeError("expected_interval must be a timedelta")
    if expected_interval <= timedelta(0):
        raise ValueError("expected_interval must be positive")

    findings: list[IntervalFinding] = []
    seen: dict[datetime, int] = {}
    previous: datetime | None = None
    bar_count = 0
    for index, bar in enumerate(bars):
        instant = bar.timestamp.astimezone(timezone.utc)
        bar_count += 1
        if instant in seen:
            findings.append(IntervalFinding(
                TimestampIssue.DUPLICATE, index, seen[instant],
                instant, instant, timedelta(0),
            ))
        else:
            seen[instant] = index

        if previous is not None:
            elapsed = instant - previous
            if elapsed <= timedelta(0):
                findings.append(IntervalFinding(
                    TimestampIssue.NON_INCREASING, index, index - 1,
                    instant, previous, elapsed,
                ))
            else:
                intervals, remainder = divmod(elapsed, expected_interval)
                if elapsed > expected_interval:
                    findings.append(IntervalFinding(
                        TimestampIssue.GAP, index, index - 1,
                        instant, previous, elapsed,
                        intervals - 1 if not remainder else None,
                    ))
                if remainder:
                    findings.append(IntervalFinding(
                        TimestampIssue.IRREGULAR, index, index - 1,
                        instant, previous, elapsed,
                    ))
        previous = instant

    return IntervalReport(expected_interval, bar_count, tuple(findings))
