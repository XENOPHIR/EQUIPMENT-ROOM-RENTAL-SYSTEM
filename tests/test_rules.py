"""UNIT TESTS - ROLE POLICIES AND THE 8 BOOKING RULES (NO DATABASE).

TECHNIQUES: BOUNDARY VALUES (EVERY LIMIT AT LIMIT AND LIMIT + 1 MIN), EQUIVALENCE CLASSES, DECISION TABLES.
"""

from datetime import timedelta

import pytest

from errs.domain import ResourceStatus, ResourceType, Role, RolePolicy, StaffPolicy, StudentPolicy
from errs.rules import (
    ActiveLimit,
    BookingContext,
    BookingRules,
    Horizon,
    LateReturnBlock,
    LeadTime,
    Length,
    MinimumRole,
    NoOverlap,
    ResourceAvailable,
    duration,
)

from helpers import at, make_reservation, make_resource, make_user, verifies

NOW = at("2026-12-01 10:00")


def ctx(start="2026-12-01 12:00", end="2026-12-01 14:00", role=Role.STUDENT, resource=None, active=0,
        blocking=(), late=None, now=NOW):
    return BookingContext(make_user("S1", role), resource or make_resource("CAM-01"), at(start), at(end), now,
                          RolePolicy.for_role(role), active, list(blocking), late)


@verifies("BR-02", "BR-05", "BR-06", "BR-08", by="EP")
def test_ut09_role_policies_hold_the_limits_of_the_rule_table():
    """StudentPolicy, StaffPolicy => 14 d / 72 h / 2 / 7 d and 30 d / 168 h / 5 / no block"""
    s, t = StudentPolicy(), StaffPolicy()
    assert (s.horizon, s.max_equipment_length, s.max_active, s.late_return_block) == \
        (timedelta(days=14), timedelta(hours=72), 2, timedelta(days=7))
    assert (t.horizon, t.max_equipment_length, t.max_active, t.late_return_block) == \
        (timedelta(days=30), timedelta(hours=168), 5, None)
    with pytest.raises(ValueError):
        RolePolicy.for_role(Role.LAB_MANAGER)        # A-06


@pytest.mark.parametrize(("needs_approval", "min_role", "role", "may_book", "approval"), [
    (True, Role.STUDENT, Role.STUDENT, True, True),
    (True, Role.STUDENT, Role.STAFF, True, False),
    (False, Role.STUDENT, Role.STUDENT, True, False),
    (False, Role.STUDENT, Role.STAFF, True, False),
    (True, Role.STAFF, Role.STUDENT, False, True),
    (False, Role.STAFF, Role.STAFF, True, False),
])
@verifies("FR-15", "FR-17", by="DT")
def test_ut10_decision_table_for_access_and_approval(needs_approval, min_role, role, may_book, approval):
    """resource flags x requester role => may book? needs approval? (AC-15.1, AC-17.1)"""
    resource = make_resource(requires_approval=needs_approval, min_role=min_role)
    policy = RolePolicy.for_role(role)
    assert policy.may_book(resource) is may_book
    assert policy.needs_approval(resource) is approval


@pytest.mark.parametrize(("minutes", "text"), [(30, "30 min"), (60, "60 min"), (240, "4 h"), (270, "4 h 30 min"),
                                               (72 * 60, "72 h")])
@verifies("FR-18", "NFR-04", by="EP")
def test_ut11_limits_are_written_like_in_the_spec(minutes, text):
    """30, 60, 240, 270, 4320 minutes => "30 min", "60 min", "4 h", "4 h 30 min", "72 h" """
    assert duration(timedelta(minutes=minutes)) == text


@pytest.mark.parametrize(("start", "ok"), [("2026-12-01 10:59", False), ("2026-12-01 11:00", True),
                                           ("2026-12-01 09:00", False)])
