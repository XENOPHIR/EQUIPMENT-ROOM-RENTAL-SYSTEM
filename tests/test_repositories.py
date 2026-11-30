"""INTEGRATION TESTS - REPOSITORIES ON A REAL (IN-MEMORY) SQLITE DATABASE.

TECHNIQUES: BOUNDARY VALUES ON EVERY TIME RULE, EQUIVALENCE CLASSES OF STATUSES.
"""

import sqlite3

import pytest

from errs.domain import AuditEntry, Condition, DamageReport, ResourceStatus, ResourceType, Role
from errs.domain import ReservationStatus as S

from helpers import at, make_reservation, make_user


def test_it01_user_is_stored_and_read_back(seeded):
    user = seeded.users.get("S1001")
    assert user.full_name == "Aysel Student"
    assert user.role is Role.STUDENT
    user.failed_logins, user.locked_until = 3, at("2026-12-07 10:05")
    seeded.users.save_login_state(user)
    again = seeded.users.get("S1001")
    assert (again.failed_logins, again.locked_until) == (3, at("2026-12-07 10:05"))
    assert seeded.users.get("NOBODY") is None


def test_it02_database_refuses_an_unknown_role(repos):
    bad = make_user("X1")
    bad.role = "ADMIN"
    with pytest.raises(sqlite3.IntegrityError):
        repos.users.add(bad)


def test_it03_database_refuses_end_before_start(seeded):
    with pytest.raises(sqlite3.IntegrityError):
        seeded.reservations.add(make_reservation("2026-12-07 12:00", "2026-12-07 10:00"))
    with pytest.raises(sqlite3.IntegrityError):
        seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 10:00"))


def test_it04_blocking_uses_half_open_intervals(seeded):
    # FR-10 + SPEC 4.1, BOUNDARY VALUES AROUND 10:00-12:00
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00"))
    blocking = seeded.reservations.blocking
    assert blocking("CAM-01", at("2026-12-07 09:00"), at("2026-12-07 10:00")) == []
    assert blocking("CAM-01", at("2026-12-07 12:00"), at("2026-12-07 13:00")) == []
    assert len(blocking("CAM-01", at("2026-12-07 09:00"), at("2026-12-07 10:01"))) == 1
    assert len(blocking("CAM-01", at("2026-12-07 11:59"), at("2026-12-07 13:00"))) == 1
    assert blocking("R-204", at("2026-12-07 10:00"), at("2026-12-07 12:00")) == []   # OTHER RESOURCE


@pytest.mark.parametrize(("status", "blocks"), [
    (S.PENDING, True), (S.APPROVED, True), (S.CHECKED_OUT, True), (S.OVERDUE, True),
    (S.REJECTED, False), (S.CANCELLED, False), (S.EXPIRED, False), (S.NO_SHOW, False), (S.RETURNED, False),
])
def test_it05_only_active_reservations_block_and_count(seeded, status, blocks):
    # FR-10 AND BR-06 USE THE SAME FOUR ACTIVE STATUSES
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", status))
    found = seeded.reservations.blocking("CAM-01", at("2026-12-07 11:00"), at("2026-12-07 11:30"))
    assert (len(found) == 1) is blocks
    assert seeded.reservations.active_count("S1001") == (1 if blocks else 0)


def test_it06_to_expire_boundary(seeded):
    # AC-24.1: START 10:00 -> STILL PENDING AT 09:59, EXPIRED AT 10:00
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.PENDING))
    assert seeded.reservations.to_expire(at("2026-12-07 09:59")) == []
    assert len(seeded.reservations.to_expire(at("2026-12-07 10:00"))) == 1


def test_it07_to_no_show_boundary(seeded):
    # AC-26.1: START 10:00 -> APPROVED AT 10:30, NO_SHOW AT 10:31
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 14:00", S.APPROVED))
    assert seeded.reservations.to_no_show(at("2026-12-07 10:30")) == []
    assert len(seeded.reservations.to_no_show(at("2026-12-07 10:31"))) == 1


