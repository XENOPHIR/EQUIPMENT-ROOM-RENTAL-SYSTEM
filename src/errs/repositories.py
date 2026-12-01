"""REPOSITORIES: THE ONLY PLACE WITH SQL. THEY TAKE AND RETURN DOMAIN OBJECTS."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from errs.db import Database, from_db, to_db
from errs.domain import (
    ACTIVE_STATUSES,
    CHECKOUT_GRACE,
    ON_LOAN_STATUSES,
    AuditEntry,
    Condition,
    DamageReport,
    Reservation,
    ReservationStatus,
    Resource,
    ResourceStatus,
    ResourceType,
    Role,
    User,
)


def _marks(values) -> str:
    return ", ".join("?" for _ in values)


class Repository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def _one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self._db.conn.execute(sql, params).fetchone()

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self._db.conn.execute(sql, params).fetchall()


class UserRepository(Repository):
    def get(self, user_id: str) -> User | None:
        row = self._one("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return _user(row) if row else None

    def add(self, user: User) -> None:
        self._db.conn.execute(
            "INSERT INTO users (user_id, full_name, role, pin_salt, pin_hash, failed_logins, locked_until)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user.user_id, user.full_name, user.role, user.pin_salt, user.pin_hash,
             user.failed_logins, to_db(user.locked_until)),
        )

    def count(self) -> int:
        return self._one("SELECT COUNT(*) AS n FROM users")["n"]

    def save_login_state(self, user: User) -> None:
        self._db.conn.execute(
            "UPDATE users SET failed_logins = ?, locked_until = ? WHERE user_id = ?",
            (user.failed_logins, to_db(user.locked_until), user.user_id),
        )


class ResourceRepository(Repository):
    def get(self, resource_id: str) -> Resource | None:
        row = self._one("SELECT * FROM resources WHERE resource_id = ?", (resource_id,))
        return _resource(row) if row else None

    def add(self, resource: Resource) -> None:
        self._db.conn.execute(
            "INSERT INTO resources (resource_id, name, type, category, location, requires_approval,"
            " min_role, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (resource.resource_id, resource.name, resource.type, resource.category, resource.location,
             int(resource.requires_approval), resource.min_role, resource.status),
        )

    def list(self, type: ResourceType | None = None, category: str | None = None,
             status: ResourceStatus | None = None) -> list[Resource]:
        # FR-07: EVERY FILTER IS OPTIONAL
        where, params = [], []
        if type is not None:
            where.append("type = ?")
            params.append(type)
        if category is not None:
            where.append("lower(category) = lower(?)")
            params.append(category)
        if status is not None:
            where.append("status = ?")
            params.append(status)
        sql = "SELECT * FROM resources"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return [_resource(r) for r in self._all(sql + " ORDER BY resource_id", tuple(params))]

    def set_status(self, resource_id: str, status: ResourceStatus) -> None:
        self._db.conn.execute("UPDATE resources SET status = ? WHERE resource_id = ?", (status, resource_id))


class ReservationRepository(Repository):
    _ACTIVE = tuple(ACTIVE_STATUSES)
    _ON_LOAN = tuple(ON_LOAN_STATUSES)

    def get(self, reservation_id: int) -> Reservation | None:
        row = self._one("SELECT * FROM reservations WHERE reservation_id = ?", (reservation_id,))
        return _reservation(row) if row else None

    def add(self, r: Reservation) -> int:
        cur = self._db.conn.execute(
            "INSERT INTO reservations (user_id, resource_id, start_at, end_at, status, created_at,"
            " decided_by, decided_at, status_reason, checked_out_at, returned_at, return_condition, extended_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (r.user_id, r.resource_id, to_db(r.start), to_db(r.end), r.status, to_db(r.created_at),
             r.decided_by, to_db(r.decided_at), r.status_reason, to_db(r.checked_out_at),
             to_db(r.returned_at), r.return_condition, to_db(r.extended_at)),
        )
        r.reservation_id = cur.lastrowid
        return cur.lastrowid

    def update(self, r: Reservation) -> None:
        # FIELDS THAT CHANGE DURING THE LIFECYCLE; USER, RESOURCE AND START ARE FIXED, THE END ONLY BY FR-45
        self._db.conn.execute(
            "UPDATE reservations SET status = ?, decided_by = ?, decided_at = ?, status_reason = ?,"
            " checked_out_at = ?, returned_at = ?, return_condition = ?, end_at = ?, extended_at = ?"
            " WHERE reservation_id = ?",
            (r.status, r.decided_by, to_db(r.decided_at), r.status_reason, to_db(r.checked_out_at),
             to_db(r.returned_at), r.return_condition, to_db(r.end), to_db(r.extended_at), r.reservation_id),
        )

    def blocking(self, resource_id: str, start: datetime, end: datetime) -> list[Reservation]:
        # FR-10: ACTIVE RESERVATIONS OF THE RESOURCE THAT OVERLAP [START, END)
        rows = self._all(
            f"SELECT * FROM reservations WHERE resource_id = ? AND status IN ({_marks(self._ACTIVE)})"
            " AND start_at < ? AND end_at > ? ORDER BY start_at",
            (resource_id, *self._ACTIVE, to_db(end), to_db(start)),
        )
        return [_reservation(r) for r in rows]

    def active_count(self, user_id: str) -> int:
        # BR-06
        row = self._one(
            f"SELECT COUNT(*) AS n FROM reservations WHERE user_id = ? AND status IN ({_marks(self._ACTIVE)})",
            (user_id, *self._ACTIVE),
        )
        return row["n"]

    def by_user(self, user_id: str) -> list[Reservation]:
        # AC-20.1: NEWEST FIRST
        rows = self._all("SELECT * FROM reservations WHERE user_id = ? ORDER BY created_at DESC, reservation_id DESC",
                         (user_id,))
        return [_reservation(r) for r in rows]

    def pending(self) -> list[Reservation]:
        # FR-22: OLDEST START FIRST
        rows = self._all("SELECT * FROM reservations WHERE status = 'PENDING' ORDER BY start_at, reservation_id")
        return [_reservation(r) for r in rows]

    def to_expire(self, now: datetime) -> list[Reservation]:
        # FR-24: START <= NOW (REACHING THE START IS ENOUGH)
        rows = self._all("SELECT * FROM reservations WHERE status = 'PENDING' AND start_at <= ?", (to_db(now),))
        return [_reservation(r) for r in rows]

    def to_no_show(self, now: datetime) -> list[Reservation]:
        # FR-26: START + BR-07 < NOW, SAME AS START < NOW - BR-07
        rows = self._all("SELECT * FROM reservations WHERE status = 'APPROVED' AND start_at < ?",
                         (to_db(now - CHECKOUT_GRACE),))
        return [_reservation(r) for r in rows]

    def to_overdue(self, now: datetime) -> list[Reservation]:
        # FR-27: END < NOW
        rows = self._all("SELECT * FROM reservations WHERE status = 'CHECKED_OUT' AND end_at < ?", (to_db(now),))
        return [_reservation(r) for r in rows]

    def not_started(self, resource_id: str, now: datetime) -> list[Reservation]:
        # FR-30: PENDING / APPROVED WITH START AFTER NOW
        rows = self._all(
            "SELECT * FROM reservations WHERE resource_id = ? AND status IN ('PENDING', 'APPROVED')"
            " AND start_at > ? ORDER BY start_at",
            (resource_id, to_db(now)),
        )
        return [_reservation(r) for r in rows]

    def on_loan(self, resource_id: str) -> Reservation | None:
        # FR-25 V1.1: SOMEBODY STILL HAS THE ITEM
        row = self._one(
            f"SELECT * FROM reservations WHERE resource_id = ? AND status IN ({_marks(self._ON_LOAN)})"
            " ORDER BY start_at LIMIT 1",
            (resource_id, *self._ON_LOAN),
        )
        return _reservation(row) if row else None

    def last_late_return(self, user_id: str) -> datetime | None:
        # FR-21: LATEST RETURN AFTER THE END TIME
        row = self._one(
            "SELECT MAX(returned_at) AS t FROM reservations"
            " WHERE user_id = ? AND status = 'RETURNED' AND returned_at > end_at",
            (user_id,),
        )
        return from_db(row["t"])


class DamageReportRepository(Repository):
    def add(self, report: DamageReport) -> int:
        cur = self._db.conn.execute(
            "INSERT INTO damage_reports (reservation_id, reported_by, description, reported_at)"
            " VALUES (?, ?, ?, ?)",
            (report.reservation_id, report.reported_by, report.description, to_db(report.reported_at)),
        )
        report.report_id = cur.lastrowid
        return cur.lastrowid

    def for_reservation(self, reservation_id: int) -> DamageReport | None:
        row = self._one("SELECT * FROM damage_reports WHERE reservation_id = ?", (reservation_id,))
        if row is None:
            return None
        return DamageReport(row["reservation_id"], row["reported_by"], row["description"],
                            from_db(row["reported_at"]), row["report_id"])


class AuditRepository(Repository):
    """APPEND ONLY: NO UPDATE, NO DELETE (NFR-11, ALSO BLOCKED BY TRIGGERS IN schema.sql)."""

    def add(self, entry: AuditEntry) -> int:
        cur = self._db.conn.execute(
            "INSERT INTO audit_log (at, actor_id, reservation_id, resource_id, old_status, new_status, note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (to_db(entry.at), entry.actor_id, entry.reservation_id, entry.resource_id,
             entry.old_status, entry.new_status, entry.note),
        )
        entry.entry_id = cur.lastrowid
        return cur.lastrowid

    def for_reservation(self, reservation_id: int) -> list[AuditEntry]:
        return self._history("reservation_id", reservation_id)

    def for_resource(self, resource_id: str) -> list[AuditEntry]:
        return self._history("resource_id", resource_id)

    def _history(self, column: str, value) -> list[AuditEntry]:
        # THE COLUMN NAME GOES INTO THE SQL TEXT, SO ONLY THESE TWO ARE ALLOWED (REVIEW FINDING R-05)
        if column not in ("reservation_id", "resource_id"):
            raise ValueError(f"no audit history by {column}")
        rows = self._all(f"SELECT * FROM audit_log WHERE {column} = ? ORDER BY at, entry_id", (value,))
        return [AuditEntry(from_db(r["at"]), r["new_status"], r["actor_id"], r["reservation_id"],
                           r["resource_id"], r["old_status"], r["entry_id"], r["note"]) for r in rows]


# ROW -> OBJECT


def _user(row: sqlite3.Row) -> User:
    return User(row["user_id"], row["full_name"], Role(row["role"]), row["pin_salt"], row["pin_hash"],
                row["failed_logins"], from_db(row["locked_until"]))


def _resource(row: sqlite3.Row) -> Resource:
    return Resource(row["resource_id"], row["name"], ResourceType(row["type"]), row["category"],
                    row["location"], bool(row["requires_approval"]), Role(row["min_role"]),
                    ResourceStatus(row["status"]))


def _reservation(row: sqlite3.Row) -> Reservation:
    condition = row["return_condition"]
    return Reservation(
        user_id=row["user_id"],
        resource_id=row["resource_id"],
        start=from_db(row["start_at"]),
        end=from_db(row["end_at"]),
        status=ReservationStatus(row["status"]),
        created_at=from_db(row["created_at"]),
        reservation_id=row["reservation_id"],
        decided_by=row["decided_by"],
        decided_at=from_db(row["decided_at"]),
        status_reason=row["status_reason"],
        checked_out_at=from_db(row["checked_out_at"]),
        returned_at=from_db(row["returned_at"]),
        return_condition=Condition(condition) if condition else None,
        extended_at=from_db(row["extended_at"]),
    )