@verifies("FR-11", "BR-01", "NFR-04", by="BVA")
def test_ut12_lead_time_boundary(start, ok):
    """now 10:00, start 10:59 / 11:00 / 09:00 => refused BR-01 with "60 min" / accepted / refused (AC-11.1)"""
    v = LeadTime().check(ctx(start=start, end="2026-12-01 12:00"))
    assert (v is None) is ok
    if not ok:
        assert v.rule_id == "BR-01" and "60 min" in v.message and "11:00" in v.message


@pytest.mark.parametrize(("role", "start", "ok"), [
    (Role.STUDENT, "2026-12-15 10:00", True), (Role.STUDENT, "2026-12-15 10:01", False),
    (Role.STAFF, "2026-12-31 10:00", True), (Role.STAFF, "2026-12-31 10:01", False),
])
@verifies("FR-12", "BR-02", "NFR-04", by="BVA")
def test_ut13_horizon_boundary_per_role(role, start, ok):
    """now 01.12 10:00: Student 15.12 10:00 / 10:01, Staff 31.12 10:00 / 10:01 => ok / BR-02 (AC-12.1)"""
    end = start[:11] + "12:00"
    v = Horizon().check(ctx(start=start, end=end, role=role))
    assert (v is None) is ok
    if not ok:
        assert v.rule_id == "BR-02" and ("14 days" in v.message or "30 days" in v.message)


ROOM = make_resource("R-204", ResourceType.ROOM, requires_approval=False)


@pytest.mark.parametrize(("resource", "role", "end", "rule"), [
    (ROOM, Role.STUDENT, "2026-12-02 10:29", "BR-03"),         # 29 MIN
    (ROOM, Role.STUDENT, "2026-12-02 10:30", None),            # 30 MIN
    (ROOM, Role.STUDENT, "2026-12-02 14:00", None),            # EXACTLY 4 H
    (ROOM, Role.STUDENT, "2026-12-02 14:01", "BR-04"),         # 4 H 1 MIN
    (None, Role.STUDENT, "2026-12-05 10:00", None),            # EQUIPMENT 72 H
    (None, Role.STUDENT, "2026-12-05 10:01", "BR-05"),         # 72 H 1 MIN
    (None, Role.STAFF, "2026-12-09 10:00", None),              # 168 H
    (None, Role.STAFF, "2026-12-09 10:01", "BR-05"),           # 168 H 1 MIN
])
@verifies("FR-13", "BR-03", "BR-04", "BR-05", "NFR-04", by="BVA")
def test_ut14_length_boundaries(resource, role, end, rule):
    """start 02.12 10:00, room 29 min / 30 min / 4 h / 4 h 1 min, equipment 72 h / 168 h +- 1 min (AC-13)"""
    v = Length().check(ctx(start="2026-12-02 10:00", end=end, role=role, resource=resource))
    assert (v.rule_id if v else None) == rule
    if rule == "BR-04":
        assert "4 h" in v.message
    if rule == "BR-05":
        assert ("72 h" if role is Role.STUDENT else "168 h") in v.message


@pytest.mark.parametrize(("role", "active", "ok"), [(Role.STUDENT, 1, True), (Role.STUDENT, 2, False),
                                                     (Role.STAFF, 4, True), (Role.STAFF, 5, False)])
@verifies("FR-14", "BR-06", "NFR-04", by="BVA")
def test_ut15_active_limit_boundary(role, active, ok):
    """Student with 1 / 2 active, Staff with 4 / 5 active => ok / BR-06 (AC-14)"""
    v = ActiveLimit().check(ctx(role=role, active=active))
    assert (v is None) is ok
    if not ok:
        assert v.rule_id == "BR-06" and str(active) in v.message


@pytest.mark.parametrize(("status", "ok"), [(ResourceStatus.AVAILABLE, True), (ResourceStatus.MAINTENANCE, False),
                                            (ResourceStatus.RETIRED, False)])
@verifies("FR-16", by="EP")
def test_ut16_only_available_resources_can_be_booked(status, ok):
    """resource AVAILABLE / MAINTENANCE / RETIRED => ok / FR-16 / FR-16 (AC-16.1)"""
    resource = make_resource()
    resource.status = status
    v = ResourceAvailable().check(ctx(resource=resource))
    assert (v is None) is ok
    if not ok:
        assert v.rule_id == "FR-16" and str(status) in v.message