def test_it08_to_overdue_boundary(seeded):
    # AC-27.1: END 12:00 -> CHECKED_OUT AT 12:00, OVERDUE AT 12:01
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.CHECKED_OUT))
    assert seeded.reservations.to_overdue(at("2026-12-07 12:00")) == []
    assert len(seeded.reservations.to_overdue(at("2026-12-07 12:01"))) == 1


def test_it09_not_started_returns_only_future_pending_and_approved(seeded):
    # FR-30: ONLY RESERVATIONS THAT HAVE NOT STARTED ARE CANCELLED
    add = seeded.reservations.add
    add(make_reservation("2026-12-07 09:00", "2026-12-07 11:00", S.CHECKED_OUT))   # ON LOAN, KEEP
    add(make_reservation("2026-12-07 10:00", "2026-12-07 11:00", S.APPROVED))      # STARTS NOW, KEEP
    add(make_reservation("2026-12-07 10:01", "2026-12-07 11:00", S.APPROVED, user_id="T2001"))
    add(make_reservation("2026-12-08 10:00", "2026-12-08 11:00", S.PENDING))
    add(make_reservation("2026-12-09 10:00", "2026-12-09 11:00", S.CANCELLED))
    found = seeded.reservations.not_started("CAM-01", at("2026-12-07 10:00"))
    assert [(r.start, r.status) for r in found] == [
        (at("2026-12-07 10:01"), S.APPROVED),
        (at("2026-12-08 10:00"), S.PENDING),
    ]


def test_it10_on_loan_finds_the_borrower_who_still_has_the_item(seeded):
    # FR-25 V1.1 / AC-25.3
    assert seeded.reservations.on_loan("CAM-01") is None
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.OVERDUE))
    seeded.reservations.add(make_reservation("2026-12-07 12:00", "2026-12-07 13:00", S.APPROVED, "T2001"))
    loan = seeded.reservations.on_loan("CAM-01")
    assert loan.status is S.OVERDUE and loan.user_id == "S1001"


def test_it11_last_late_return(seeded):
    # FR-21: ONLY RETURNS AFTER THE END COUNT, THE LATEST ONE WINS
    on_time = make_reservation("2026-12-01 10:00", "2026-12-01 12:00", S.RETURNED)
    on_time.returned_at = at("2026-12-01 12:00")
    late_1 = make_reservation("2026-12-02 10:00", "2026-12-02 12:00", S.RETURNED)
    late_1.returned_at = at("2026-12-02 12:30")
    late_2 = make_reservation("2026-12-03 10:00", "2026-12-03 12:00", S.RETURNED)
    late_2.returned_at = at("2026-12-03 15:00")
    for r in (on_time, late_1, late_2):
        seeded.reservations.add(r)
    assert seeded.reservations.last_late_return("S1001") == at("2026-12-03 15:00")
    assert seeded.reservations.last_late_return("T2001") is None


def test_it12_failed_command_leaves_the_database_unchanged(seeded):
    # NFR-08: ONE TRANSACTION PER COMMAND
    with pytest.raises(RuntimeError), seeded.db.transaction():
        seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00"))
        seeded.resources.set_status("CAM-01", ResourceStatus.MAINTENANCE)
        raise RuntimeError("command failed half way")
    assert seeded.reservations.by_user("S1001") == []
    assert seeded.resources.get("CAM-01").status is ResourceStatus.AVAILABLE


def test_it13_nested_failure_rolls_back_only_the_inner_part(seeded):
    # DESIGN 6.2: record_return() CALLS change_status() INSIDE ITS TRANSACTION
    with seeded.db.transaction():
        seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00"))
        with pytest.raises(RuntimeError), seeded.db.transaction():
            seeded.resources.set_status("CAM-01", ResourceStatus.MAINTENANCE)
            raise RuntimeError("inner part failed")
    assert len(seeded.reservations.by_user("S1001")) == 1
    assert seeded.resources.get("CAM-01").status is ResourceStatus.AVAILABLE


