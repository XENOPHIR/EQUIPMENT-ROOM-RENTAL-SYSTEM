"""UNIT TESTS - RESERVATION LIFECYCLE AND INTERVAL LOGIC.

TECHNIQUES: STATE TRANSITION TESTING (ALL VALID + ALL INVALID PAIRS), BOUNDARY VALUES.
"""

import itertools

import pytest

from errs.domain import IllegalTransition, ReservationLifecycle
from errs.domain import ReservationStatus as S

from helpers import at, make_reservation

VALID = {  # T3 - T12 OF THE DESIGN, SECTION 3
    (S.PENDING, S.APPROVED), (S.PENDING, S.REJECTED), (S.PENDING, S.EXPIRED), (S.PENDING, S.CANCELLED),
    (S.APPROVED, S.CHECKED_OUT), (S.APPROVED, S.NO_SHOW), (S.APPROVED, S.CANCELLED),
    (S.CHECKED_OUT, S.OVERDUE), (S.CHECKED_OUT, S.RETURNED),
    (S.OVERDUE, S.RETURNED),
}
INVALID = [pair for pair in itertools.product(S, S) if pair not in VALID]


@pytest.mark.parametrize(("old", "new"), sorted(VALID))
def test_ut01_every_transition_of_the_table_is_allowed(old, new):
    assert ReservationLifecycle.allowed(old, new)
    ReservationLifecycle.check(old, new)


@pytest.mark.parametrize(("old", "new"), INVALID)
def test_ut02_every_other_pair_is_refused(old, new):
    assert not ReservationLifecycle.allowed(old, new)
    with pytest.raises(IllegalTransition):
        ReservationLifecycle.check(old, new)


def test_ut03_terminal_states_have_no_way_out():
    terminal = {S.REJECTED, S.CANCELLED, S.EXPIRED, S.NO_SHOW, S.RETURNED}
    for status in terminal:
        assert ReservationLifecycle.TRANSITIONS[status] == frozenset()
    assert len(VALID) + len(INVALID) == 81


def test_ut04_move_to_keeps_the_old_status_when_refused():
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
def test_ut05_overlap_uses_half_open_intervals(start, end, expected):
    # SPEC 4.1: [START, END), RESERVATIONS THAT ONLY TOUCH DO NOT OVERLAP
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00")
    assert r.overlaps(at(start), at(end)) is expected


@pytest.mark.parametrize(("returned", "late"), [
    ("2026-12-07 11:50", False),   # AC-28.1 BEFORE THE END
    ("2026-12-07 12:00", False),   # EXACTLY AT THE END IS NOT LATE
    ("2026-12-07 12:01", True),    # ONE MINUTE AFTER
])
def test_ut06_late_return_boundary(returned, late):
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.RETURNED)
    r.returned_at = at(returned)
    assert r.is_late() is late
