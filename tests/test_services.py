"""INTEGRATION TESTS - SERVICES ON A REAL SQLITE DATABASE, TIME FROM A FIXED CLOCK (NOW = 01.12.2026 10:00).

EVERY TEST FOLLOWS ONE OR MORE ACCEPTANCE CRITERIA OF THE SPEC (AC-xx.y).
TECHNIQUES: USE-CASE SCENARIOS, BOUNDARY VALUES, DECISION TABLE, STATE TRANSITIONS, EQUIVALENCE CLASSES.
"""

import pytest

from conftest import PIN
from errs.domain import Condition, ResourceStatus, ResourceType, Role
from errs.domain import ReservationStatus as S
from errs.services import PBKDF2_ITERATIONS, Refused, hash_pin

from helpers import at, make_reservation, make_resource, verifies


def refused(call, *args, **kwargs) -> list[str]:
    """RUN A COMMAND THAT MUST BE REFUSED, RETURN THE VIOLATED RULE IDS."""
    with pytest.raises(Refused) as info:
        call(*args, **kwargs)
    return [v.rule_id for v in info.value.violations]


def book(app, session, resource, start, end):
    return app.s.reservations.request(session, resource, at(start), at(end))


def dump(app) -> list[str]:
    return list(app.db.conn.iterdump())


# --------------------------------------------------------------------------- UC-01 LOG IN


@verifies("FR-01", by="EP")
def test_it21_login_with_valid_and_invalid_pin(app):
    """S1 with 1234 / 9999 / unknown ID => session STUDENT / "invalid user ID or PIN" twice (AC-01.1, AC-01.2)"""
    session = app.s.auth.login("S1", PIN)
    assert (session.user_id, session.role) == ("S1", Role.STUDENT)
    for user_id, pin in [("S1", "9999"), ("NOBODY", PIN)]:
        with pytest.raises(Refused, match="invalid user ID or PIN"):
            app.s.auth.login(user_id, pin)


@verifies("FR-02", "BR-09", by="BVA")
def test_it22_third_failed_login_locks_for_exactly_5_minutes(app):
    """3 wrong PINs at 10:00, correct PIN at 10:04 / 10:05 => "locked until 10:05" / session (AC-02.1, AC-02.2)"""
    for _ in range(2):
        refused(app.s.auth.login, "S1", "0000")
    assert app.repos.users.get("S1").failed_logins == 2          # SAVED ALTHOUGH THE LOGIN WAS REFUSED
    refused(app.s.auth.login, "S1", "0000")
    app.clock.set(at("2026-12-01 10:04"))
    with pytest.raises(Refused, match="locked until 10:05"):
        app.s.auth.login("S1", PIN)
    app.clock.set(at("2026-12-01 10:05"))
    assert app.s.auth.login("S1", PIN).user_id == "S1"
    user = app.repos.users.get("S1")
    assert (user.failed_logins, user.locked_until) == (0, None)


@pytest.mark.parametrize(("pin", "ok"), [("123", False), ("1234", True), ("123456", True), ("1234567", False),
                                         ("12a4", False)])
@verifies("FR-04", "FR-01", by="BVA")
def test_it23_register_user_pin_length_and_duplicate_id(app, pin, ok):
    """PIN 3 / 4 / 6 / 7 digits / letters, then the same ID again => refused / created and can log in (AC-04)"""
    if not ok:
        assert refused(app.s.auth.register_user, app.manager, "S100", "New Student", Role.STUDENT, pin) == ["FR-01"]
        return
    app.s.auth.register_user(app.manager, "S100", "New Student", Role.STUDENT, pin)
    assert app.s.auth.login("S100", pin).role is Role.STUDENT
    with pytest.raises(Refused, match="user ID already exists"):
        app.s.auth.register_user(app.manager, "S100", "Other Name", Role.STAFF, "5555")


@verifies("NFR-05", by="INSPECT")
def test_it24_pins_are_stored_only_as_salted_pbkdf2_hashes(app):
    """register two users with PIN 482913 => no "482913" anywhere in the database, different salts and hashes"""
    for user_id in ("S7", "S8"):
        app.s.auth.register_user(app.manager, user_id, "Same Pin", Role.STUDENT, "482913")
    assert PBKDF2_ITERATIONS >= 100_000
    assert not any("482913" in line for line in dump(app))
    a, b = app.repos.users.get("S7"), app.repos.users.get("S8")
    assert a.pin_salt != b.pin_salt and a.pin_hash != b.pin_hash
    assert hash_pin("482913", a.pin_salt)[1] == a.pin_hash


# --------------------------------------------------------------------------- UC-08 RESOURCES


@verifies("FR-05", "FR-32", by="EP")
def test_it25_add_resource_validation(app):
    """resource without name / with type TRUCK / valid camera => FR-05 / FR-05 / AVAILABLE + 1 audit entry (AC-05.1)"""
    no_name = make_resource("CAM-09")
    no_name.name = "  "
    assert refused(app.s.catalog.add_resource, app.manager, no_name) == ["FR-05"]
    bad_type = make_resource("CAM-09")
    bad_type.type = "TRUCK"
    assert refused(app.s.catalog.add_resource, app.manager, bad_type) == ["FR-05"]
    app.s.catalog.add_resource(app.manager, make_resource("CAM-09"))
    assert app.repos.resources.get("CAM-09").status is ResourceStatus.AVAILABLE
    assert [e.new_status for e in app.repos.audit.for_resource("CAM-09")] == ["AVAILABLE"]
    with pytest.raises(Refused, match="already exists"):
        app.s.catalog.add_resource(app.manager, make_resource("CAM-09"))