def test_it14_audit_entry_must_be_about_exactly_one_thing(seeded):
    rid = seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00"))
    with pytest.raises(sqlite3.IntegrityError):
        seeded.audit.add(AuditEntry(at("2026-12-07 09:00"), "APPROVED"))
    with pytest.raises(sqlite3.IntegrityError):
        seeded.audit.add(AuditEntry(at("2026-12-07 09:00"), "APPROVED", reservation_id=rid, resource_id="CAM-01"))
    seeded.audit.add(AuditEntry(at("2026-12-07 09:00"), "APPROVED", "S1001", reservation_id=rid))
    seeded.audit.add(AuditEntry(at("2026-12-07 10:31"), "NO_SHOW", None, rid, old_status="APPROVED"))
    history = seeded.audit.for_reservation(rid)
    assert [(e.actor, e.old_status, e.new_status) for e in history] == [
        ("S1001", None, "APPROVED"),
        ("SYSTEM", "APPROVED", "NO_SHOW"),
    ]


def test_it15_audit_log_is_append_only(seeded):
    # NFR-11: EVEN HAND-WRITTEN SQL CANNOT CHANGE OR DELETE AN ENTRY
    seeded.audit.add(AuditEntry(at("2026-12-07 09:00"), "MAINTENANCE", "M3001", resource_id="CAM-01",
                                old_status="AVAILABLE"))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        seeded.db.conn.execute("UPDATE audit_log SET new_status = 'AVAILABLE'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        seeded.db.conn.execute("DELETE FROM audit_log")
    assert len(seeded.audit.for_resource("CAM-01")) == 1


def test_it16_one_damage_report_per_reservation(seeded):
    # FR-29
    rid = seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.RETURNED))
    seeded.damages.add(DamageReport(rid, "M3001", "lens cracked", at("2026-12-07 12:10")))
    assert seeded.damages.for_reservation(rid).description == "lens cracked"
    with pytest.raises(sqlite3.IntegrityError):
        seeded.damages.add(DamageReport(rid, "M3001", "second report", at("2026-12-07 12:20")))
    with pytest.raises(sqlite3.IntegrityError):
        seeded.damages.add(DamageReport(rid, "M3001", "   ", at("2026-12-07 12:20")))


def test_it17_resource_filters(seeded):
    # FR-07: TYPE, CATEGORY (ANY CASE) AND STATUS, EACH OPTIONAL
    seeded.resources.set_status("R-204", ResourceStatus.MAINTENANCE)
    ids = lambda items: [r.resource_id for r in items]  # noqa: E731
    assert ids(seeded.resources.list()) == ["CAM-01", "R-204"]
    assert ids(seeded.resources.list(type=ResourceType.ROOM)) == ["R-204"]
    assert ids(seeded.resources.list(category="camera")) == ["CAM-01"]
    assert ids(seeded.resources.list(status=ResourceStatus.AVAILABLE)) == ["CAM-01"]
    assert seeded.resources.list(type=ResourceType.ROOM, status=ResourceStatus.AVAILABLE) == []


def test_it18_update_stores_every_lifecycle_field(seeded):
    r = make_reservation("2026-12-07 10:00", "2026-12-07 12:00", S.APPROVED)
    seeded.reservations.add(r)
    r.move_to(S.CHECKED_OUT)
    r.checked_out_at = at("2026-12-07 09:50")
    r.move_to(S.RETURNED)
    r.returned_at, r.return_condition = at("2026-12-07 12:05"), Condition.DAMAGED
    seeded.reservations.update(r)
    back = seeded.reservations.get(r.reservation_id)
    assert back == r
    assert back.is_late()


def test_it19_pending_list_is_ordered_by_start(seeded):
    # FR-22
    seeded.reservations.add(make_reservation("2026-12-09 10:00", "2026-12-09 11:00", S.PENDING))
    seeded.reservations.add(make_reservation("2026-12-08 10:00", "2026-12-08 11:00", S.PENDING, "T2001"))
    seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 11:00", S.APPROVED))
    starts = [r.start for r in seeded.reservations.pending()]
    assert starts == [at("2026-12-08 10:00"), at("2026-12-09 10:00")]


def test_it20_unknown_foreign_keys_are_refused(seeded):
    with pytest.raises(sqlite3.IntegrityError):
        seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", user_id="NOBODY"))
    with pytest.raises(sqlite3.IntegrityError):
        seeded.reservations.add(make_reservation("2026-12-07 10:00", "2026-12-07 12:00", resource_id="NONE"))