@verifies("FR-15", by="EP")
def test_ut17_minimum_role_rule():
    """Staff-only oscilloscope requested by Student / Staff => FR-15 / ok (AC-15.1)"""
    osc = make_resource("OSC-01", min_role=Role.STAFF)
    assert MinimumRole().check(ctx(resource=osc, role=Role.STUDENT)).rule_id == "FR-15"
    assert MinimumRole().check(ctx(resource=osc, role=Role.STAFF)) is None


@pytest.mark.parametrize(("role", "late", "now", "ok"), [
    (Role.STUDENT, "2026-12-01 10:00", "2026-12-08 09:59", False),
    (Role.STUDENT, "2026-12-01 10:00", "2026-12-08 10:00", True),
    (Role.STAFF, "2026-12-01 10:00", "2026-12-02 10:00", True),
    (Role.STUDENT, None, "2026-12-02 10:00", True),
])
@verifies("FR-21", "BR-08", "NFR-04", by="BVA")
def test_ut18_late_return_block_boundary(role, late, now, ok):
    """late return 01.12 10:00, request at 08.12 09:59 / 10:00, Staff, no late return => BR-08 / ok (AC-21)"""
    v = LateReturnBlock().check(ctx(start="2026-12-10 10:00", end="2026-12-10 12:00", role=role,
                                    late=at(late) if late else None, now=at(now)))
    assert (v is None) is ok
    if not ok:
        assert v.rule_id == "BR-08" and "08.12.2026 10:00" in v.message


@verifies("FR-10", "NFR-07", by="EP")
def test_ut19_overlap_rule_hides_the_other_borrower():
    """blocking reservation of user S2 => FR-10 message with the busy time but without "S2" """
    other = make_reservation("2026-12-01 12:00", "2026-12-01 14:00", user_id="S2")
    v = NoOverlap().check(ctx(blocking=[other]))
    assert v.rule_id == "FR-10" and "12:00" in v.message and "S2" not in v.message
    assert NoOverlap().check(ctx()) is None


@verifies("FR-18", "NFR-04", by="EP")
def test_ut20_all_violations_are_reported_together():
    """room 10:30-14:31 asked at 10:00 => BR-01 ("60 min") and BR-04 ("4 h") in one list (AC-18.1)"""
    room = make_resource("R-204", ResourceType.ROOM, requires_approval=False)
    found = BookingRules().check(ctx(start="2026-12-01 10:30", end="2026-12-01 14:31", resource=room))
    assert [v.rule_id for v in found] == ["BR-01", "BR-04"]
    assert "60 min" in found[0].message and "4 h" in found[1].message
    assert BookingRules().check(ctx()) == []


@verifies("FR-18", "NFR-04", by="EP")
def test_ut21_every_rule_names_its_id_and_its_limit():
    """worst possible request => 7 violations (BR-01 and BR-02 exclude each other), each with ID and limit"""
    resource = make_resource("OSC-01", min_role=Role.STAFF)
    resource.status = ResourceStatus.MAINTENANCE
    found = BookingRules().check(ctx(start="2026-12-30 10:00", end="2026-12-30 10:10", resource=resource,
                                     active=2, blocking=[make_reservation("2026-12-30 09:00", "2026-12-30 11:00")],
                                     late=at("2026-11-30 12:00")))
    limits = {"FR-16": "AVAILABLE", "FR-15": "STAFF", "BR-08": "7 days", "BR-02": "14 days", "BR-03": "30 min",
              "BR-06": "2 active", "FR-10": "09:00"}
    assert [v.rule_id for v in found] == list(limits)
    for v in found:
        assert limits[v.rule_id] in v.message, v


@verifies("FR-17", by="EP")
def test_ut22_role_policy_is_abstract():
    """RolePolicy() without a role => TypeError (only StudentPolicy and StaffPolicy can exist)"""
    with pytest.raises(TypeError):
        RolePolicy()