@verifies("FR-06", "FR-32", by="ST")
def test_it26_resource_status_changes_and_retired_is_final(app):
    """AVAILABLE -> MAINTENANCE -> AVAILABLE -> RETIRED -> AVAILABLE => ok, ok, ok, refused; 3 audit entries (AC-06)"""
    catalog = app.s.catalog
    catalog.change_status(app.manager, "LAP-01", ResourceStatus.MAINTENANCE)
    catalog.change_status(app.manager, "LAP-01", ResourceStatus.AVAILABLE)
    assert refused(catalog.change_status, app.manager, "LAP-01", ResourceStatus.AVAILABLE) == ["FR-06"]
    catalog.change_status(app.manager, "LAP-01", ResourceStatus.RETIRED)
    assert refused(catalog.change_status, app.manager, "LAP-01", ResourceStatus.AVAILABLE) == ["FR-06"]
    history = app.repos.audit.for_resource("LAP-01")
    assert [(e.old_status, e.new_status, e.actor) for e in history] == [
        ("AVAILABLE", "MAINTENANCE", "M1"), ("MAINTENANCE", "AVAILABLE", "M1"), ("AVAILABLE", "RETIRED", "M1")]


@verifies("FR-07", by="EP")
def test_it27_list_resources_with_filters(app):
    """filter type ROOM / status AVAILABLE after LAP-01 -> MAINTENANCE => only R-204 / no LAP-01 (AC-07.1)"""
    app.s.catalog.change_status(app.manager, "LAP-01", ResourceStatus.MAINTENANCE)
    rooms = app.s.catalog.list_resources(app.student, type=ResourceType.ROOM)
    assert [r.resource_id for r in rooms] == ["R-204"]
    available = app.s.catalog.list_resources(app.student, status=ResourceStatus.AVAILABLE)
    assert "LAP-01" not in [r.resource_id for r in available] and len(available) == 3


@verifies("FR-08", "NFR-07", by="EP")
def test_it28_schedule_hides_names_from_borrowers(app):
    """S1 holds CAM-01 12:00-14:00 on 01.12; S2 / Lab Manager view the day => "Busy" / "S1" (AC-08.1, AC-08.2)"""
    app.repos.reservations.add(make_reservation("2026-12-01 12:00", "2026-12-01 14:00", S.APPROVED, "S1"))
    app.repos.reservations.add(make_reservation("2026-12-01 15:00", "2026-12-01 16:00", S.CANCELLED, "S2"))
    day = at("2026-12-01 00:00").date()
    seen_by_s2 = app.s.catalog.schedule(app.student2, "CAM-01", day)
    assert [(s.start, s.end, s.label) for s in seen_by_s2] == [(at("2026-12-01 12:00"), at("2026-12-01 14:00"), "Busy")]
    assert "S1" in app.s.catalog.schedule(app.manager, "CAM-01", day)[0].label
    assert app.s.catalog.schedule(app.student, "CAM-01", day)[0].label.startswith("your reservation")
    assert refused(app.s.catalog.schedule, app.student, "NOPE", day) == ["FR-08"]


# --------------------------------------------------------------------------- UC-03 REQUEST


@verifies("FR-09", "FR-32", by="UC")
def test_it29_valid_request_creates_one_reservation(app):
    """S1 books LAP-01 02.12 10:00-12:00 => one APPROVED reservation owned by S1, audit "- -> APPROVED" (AC-09.1)"""
    r = book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 12:00")
    assert r.reservation_id is not None and r.user_id == "S1" and r.status is S.APPROVED
    assert len(app.repos.reservations.by_user("S1")) == 1
    entry = app.repos.audit.for_reservation(r.reservation_id)[0]
    assert (entry.old_status, entry.new_status, entry.actor) == (None, "APPROVED", "S1")
    assert refused(book, app, app.student, "NOPE", "2026-12-02 10:00", "2026-12-02 12:00") == ["FR-09"]


@pytest.mark.parametrize(("start", "end", "ok"), [
    ("2026-12-02 11:00", "2026-12-02 13:00", False), ("2026-12-02 09:00", "2026-12-02 10:00", True),
    ("2026-12-02 12:00", "2026-12-02 14:00", True),
])
@verifies("FR-10", by="BVA")
def test_it30_overlap_with_an_approved_reservation(app, start, end, ok):
    """APPROVED 10:00-12:00, new 11:00-13:00 / 09:00-10:00 / 12:00-14:00 => FR-10 / ok / ok (AC-10.1)"""
    book(app, app.staff, "LAP-01", "2026-12-02 10:00", "2026-12-02 12:00")
    if ok:
        assert book(app, app.student, "LAP-01", start, end).status is S.APPROVED
    else:
        assert refused(book, app, app.student, "LAP-01", start, end) == ["FR-10"]


@verifies("FR-10", by="EP")
def test_it31_cancelled_reservation_does_not_block(app):
    """CANCELLED 10:00-12:00, new request 10:00-12:00 => accepted (AC-10.2)"""
    r = book(app, app.staff, "LAP-01", "2026-12-02 10:00", "2026-12-02 12:00")
    app.s.reservations.cancel(app.staff, r.reservation_id)
    assert book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 12:00").status is S.APPROVED


@pytest.mark.parametrize(("start", "rule"), [("2026-12-01 10:59", "BR-01"), ("2026-12-01 11:00", None)])
@verifies("FR-11", "BR-01", by="BVA")
def test_it32_lead_time_through_the_service(app, start, rule):
    """now 10:00, start 10:59 / 11:00 => BR-01 / accepted (AC-11.1)"""
    end = "2026-12-01 12:00"
    if rule:
        assert refused(book, app, app.student, "LAP-01", start, end) == [rule]
    else:
        assert book(app, app.student, "LAP-01", start, end).status is S.APPROVED


@pytest.mark.parametrize(("who", "start", "ok"), [
    ("student", "2026-12-15 10:00", True), ("student", "2026-12-15 10:01", False),
    ("staff", "2026-12-31 10:00", True), ("staff", "2026-12-31 10:01", False),
])
@verifies("FR-12", "BR-02", by="BVA")
def test_it33_horizon_through_the_service(app, who, start, ok):
    """now 01.12 10:00: Student 15.12 10:00 / 10:01, Staff 31.12 10:00 / 10:01 => ok / BR-02 (AC-12.1)"""
    session = getattr(app, who)
    end = start[:11] + "12:00"
    if ok:
        assert book(app, session, "LAP-01", start, end) is not None
    else:
        assert refused(book, app, session, "LAP-01", start, end) == ["BR-02"]


