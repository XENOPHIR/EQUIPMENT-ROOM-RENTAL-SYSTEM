"""UNIT TESTS - CLOCKS (DESIGN 6.2: WHOLE MINUTES, TIME MOVES ONLY WHEN A TEST SAYS SO)."""

from datetime import timedelta

from errs.clock import FixedClock, SystemClock

from helpers import at, verifies


@verifies("FR-26", by="EP")
def test_ut07_system_clock_drops_seconds():
    """SystemClock().now() => seconds and microseconds are 0 (whole minutes, AC-26.1)"""
    now = SystemClock().now()
    assert now.second == 0 and now.microsecond == 0


def test_ut08_fixed_clock_moves_only_when_told():
    """FixedClock at 10:00, advance 31 min / 1 h, set => 10:31 / 11:31 / new time (test tool)"""
    clock = FixedClock(at("2026-12-07 10:00"))
    assert clock.now() == at("2026-12-07 10:00")
    clock.advance(minutes=31)
    assert clock.now() == at("2026-12-07 10:31")
    clock.advance(timedelta(hours=1))
    assert clock.now() == at("2026-12-07 11:31")
    clock.set(at("2026-12-08 09:00"))
    assert clock.now() == at("2026-12-08 09:00")
