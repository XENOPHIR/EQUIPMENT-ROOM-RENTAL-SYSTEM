"""UNIT TESTS - RESERVATION LIFECYCLE AND INTERVAL LOGIC.

TECHNIQUES: STATE TRANSITION TESTING (ALL VALID + ALL INVALID PAIRS), BOUNDARY VALUES.
"""

import itertools

import pytest

from errs.domain import IllegalTransition, ReservationLifecycle
from errs.domain import ReservationStatus as S

from helpers import at, make_reservation, verifies

VALID = {  # T3 - T12 OF THE DESIGN, SECTION 3
    (S.PENDING, S.APPROVED), (S.PENDING, S.REJECTED), (S.PENDING, S.EXPIRED), (S.PENDING, S.CANCELLED),
    (S.APPROVED, S.CHECKED_OUT), (S.APPROVED, S.NO_SHOW), (S.APPROVED, S.CANCELLED),
    (S.CHECKED_OUT, S.OVERDUE), (S.CHECKED_OUT, S.RETURNED),
    (S.OVERDUE, S.RETURNED),
}
INVALID = [pair for pair in itertools.product(S, S) if pair not in VALID]


@pytest.mark.parametrize(("old", "new"), sorted(VALID))
@verifies("FR-19", "FR-23", "FR-24", "FR-25", "FR-26", "FR-27", "FR-28", "FR-30", by="ST")
def test_ut01_every_transition_of_the_table_is_allowed(old, new):
    """each of the 10 transitions T3-T12 => allowed, check() raises nothing"""
    assert ReservationLifecycle.allowed(old, new)
    ReservationLifecycle.check(old, new)


@pytest.mark.parametrize(("old", "new"), INVALID)
@verifies("FR-19", "FR-23", "FR-24", "FR-25", "FR-26", "FR-27", "FR-28", "FR-30", by="ST")
def test_ut02_every_other_pair_is_refused(old, new):
    """each of the other 71 status pairs => IllegalTransition"""
    assert not ReservationLifecycle.allowed(old, new)
    with pytest.raises(IllegalTransition):
        ReservationLifecycle.check(old, new)


@verifies("FR-19", "FR-23", "FR-24", "FR-26", "FR-28", by="ST")
def test_ut03_terminal_states_have_no_way_out():
    """REJECTED, CANCELLED, EXPIRED, NO_SHOW, RETURNED => no outgoing transition"""
    terminal = {S.REJECTED, S.CANCELLED, S.EXPIRED, S.NO_SHOW, S.RETURNED}
    for status in terminal:
        assert ReservationLifecycle.TRANSITIONS[status] == frozenset()
    assert len(VALID) + len(INVALID) == 81


@verifies("FR-23", by="ST")
def test_ut04_move_to_keeps_the_old_status_when_refused():
    """PENDING -> APPROVED, then APPROVED -> PENDING => second refused, status stays APPROVED"""
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.PENDING)
    r.move_to(S.APPROVED)
    assert r.status == S.APPROVED
    with pytest.raises(IllegalTransition):
        r.move_to(S.PENDING)
    assert r.status == S.APPROVED


@pytest.mark.parametrize(("start", "end", "expected"), [
    ("2026-12-07 08:00", "2026-12-07 10:00", False),   # ENDS EXACTLY AT START: TOUCHING
    ("2026-12-07 08:00", "2026-12-07 10:01", True),    # ONE MINUTE INSIDE
    ("2026-12-07 11:59", "2026-12-07 13:00", True),    # ONE MINUTE INSIDE AT THE END
    ("2026-12-07 12:00", "2026-12-07 13:00", False),   # STARTS EXACTLY AT END: TOUCHING
    ("2026-12-07 10:30", "2026-12-07 11:00", True),    # FULLY INSIDE
])
@verifies("FR-10", by="BVA")
def test_ut05_overlap_uses_half_open_intervals(start, end, expected):
    """10:00-12:00 vs intervals touching / 1 min inside / inside => overlap only when really sharing time"""
    # SPEC 4.1: [START, END), RESERVATIONS THAT ONLY TOUCH DO NOT OVERLAP
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00")
    assert r.overlaps(at(start), at(end)) is expected


@pytest.mark.parametrize(("returned", "late"), [
    ("2026-12-07 11:50", False),   # AC-28.1 BEFORE THE END
    ("2026-12-07 12:00", False),   # EXACTLY AT THE END IS NOT LATE
    ("2026-12-07 12:01", True),    # ONE MINUTE AFTER
])
@verifies("FR-28", by="BVA")
def test_ut06_late_return_boundary(returned, late):
    """end 12:00, returned 11:50 / 12:00 / 12:01 => not late / not late / late"""
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.RETURNED)
    r.returned_at = at(returned)
    assert r.is_late() is late