@pytest.mark.parametrize(("resource", "who", "end", "rule"), [
    ("R-204", "student", "2026-12-02 10:29", "BR-03"), ("R-204", "student", "2026-12-02 10:30", None),
    ("R-204", "student", "2026-12-02 14:00", None), ("R-204", "student", "2026-12-02 14:01", "BR-04"),
    ("LAP-01", "student", "2026-12-05 10:00", None), ("LAP-01", "student", "2026-12-05 10:01", "BR-05"),
    ("LAP-01", "staff", "2026-12-09 10:00", None), ("LAP-01", "staff", "2026-12-09 10:01", "BR-05"),
])
@verifies("FR-13", "BR-03", "BR-04", "BR-05", by="BVA")
def test_it34_length_limits_through_the_service(app, resource, who, end, rule):
    """start 02.12 10:00: room 29 min / 30 min / 4 h / 4 h 1 min; laptop 72 h / 168 h +- 1 min (AC-13.1, AC-13.2)"""
    session = getattr(app, who)
    if rule:
        assert refused(book, app, session, resource, "2026-12-02 10:00", end) == [rule]
    else:
        assert book(app, session, resource, "2026-12-02 10:00", end) is not None


@verifies("FR-14", "BR-06", by="BVA")
def test_it35_active_reservation_limit_per_role(app):
    """Student: 2 active => 3rd refused; 1 active + 1 CANCELLED => accepted. Staff: 5 active => 6th refused (AC-14)"""
    first = book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 11:00")
    book(app, app.student, "LAP-01", "2026-12-03 10:00", "2026-12-03 11:00")
    assert refused(book, app, app.student, "LAP-01", "2026-12-04 10:00", "2026-12-04 11:00") == ["BR-06"]
    app.s.reservations.cancel(app.student, first.reservation_id)
    assert book(app, app.student, "LAP-01", "2026-12-04 10:00", "2026-12-04 11:00") is not None
    for day in range(5, 10):
        book(app, app.staff, "R-204", f"2026-12-{day:02d} 10:00", f"2026-12-{day:02d} 11:00")
    assert refused(book, app, app.staff, "R-204", "2026-12-10 10:00", "2026-12-10 11:00") == ["BR-06"]


@verifies("FR-15", "FR-16", by="EP")
def test_it36_staff_only_and_unavailable_resources(app):
    """Student / Staff ask for OSC-01 (Staff only); CAM-01 in MAINTENANCE => FR-15 / ok; FR-16 (AC-15.1, AC-16.1)"""
    assert refused(book, app, app.student, "OSC-01", "2026-12-02 10:00", "2026-12-02 12:00") == ["FR-15"]
    assert book(app, app.staff, "OSC-01", "2026-12-02 10:00", "2026-12-02 12:00").status is S.APPROVED
    app.s.catalog.change_status(app.manager, "CAM-01", ResourceStatus.MAINTENANCE)
    assert refused(book, app, app.staff, "CAM-01", "2026-12-02 10:00", "2026-12-02 12:00") == ["FR-16"]


@pytest.mark.parametrize(("resource", "who", "status"), [
    ("CAM-01", "student", S.PENDING), ("CAM-01", "staff", S.APPROVED),
    ("LAP-01", "student", S.APPROVED), ("LAP-01", "staff", S.APPROVED),
])
@verifies("FR-17", by="DT")
def test_it37_initial_status_decision_table(app, resource, who, status):
    """requires approval yes/no x Student/Staff => PENDING only for yes + Student (AC-17.1)"""
    assert book(app, getattr(app, who), resource, "2026-12-02 10:00", "2026-12-02 12:00").status is status


@verifies("FR-18", "NFR-04", by="EP")
def test_it38_refusal_lists_every_violated_rule_with_its_limit(app):
    """room 10:30-14:31 requested at 10:00 => BR-01 "60 min" and BR-04 "4 h" in one refusal (AC-18.1)"""
    with pytest.raises(Refused) as info:
        book(app, app.student, "R-204", "2026-12-01 10:30", "2026-12-01 14:31")
    text = str(info.value)
    assert [v.rule_id for v in info.value.violations] == ["BR-01", "BR-04"]
    assert "60 min" in text and "4 h" in text


