from datetime import datetime, timedelta, timezone
import unittest
from zoneinfo import ZoneInfo

from futures_session_toolkit import Bar, TimestampIssue, diagnose_intervals


START = datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc)
MINUTE = timedelta(minutes=1)


def bar(timestamp):
    return Bar(timestamp, 100, 100, 100, 100, 1)


def bars_at(*seconds):
    return [bar(START + timedelta(seconds=offset)) for offset in seconds]


class IntervalDiagnosticsTests(unittest.TestCase):
    def test_regular_empty_and_single(self):
        for data in ([], bars_at(0), bars_at(0, 60, 120)):
            with self.subTest(data=data):
                report = diagnose_intervals(iter(data), MINUTE)
                self.assertEqual(report.bar_count, len(data))
                self.assertEqual(report.expected_interval, MINUTE)
                self.assertEqual(report.findings, ())

    def test_missing_and_irregular_synthetic_intervals(self):
        data = bars_at(0, 60, 240, 270, 360)
        original = data[:]
        gap, short, long_gap, long_irregular = diagnose_intervals(data, MINUTE).findings
        self.assertEqual(data, original)
        self.assertEqual((gap.kind, gap.reference_index, gap.index),
                         (TimestampIssue.GAP, 1, 2))
        self.assertEqual(gap.elapsed, timedelta(minutes=3))
        self.assertEqual(gap.potential_missing_bars, 2)
        self.assertEqual((short.kind, short.elapsed),
                         (TimestampIssue.IRREGULAR, timedelta(seconds=30)))
        self.assertEqual((long_gap.kind, long_irregular.kind),
                         (TimestampIssue.GAP, TimestampIssue.IRREGULAR))
        self.assertIsNone(long_gap.potential_missing_bars)
        self.assertEqual(long_irregular.elapsed, timedelta(seconds=90))

    def test_adjacent_and_nonadjacent_duplicates_and_reverse_order(self):
        findings = diagnose_intervals(bars_at(0, 0, 60, 0), MINUTE).findings
        self.assertEqual([f.kind for f in findings], [
            TimestampIssue.DUPLICATE, TimestampIssue.NON_INCREASING,
            TimestampIssue.DUPLICATE, TimestampIssue.NON_INCREASING,
        ])
        self.assertEqual((findings[2].reference_index, findings[2].index), (0, 3))
        self.assertEqual(findings[2].elapsed, timedelta(0))
        self.assertEqual((findings[3].reference_index, findings[3].elapsed), (2, -MINUTE))

    def test_equivalent_offsets_are_duplicate_instants(self):
        other = START.astimezone(timezone(timedelta(hours=5, minutes=30)))
        duplicate, order = diagnose_intervals([bar(START), bar(other)], MINUTE).findings
        self.assertEqual(duplicate.kind, TimestampIssue.DUPLICATE)
        self.assertEqual(order.kind, TimestampIssue.NON_INCREASING)
        self.assertIs(duplicate.timestamp.tzinfo, timezone.utc)
        self.assertEqual(duplicate.timestamp, duplicate.reference_timestamp)

    def test_fall_back_fold_is_not_a_duplicate(self):
        et = ZoneInfo("America/New_York")
        first = datetime(2026, 11, 1, 1, 15, tzinfo=et, fold=0)
        second = first.replace(fold=1)
        hourly = timedelta(hours=1)
        self.assertEqual(diagnose_intervals([bar(first), bar(second)], hourly).findings, ())
        reverse, = diagnose_intervals([bar(second), bar(first)], hourly).findings
        self.assertEqual((reverse.kind, reverse.elapsed), (TimestampIssue.NON_INCREASING, -hourly))

    def test_spring_forward_comparison(self):
        et = ZoneInfo("America/New_York")
        before = datetime(2026, 3, 8, 1, 59, tzinfo=et)
        after = datetime(2026, 3, 8, 3, 0, tzinfo=et)
        self.assertEqual(diagnose_intervals([bar(before), bar(after)], MINUTE).findings, ())

    def test_market_closure_is_only_a_potential_gap(self):
        friday = datetime(2026, 12, 18, 20, 59, tzinfo=timezone.utc)
        sunday = datetime(2026, 12, 20, 23, 0, tzinfo=timezone.utc)
        gap, = diagnose_intervals([bar(friday), bar(sunday)], MINUTE).findings
        self.assertEqual(gap.kind, TimestampIssue.GAP)
        self.assertEqual(gap.potential_missing_bars, 3000)

    def test_exact_microsecond_arithmetic(self):
        cadence = timedelta(microseconds=3)
        one = bar(START)
        two = bar(START + timedelta(microseconds=9))
        gap, = diagnose_intervals([one, two], cadence).findings
        self.assertEqual(gap.potential_missing_bars, 2)

    def test_invalid_interval_rejected_even_with_empty_input(self):
        for invalid in (timedelta(0), -MINUTE):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                diagnose_intervals([], invalid)
        with self.assertRaises(TypeError):
            diagnose_intervals([], 60)


if __name__ == "__main__":
    unittest.main()