@verifies("FR-19", by="ST")
def test_it39_cancel_rules(app):
    """owner cancels APPROVED before start => CANCELLED; after start / other user / CHECKED_OUT => FR-19 (AC-19)"""
    mine = book(app, app.student, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    other = book(app, app.staff, "R-204", "2026-12-02 10:00", "2026-12-02 11:00")
    assert refused(app.s.reservations.cancel, app.student, other.reservation_id) == ["FR-19"]
    loan = book(app, app.staff, "LAP-01", "2026-12-01 13:00", "2026-12-01 14:00")
    app.clock.set(at("2026-12-01 12:50"))
    app.s.desk.check_out(app.manager, loan.reservation_id)
    assert refused(app.s.reservations.cancel, app.staff, loan.reservation_id) == ["FR-19"]
    app.clock.set(at("2026-12-01 10:30"))
    assert app.s.reservations.cancel(app.student, mine.reservation_id).status is S.CANCELLED
    started = book(app, app.staff, "R-204", "2026-12-01 11:30", "2026-12-01 12:00")
    app.clock.set(at("2026-12-01 11:30"))
    assert refused(app.s.reservations.cancel, app.staff, started.reservation_id) == ["FR-19"]


@verifies("FR-20", "NFR-07", by="UC")
def test_it40_own_list_newest_first_with_reject_reason(app):
    """S1 has 2 reservations (2nd rejected "lens is broken"), S2 has 1 => S1 sees his 2, newest first, with reason"""
    older = book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 11:00")
    app.clock.advance(minutes=1)
    newer = book(app, app.student, "CAM-01", "2026-12-03 10:00", "2026-12-03 11:00")
    book(app, app.student2, "R-204", "2026-12-02 10:00", "2026-12-02 11:00")
    app.s.reservations.reject(app.manager, newer.reservation_id, "lens is broken")
    mine = app.s.reservations.my_reservations(app.student)
    assert [r.reservation_id for r in mine] == [newer.reservation_id, older.reservation_id]
    assert {r.user_id for r in mine} == {"S1"}
    assert mine[0].status is S.REJECTED and mine[0].status_reason == "lens is broken"


@pytest.mark.parametrize(("who", "asked_at", "ok"), [("student", "2026-12-08 09:59", False),
                                                     ("student", "2026-12-08 10:00", True),
                                                     ("staff", "2026-12-02 10:00", True)])
@verifies("FR-21", "BR-08", by="BVA")
def test_it41_booking_block_after_a_late_return(app, who, asked_at, ok):
    """late return at 01.12 10:00; request made 08.12 09:59 / 10:00; Staff => BR-08 / ok / no block (AC-21)"""
    session = getattr(app, who)
    late = make_reservation("2026-11-30 08:00", "2026-11-30 10:00", S.RETURNED, session.user_id)
    late.returned_at = at("2026-12-01 10:00")
    app.repos.reservations.add(late)
    app.clock.set(at(asked_at))
    start = asked_at[:11] + "14:00"
    end = asked_at[:11] + "15:00"
    if ok:
        assert book(app, session, "LAP-01", start, end) is not None
    else:
        assert refused(book, app, session, "LAP-01", start, end) == ["BR-08"]


# --------------------------------------------------------------------------- UC-05 REVIEW


@verifies("FR-22", by="UC")
def test_it42_pending_list_ordered_by_start(app):
    """PENDING at 12:00, 09:00, 10:00 + one APPROVED => listed 09:00, 10:00, 12:00 (AC-22.1)"""
    for start, end in [("2026-12-03 12:00", "2026-12-03 13:00"), ("2026-12-03 09:00", "2026-12-03 10:00"),
                       ("2026-12-03 10:00", "2026-12-03 11:00")]:
        book(app, app.student if start.endswith(("12:00", "09:00")) else app.student2, "CAM-01", start, end)
    book(app, app.staff, "CAM-01", "2026-12-04 10:00", "2026-12-04 11:00")
    assert [r.start.strftime("%H:%M") for r in app.s.reservations.pending(app.manager)] == ["09:00", "10:00", "12:00"]


@verifies("FR-23", by="ST")
def test_it43_approve_and_reject(app):
    """approve => APPROVED; reject "busy" => FR-23; reject "lens is broken" => REJECTED; again => FR-23 (AC-23)"""
    a = book(app, app.student, "CAM-01", "2026-12-02 10:00", "2026-12-02 11:00")
    b = book(app, app.student2, "CAM-01", "2026-12-03 10:00", "2026-12-03 11:00")
    approved = app.s.reservations.approve(app.manager, a.reservation_id)
    assert approved.status is S.APPROVED and approved.decided_by == "M1"
    assert refused(app.s.reservations.reject, app.manager, b.reservation_id, "busy") == ["FR-23"]
    rejected = app.s.reservations.reject(app.manager, b.reservation_id, "lens is broken")
    assert (rejected.status, rejected.status_reason) == (S.REJECTED, "lens is broken")
    assert refused(app.s.reservations.approve, app.manager, a.reservation_id) == ["FR-23"]       # NOT PENDING
    assert refused(app.s.reservations.reject, app.manager, b.reservation_id, "second try") == ["FR-23"]


# --------------------------------------------------------------------------- UC-09 TIME


@verifies("FR-24", "FR-32", by="BVA")
def test_it44_pending_expires_at_start(app):
    """PENDING starting 12:00: apply at 11:59 / 12:00 => PENDING / EXPIRED with actor SYSTEM (AC-24.1)"""
    r = book(app, app.student, "CAM-01", "2026-12-01 12:00", "2026-12-01 13:00")
    app.clock.set(at("2026-12-01 11:59"))
    assert app.s.updater.apply() == 0
    app.clock.set(at("2026-12-01 12:00"))
    assert app.s.updater.apply() == 1
    assert app.repos.reservations.get(r.reservation_id).status is S.EXPIRED
    last = app.repos.audit.for_reservation(r.reservation_id)[-1]
    assert (last.actor, last.old_status, last.new_status) == ("SYSTEM", "PENDING", "EXPIRED")


@verifies("FR-26", "BR-07", "FR-10", by="BVA")
def test_it45_no_show_frees_the_interval(app):
    """APPROVED 11:00-15:00 not picked up: 11:30 / 11:31 => APPROVED / NO_SHOW; then 12:45-13:45 accepted (AC-26.1)"""
    r = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 15:00")
    app.clock.set(at("2026-12-01 11:30"))
    app.s.updater.apply()
    assert app.repos.reservations.get(r.reservation_id).status is S.APPROVED
    app.clock.set(at("2026-12-01 11:31"))
    app.s.updater.apply()
    assert app.repos.reservations.get(r.reservation_id).status is S.NO_SHOW
    assert book(app, app.student, "LAP-01", "2026-12-01 12:45", "2026-12-01 13:45").status is S.APPROVED


@verifies("FR-27", by="BVA")
def test_it46_loan_becomes_overdue_after_end(app):
    """CHECKED_OUT, end 12:00: apply at 12:00 / 12:01 => CHECKED_OUT / OVERDUE (AC-27.1)"""
    r = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    app.clock.set(at("2026-12-01 11:00"))
    app.s.desk.check_out(app.manager, r.reservation_id)
    app.clock.set(at("2026-12-01 12:00"))
    app.s.updater.apply()
    assert app.repos.reservations.get(r.reservation_id).status is S.CHECKED_OUT
    app.clock.set(at("2026-12-01 12:01"))
    app.s.updater.apply()
    assert app.repos.reservations.get(r.reservation_id).status is S.OVERDUE


@verifies("FR-31", by="UC")
def test_it47_changes_while_the_program_was_closed_are_applied_at_the_first_command(app, db, clock):
    """PENDING for 11:00, program "closed", restarted at 13:00 with new services => EXPIRED after apply (AC-31.1)"""
    from errs.services import Services

    r = book(app, app.student, "CAM-01", "2026-12-01 11:00", "2026-12-01 12:00")
    clock.set(at("2026-12-01 13:00"))
    restarted = Services.create(db, clock)
    restarted.updater.apply()
    assert restarted.reservations.my_reservations(app.student)[0].status is S.EXPIRED
    assert app.repos.reservations.get(r.reservation_id).status is S.EXPIRED


# --------------------------------------------------------------------------- UC-06 / UC-07 DESK


@pytest.mark.parametrize(("now", "rule"), [("2026-12-01 10:44", "BR-10"), ("2026-12-01 10:45", None),
                                           ("2026-12-01 11:30", None), ("2026-12-01 11:31", "BR-07")])
@verifies("FR-25", "BR-10", "BR-07", by="BVA")
def test_it48_check_out_window(app, now, rule):
    """APPROVED from 11:00: check-out at 10:44 / 10:45 / 11:30 / 11:31 => BR-10 / ok / ok / BR-07 (AC-25.1)"""
    r = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 13:00")
    app.clock.set(at(now))
    if rule:
        assert refused(app.s.desk.check_out, app.manager, r.reservation_id) == [rule]
    else:
        out = app.s.desk.check_out(app.manager, r.reservation_id)
        assert out.status is S.CHECKED_OUT and out.checked_out_at == at(now)


@verifies("FR-25", by="EP")
def test_it49_check_out_needs_an_available_resource_and_an_approved_reservation(app):
    """resource in MAINTENANCE; reservation PENDING => FR-25 both (AC-25.2)"""
    pending = book(app, app.student, "CAM-01", "2026-12-01 11:00", "2026-12-01 12:00")
    app.clock.set(at("2026-12-01 10:50"))
    assert refused(app.s.desk.check_out, app.manager, pending.reservation_id) == ["FR-25"]
    app.clock.set(at("2026-12-01 10:00"))
    r = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    app.repos.resources.set_status("LAP-01", ResourceStatus.MAINTENANCE)
    app.clock.set(at("2026-12-01 10:50"))
    with pytest.raises(Refused, match="MAINTENANCE"):
        app.s.desk.check_out(app.manager, r.reservation_id)


@verifies("FR-25", "FR-28", by="UC")
def test_it50_item_still_on_loan_blocks_the_next_check_out(app):
    """A 11-12 OVERDUE at 12:10: check-out of B 12-13 => FR-25 "still on loan"; after return 12:15 ok (AC-25.3)"""
    a = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    b = book(app, app.student, "LAP-01", "2026-12-01 12:00", "2026-12-01 13:00")
    app.clock.set(at("2026-12-01 11:00"))
    app.s.desk.check_out(app.manager, a.reservation_id)
    app.clock.set(at("2026-12-01 12:10"))
    app.s.updater.apply()
    with pytest.raises(Refused, match="item still on loan"):
        app.s.desk.check_out(app.manager, b.reservation_id)
    app.clock.set(at("2026-12-01 12:15"))
    app.s.desk.record_return(app.manager, a.reservation_id, Condition.OK)
    app.clock.set(at("2026-12-01 12:20"))
    assert app.s.desk.check_out(app.manager, b.reservation_id).status is S.CHECKED_OUT


@verifies("FR-28", by="ST")
def test_it51_return_on_time_late_and_not_on_loan(app):
    """return 11:50 (end 12:00) => not late; OVERDUE returned 12:20 => late; return of APPROVED => FR-28 (AC-28)"""
    on_time = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    late = book(app, app.staff, "R-204", "2026-12-01 11:00", "2026-12-01 12:00")
    never = book(app, app.staff, "CAM-01", "2026-12-01 14:00", "2026-12-01 15:00")
    app.clock.set(at("2026-12-01 11:00"))
    for r in (on_time, late):
        app.s.desk.check_out(app.manager, r.reservation_id)
    app.clock.set(at("2026-12-01 11:50"))
    assert app.s.desk.record_return(app.manager, on_time.reservation_id, Condition.OK).is_late() is False
    app.clock.set(at("2026-12-01 12:20"))
    app.s.updater.apply()
    back = app.s.desk.record_return(app.manager, late.reservation_id, Condition.OK)
    assert back.status is S.RETURNED and back.is_late()
    assert refused(app.s.desk.record_return, app.manager, never.reservation_id, Condition.OK) == ["FR-28"]


@verifies("FR-29", "FR-30", "FR-32", by="UC")
def test_it52_damaged_return_creates_report_and_blocks_the_resource(app):
    """DAMAGED, no text => FR-29; "screen cracked" => report, LAP-01 MAINTENANCE, later booking CANCELLED (AC-29)"""
    r = book(app, app.staff, "LAP-01", "2026-12-01 11:00", "2026-12-01 12:00")
    later = book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 11:00")
    app.clock.set(at("2026-12-01 11:00"))
    app.s.desk.check_out(app.manager, r.reservation_id)
    app.clock.set(at("2026-12-01 11:40"))
    assert refused(app.s.desk.record_return, app.manager, r.reservation_id, Condition.DAMAGED, "  ") == ["FR-29"]
    app.s.desk.record_return(app.manager, r.reservation_id, Condition.DAMAGED, "screen cracked")
    assert app.repos.damages.for_reservation(r.reservation_id).description == "screen cracked"
    assert app.repos.resources.get("LAP-01").status is ResourceStatus.MAINTENANCE
    cancelled = app.repos.reservations.get(later.reservation_id)
    assert (cancelled.status, cancelled.status_reason) == (S.CANCELLED, "resource unavailable")


@verifies("FR-30", by="UC")
def test_it53_maintenance_cancels_only_reservations_that_have_not_started(app):
    """at 10:00 LAP-01 -> MAINTENANCE: APPROVED 11:00 and PENDING 14:00 CANCELLED, CHECKED_OUT kept (AC-30.1)"""
    loan = book(app, app.staff, "CAM-01", "2026-12-01 11:00", "2026-12-01 12:00")
    app.clock.set(at("2026-12-01 11:00"))
    app.s.desk.check_out(app.manager, loan.reservation_id)
    app.clock.set(at("2026-12-01 10:00"))
    approved = book(app, app.staff, "CAM-01", "2026-12-01 12:00", "2026-12-01 13:00")
    pending = book(app, app.student, "CAM-01", "2026-12-01 14:00", "2026-12-01 15:00")
    assert app.s.catalog.change_status(app.manager, "CAM-01", ResourceStatus.MAINTENANCE) == 2
    get = app.repos.reservations.get
    assert get(approved.reservation_id).status is S.CANCELLED and get(pending.reservation_id).status is S.CANCELLED
    assert get(approved.reservation_id).status_reason == "resource unavailable"
    assert get(loan.reservation_id).status is S.CHECKED_OUT


# --------------------------------------------------------------------------- UC-10 AUDIT


@verifies("FR-32", by="ST")
def test_it54_one_audit_entry_per_status_change_over_a_whole_lifecycle(app):
    """request -> approve -> check out -> overdue -> return => 5 entries, oldest first, actors S1, M1, M1, SYSTEM, M1"""
    r = book(app, app.student, "CAM-01", "2026-12-01 12:00", "2026-12-01 13:00")
    app.s.reservations.approve(app.manager, r.reservation_id)
    app.clock.set(at("2026-12-01 12:00"))
    app.s.desk.check_out(app.manager, r.reservation_id)
    app.clock.set(at("2026-12-01 13:05"))
    app.s.updater.apply()
    app.s.desk.record_return(app.manager, r.reservation_id, Condition.OK)
    history = app.s.audit.history(app.manager, reservation_id=r.reservation_id)
    assert [(e.actor, e.old_status, e.new_status) for e in history] == [
        ("S1", None, "PENDING"), ("M1", "PENDING", "APPROVED"), ("M1", "APPROVED", "CHECKED_OUT"),
        ("SYSTEM", "CHECKED_OUT", "OVERDUE"), ("M1", "OVERDUE", "RETURNED")]


@verifies("FR-33", "FR-03", by="EP")
def test_it55_audit_history_only_for_the_lab_manager(app):
    """Student asks for a history => "not allowed for role STUDENT"; manager without any ID => FR-33 (AC-33.1)"""
    r = book(app, app.student, "LAP-01", "2026-12-02 10:00", "2026-12-02 11:00")
    with pytest.raises(Refused, match="not allowed for role STUDENT"):
        app.s.audit.history(app.student, reservation_id=r.reservation_id)
    assert refused(app.s.audit.history, app.manager) == ["FR-33"]
    assert len(app.s.audit.history(app.manager, resource_id="LAP-01")) == 0


# --------------------------------------------------------------------------- NON-FUNCTIONAL


MANAGER_COMMANDS = {
    "register user": lambda app, s: app.s.auth.register_user(s, "X1", "X", Role.STUDENT, "1234"),
    "add resource": lambda app, s: app.s.catalog.add_resource(s, make_resource("NEW-1")),
    "change status": lambda app, s: app.s.catalog.change_status(s, "LAP-01", ResourceStatus.MAINTENANCE),
    "list pending": lambda app, s: app.s.reservations.pending(s),
    "approve": lambda app, s: app.s.reservations.approve(s, 1),
    "reject": lambda app, s: app.s.reservations.reject(s, 1, "a good reason"),
    "check out": lambda app, s: app.s.desk.check_out(s, 1),
    "record return": lambda app, s: app.s.desk.record_return(s, 1, Condition.OK),
    "audit history": lambda app, s: app.s.audit.history(s, reservation_id=1),
    "extend loan": lambda app, s: app.s.desk.extend_loan(s, 1, at("2026-12-01 14:00")),
}
BORROWER_COMMANDS = {
    "request": lambda app, s: book(app, s, "LAP-01", "2026-12-02 10:00", "2026-12-02 11:00"),
    "cancel": lambda app, s: app.s.reservations.cancel(s, 1),
    "my reservations": lambda app, s: app.s.reservations.my_reservations(s),
}


@pytest.mark.parametrize("command", sorted(MANAGER_COMMANDS))
@pytest.mark.parametrize("who", ["student", "staff"])
@verifies("FR-03", "NFR-06", by="EP")
def test_it56_every_lab_manager_function_is_refused_for_borrowers(app, who, command):
    """each of 10 Lab Manager commands run by Student and Staff => "not allowed for role X", no change (AC-03.1)"""
    before = dump(app)
    with pytest.raises(Refused, match=f"not allowed for role {getattr(app, who).role}"):
        MANAGER_COMMANDS[command](app, getattr(app, who))
    assert dump(app) == before


@pytest.mark.parametrize("command", sorted(BORROWER_COMMANDS))
@verifies("FR-03", by="EP")
def test_it57_borrower_functions_are_refused_for_the_lab_manager(app, command):
    """request / cancel / own list by the Lab Manager => "not allowed for role LAB_MANAGER" (AC-03.2, A-06)"""
    with pytest.raises(Refused, match="not allowed for role LAB_MANAGER"):
        BORROWER_COMMANDS[command](app, app.manager)


@pytest.mark.parametrize("command", ["refused request", "refused reject", "failed return"])
@verifies("NFR-08", by="EP")
def test_it58_refused_command_leaves_every_table_unchanged(app, command):
    """refused request (2 violations), reject with short reason, return of a PENDING one => same database dump"""
    pending = book(app, app.student, "CAM-01", "2026-12-02 10:00", "2026-12-02 11:00")
    before = dump(app)
    calls = {
        "refused request": lambda: book(app, app.student, "R-204", "2026-12-01 10:30", "2026-12-01 14:31"),
        "refused reject": lambda: app.s.reservations.reject(app.manager, pending.reservation_id, "no"),
        "failed return": lambda: app.s.desk.record_return(app.manager, pending.reservation_id, Condition.OK),
    }
    with pytest.raises(Refused):
        calls[command]()
    assert dump(app) == before


@verifies("NFR-01", "FR-10", by="PERF")
def test_it59_request_takes_at_most_200_ms_with_10000_reservations(app):
    """10 000 reservations in the database, one new request with all rule checks => at most 200 ms"""
    import time
    from datetime import timedelta

    first = at("2026-01-01 00:00")
    rows = []
    for i in range(10_000):                      # ONE RESOURCE, ONE ROW PER HOUR FOR ~14 MONTHS
        start = first + timedelta(hours=i)
        rows.append(("S2", "R-204", start.strftime("%Y-%m-%d %H:%M"),
                     (start + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M"), "RETURNED", "2025-12-01 09:00"))
    app.db.conn.executemany("INSERT INTO reservations (user_id, resource_id, start_at, end_at, status, created_at)"
                            " VALUES (?, ?, ?, ?, ?, ?)", rows)
    assert app.db.conn.execute("SELECT COUNT(*) FROM reservations").fetchone()[0] == 10_000
    began = time.perf_counter()
    book(app, app.student, "R-204", "2026-12-02 10:00", "2026-12-02 12:00")
    assert time.perf_counter() - began <= 0.200


# --------------------------------------------------------------------------- UC-11 EXTEND A LOAN (CR-01)


def loan(app, who="student", resource="LAP-01", start="2026-12-01 11:00", end="2026-12-01 12:00"):
    """A CHECKED_OUT RESERVATION, CHECKED OUT AT ITS START. THE CLOCK STAYS AT THE START."""
    r = book(app, getattr(app, who), resource, start, end)
    if r.status is S.PENDING:
        app.s.reservations.approve(app.manager, r.reservation_id)
    app.clock.set(at(start))
    return app.s.desk.check_out(app.manager, r.reservation_id)


@verifies("FR-45", "FR-32", by="UC")
def test_it60_extend_a_loan(app):
    """S1 has LAP-01 11:00-12:00 CHECKED_OUT, extend to 14:00 => end 14:00, CHECKED_OUT, note in audit (AC-45.1)"""
    r = loan(app)
    longer = app.s.desk.extend_loan(app.manager, r.reservation_id, at("2026-12-01 14:00"))
    assert (longer.status, longer.end, longer.extended_at) == (S.CHECKED_OUT, at("2026-12-01 14:00"),
                                                               at("2026-12-01 11:00"))
    assert app.repos.reservations.get(r.reservation_id).end == at("2026-12-01 14:00")
    last = app.repos.audit.for_reservation(r.reservation_id)[-1]
    assert (last.actor, last.old_status, last.new_status, last.note) == (
        "M1", "CHECKED_OUT", "CHECKED_OUT", "end 01.12 12:00 -> 01.12 14:00")


@verifies("FR-45", "BR-11", by="ST")
def test_it61_only_a_checked_out_loan_and_only_once(app):
    """2nd extension => BR-11; APPROVED (not handed out) and OVERDUE loans => FR-45; earlier end => FR-45 (AC-45.2)"""
    r = loan(app)
    assert refused(app.s.desk.extend_loan, app.manager, r.reservation_id, at("2026-12-01 11:30")) == ["FR-45"]
    app.s.desk.extend_loan(app.manager, r.reservation_id, at("2026-12-01 13:00"))
    assert refused(app.s.desk.extend_loan, app.manager, r.reservation_id, at("2026-12-01 14:00")) == ["BR-11"]
    waiting = book(app, app.staff, "R-204", "2026-12-02 10:00", "2026-12-02 11:00")
    assert refused(app.s.desk.extend_loan, app.manager, waiting.reservation_id, at("2026-12-02 12:00")) == ["FR-45"]
    late = loan(app, "staff", "CAM-01", "2026-12-01 12:00", "2026-12-01 13:00")
    app.clock.set(at("2026-12-01 13:05"))
    app.s.updater.apply()
    assert refused(app.s.desk.extend_loan, app.manager, late.reservation_id, at("2026-12-01 15:00")) == ["FR-45"]


@pytest.mark.parametrize(("new_end", "rule"), [("2026-12-01 13:30", "FR-10"), ("2026-12-01 13:00", None)])
@verifies("FR-45", "FR-10", by="BVA")
def test_it62_extension_must_not_reach_the_next_booking(app, new_end, rule):
    """next reservation of LAP-01 from 13:00; extend 11-12 loan to 13:30 / 13:00 => FR-10 / ok (AC-45.3)"""
    book(app, app.staff, "LAP-01", "2026-12-01 13:00", "2026-12-01 14:00")
    r = loan(app)
    if rule:
        assert refused(app.s.desk.extend_loan, app.manager, r.reservation_id, at(new_end)) == [rule]
    else:
        assert app.s.desk.extend_loan(app.manager, r.reservation_id, at(new_end)).end == at(new_end)


@pytest.mark.parametrize(("resource", "new_end", "rule"), [
    ("LAP-01", "2026-12-04 11:00", None), ("LAP-01", "2026-12-04 11:01", "BR-05"),
    ("R-204", "2026-12-01 15:00", None), ("R-204", "2026-12-01 15:01", "BR-04"),
])
@verifies("FR-45", "BR-04", "BR-05", by="BVA")
def test_it63_extension_keeps_the_length_limits(app, resource, new_end, rule):
    """Student loan from 01.12 11:00: laptop to 04.12 11:00 / 11:01, room to 15:00 / 15:01 => ok / BR-05, ok / BR-04"""
    r = loan(app, resource=resource)
    if rule:
        assert refused(app.s.desk.extend_loan, app.manager, r.reservation_id, at(new_end)) == [rule]
    else:
        assert app.s.desk.extend_loan(app.manager, r.reservation_id, at(new_end)).end == at(new_end)


@verifies("FR-45", "FR-27", "FR-28", by="UC")
def test_it64_late_and_overdue_follow_the_new_end(app):
    """loan 11-12 extended to 14:00: status at 12:30, return at 13:30 => still CHECKED_OUT, returned not late"""
    r = loan(app)
    app.s.desk.extend_loan(app.manager, r.reservation_id, at("2026-12-01 14:00"))
    app.clock.set(at("2026-12-01 12:30"))
    app.s.updater.apply()
    assert app.repos.reservations.get(r.reservation_id).status is S.CHECKED_OUT
    app.clock.set(at("2026-12-01 13:30"))
    assert app.s.desk.record_return(app.manager, r.reservation_id, Condition.OK).is_late() is False


@verifies("FR-45", by="EP")
def test_it65_database_file_from_version_1_1_is_upgraded_at_start(tmp_path):
    """file with the v1.1 schema (no extended_at, no note) + 1 reservation => columns added, reservation kept"""
    import sqlite3
    from importlib import resources

    from errs.db import Database

    old_schema = "\n".join(line for line in resources.files("errs").joinpath("schema.sql").read_text().splitlines()
                           if "extended_at" not in line and "note           TEXT" not in line)
    path = tmp_path / "v11.db"
    with sqlite3.connect(path) as old:
        old.executescript(old_schema)
        old.execute("INSERT INTO users VALUES ('S1', 'Old User', 'STUDENT', '00', '00', 0, NULL)")
        old.execute("INSERT INTO resources VALUES ('LAP-01', 'Laptop', 'EQUIPMENT', 'Laptop', 'Lab', 0, 'STUDENT',"
                    " 'AVAILABLE')")
        old.execute("INSERT INTO reservations (user_id, resource_id, start_at, end_at, status, created_at)"
                    " VALUES ('S1', 'LAP-01', '2026-11-20 10:00', '2026-11-20 12:00', 'RETURNED', '2026-11-19 09:00')")
    old.close()
    db = Database(path)
    db.init_schema()
    columns = {row["name"] for row in db.conn.execute("PRAGMA table_info(reservations)")}
    assert "extended_at" in columns
    assert "note" in {row["name"] for row in db.conn.execute("PRAGMA table_info(audit_log)")}
    from errs.repositories import ReservationRepository

    kept = ReservationRepository(db).get(1)
    assert kept.user_id == "S1" and kept.extended_at is None
    db.close()


# --------------------------------------------------------------------------- ERROR PATHS (ADDED AFTER CODE REVIEW R-04)


@pytest.mark.parametrize(("user_id", "name", "role", "pin", "rules"), [
    ("S 9", "Name", Role.STUDENT, "1234", ["FR-04"]),
    ("S9", "  ", Role.STUDENT, "1234", ["FR-04"]),
    ("S9", "Name", "ADMIN", "1234", ["FR-04"]),
    ("", "", "ADMIN", "12", ["FR-04", "FR-04", "FR-04", "FR-01"]),
])
@verifies("FR-04", "FR-01", by="EP")
def test_it66_invalid_user_data_is_refused_with_every_problem(app, user_id, name, role, pin, rules):
    """ID with a space / empty name / role ADMIN / everything wrong => FR-04 (and FR-01) for each problem, no user"""
    assert refused(app.s.auth.register_user, app.manager, user_id, name, role, pin) == rules
    assert app.repos.users.get("S9") is None


@pytest.mark.parametrize(("change", "rules"), [
    ({"resource_id": "CAM 09"}, ["FR-05"]),
    ({"min_role": Role.LAB_MANAGER}, ["FR-05"]),
    ({"resource_id": " ", "name": "", "type": "TRUCK", "min_role": "BOSS"}, ["FR-05"] * 4),
])
@verifies("FR-05", by="EP")
def test_it67_invalid_resource_data_is_refused_with_every_problem(app, change, rules):
    """resource ID with a space / minimum role LAB_MANAGER / four wrong fields => one FR-05 per problem"""
    resource = make_resource("CAM-09")
    for field, value in change.items():
        setattr(resource, field, value)
    assert refused(app.s.catalog.add_resource, app.manager, resource) == rules


UNKNOWN = {
    "approve": (lambda app: app.s.reservations.approve(app.manager, 999), "FR-23"),
    "reject": (lambda app: app.s.reservations.reject(app.manager, 999, "a good reason"), "FR-23"),
    "check out": (lambda app: app.s.desk.check_out(app.manager, 999), "FR-25"),
    "record return": (lambda app: app.s.desk.record_return(app.manager, 999, Condition.OK), "FR-28"),
    "extend loan": (lambda app: app.s.desk.extend_loan(app.manager, 999, at("2026-12-01 14:00")), "FR-45"),
    "change status": (lambda app: app.s.catalog.change_status(app.manager, "NOPE", ResourceStatus.RETIRED), "FR-06"),
    "no session": (lambda app: app.s.reservations.my_reservations(None), "FR-01"),
}


@pytest.mark.parametrize("command", sorted(UNKNOWN))
@verifies("FR-23", "FR-25", "FR-28", "FR-45", "FR-06", "FR-01", by="EP")
def test_it68_unknown_numbers_and_missing_session_are_refused(app, command):
    """reservation #999 / resource NOPE in every desk command; command without a session => refused with its FR"""
    call, rule = UNKNOWN[command]
    assert refused(call, app) == [rule]
