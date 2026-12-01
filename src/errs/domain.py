"""DOMAIN LAYER: ENUMS, ENTITIES, RULE VALUES AND THE RESERVATION LIFECYCLE.

NO SQLITE, NO RICH HERE (SEE docs/03-DESIGN-MODELS.md, SECTION 5).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class Role(StrEnum):
    STUDENT = "STUDENT"
    STAFF = "STAFF"
    LAB_MANAGER = "LAB_MANAGER"


class ResourceType(StrEnum):
    EQUIPMENT = "EQUIPMENT"
    ROOM = "ROOM"


class ResourceStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    MAINTENANCE = "MAINTENANCE"
    RETIRED = "RETIRED"


class ReservationStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    CHECKED_OUT = "CHECKED_OUT"
    NO_SHOW = "NO_SHOW"
    OVERDUE = "OVERDUE"
    RETURNED = "RETURNED"


class Condition(StrEnum):
    OK = "OK"
    DAMAGED = "DAMAGED"


# ACTIVE = COUNTS FOR BR-06 AND BLOCKS THE INTERVAL (FR-10)
ACTIVE_STATUSES = frozenset({
    ReservationStatus.PENDING,
    ReservationStatus.APPROVED,
    ReservationStatus.CHECKED_OUT,
    ReservationStatus.OVERDUE,
})

# ITEM IS PHYSICALLY WITH A BORROWER (FR-25 V1.1)
ON_LOAN_STATUSES = frozenset({ReservationStatus.CHECKED_OUT, ReservationStatus.OVERDUE})

# RULE VALUES THAT ARE THE SAME FOR EVERY ROLE (SPEC 4.1). ROLE LIMITS LIVE IN THE ROLE POLICIES.
LEAD_TIME = timedelta(minutes=60)          # BR-01
MIN_LENGTH = timedelta(minutes=30)         # BR-03
MAX_ROOM_LENGTH = timedelta(hours=4)       # BR-04
CHECKOUT_GRACE = timedelta(minutes=30)     # BR-07
FAILED_LOGIN_LIMIT = 3                     # BR-09
LOGIN_LOCK = timedelta(minutes=5)          # BR-09
EARLY_CHECKOUT = timedelta(minutes=15)     # BR-10
MIN_REJECT_REASON = 5                      # FR-23
MAX_EXTENSIONS = 1                         # BR-11 (CR-01)


class IllegalTransition(ValueError):
    """STATUS CHANGE THAT IS NOT IN THE TRANSITION TABLE (SERVICES SHOW IT AS A REFUSAL)."""


class ReservationLifecycle:
    """STATE MACHINE OF A RESERVATION AS ONE TABLE (DESIGN SECTION 3, T3 - T12)."""

    TRANSITIONS: dict[ReservationStatus, frozenset[ReservationStatus]] = {
        ReservationStatus.PENDING: frozenset({
            ReservationStatus.APPROVED,       # T3 FR-23
            ReservationStatus.REJECTED,       # T4 FR-23
            ReservationStatus.EXPIRED,        # T5 FR-24
            ReservationStatus.CANCELLED,      # T6 FR-19, FR-30
        }),
        ReservationStatus.APPROVED: frozenset({
            ReservationStatus.CHECKED_OUT,    # T7 FR-25
            ReservationStatus.NO_SHOW,        # T8 FR-26
            ReservationStatus.CANCELLED,      # T9 FR-19, FR-30
        }),
        ReservationStatus.CHECKED_OUT: frozenset({
            ReservationStatus.OVERDUE,        # T10 FR-27
            ReservationStatus.RETURNED,       # T11 FR-28
        }),
        ReservationStatus.OVERDUE: frozenset({
            ReservationStatus.RETURNED,       # T12 FR-28
        }),
        # TERMINAL STATES
        ReservationStatus.REJECTED: frozenset(),
        ReservationStatus.CANCELLED: frozenset(),
        ReservationStatus.EXPIRED: frozenset(),
        ReservationStatus.NO_SHOW: frozenset(),
        ReservationStatus.RETURNED: frozenset(),
    }

    @staticmethod
    def allowed(old: ReservationStatus, new: ReservationStatus) -> bool:
        return new in ReservationLifecycle.TRANSITIONS[old]

    @staticmethod
    def check(old: ReservationStatus, new: ReservationStatus) -> None:
        if not ReservationLifecycle.allowed(old, new):
            raise IllegalTransition(f"status {old} cannot change to {new}")


@dataclass
class User:
    user_id: str
    full_name: str
    role: Role
    pin_salt: str
    pin_hash: str
    failed_logins: int = 0
    locked_until: datetime | None = None


@dataclass
class Resource:
    resource_id: str
    name: str
    type: ResourceType
    category: str
    location: str
    requires_approval: bool
    min_role: Role
    status: ResourceStatus = ResourceStatus.AVAILABLE


@dataclass
class Reservation:
    user_id: str
    resource_id: str
    start: datetime
    end: datetime
    status: ReservationStatus
    created_at: datetime
    reservation_id: int | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    status_reason: str | None = None
    checked_out_at: datetime | None = None
    returned_at: datetime | None = None
    return_condition: Condition | None = None
    extended_at: datetime | None = None    # FR-45 (CR-01): WHEN THE LOAN WAS EXTENDED, NONE = NEVER

    def overlaps(self, start: datetime, end: datetime) -> bool:
        # [START, END): TOUCHING INTERVALS DO NOT OVERLAP (SPEC 4.1)
        return start < self.end and end > self.start

    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    def is_late(self) -> bool:
        return self.returned_at is not None and self.returned_at > self.end

    def move_to(self, new_status: ReservationStatus) -> None:
        ReservationLifecycle.check(self.status, new_status)
        self.status = new_status


@dataclass
class DamageReport:
    reservation_id: int
    reported_by: str
    description: str
    reported_at: datetime
    report_id: int | None = None


@dataclass
class AuditEntry:
    at: datetime
    new_status: str
    actor_id: str | None = None          # NONE = SYSTEM (UC-09)
    reservation_id: int | None = None
    resource_id: str | None = None
    old_status: str | None = None
    entry_id: int | None = None
    note: str | None = None                 # FR-32 V1.2: OLD AND NEW END OF AN EXTENSION

    @property
    def actor(self) -> str:
        return self.actor_id or "SYSTEM"


class RolePolicy(ABC):
    """STRATEGY: LIMITS THAT DEPEND ON THE ROLE OF THE REQUESTER (BR-02, BR-05, BR-06, BR-08, FR-15, FR-17)."""

    role: Role
    horizon: timedelta                     # BR-02
    max_equipment_length: timedelta        # BR-05
    max_active: int                        # BR-06
    late_return_block: timedelta | None    # BR-08 (NONE = NO BLOCK)

    @abstractmethod
    def may_book(self, resource: Resource) -> bool: ...

    @abstractmethod
    def needs_approval(self, resource: Resource) -> bool: ...

    def max_length(self, resource: Resource) -> tuple[str, timedelta]:
        # BR-04 FOR ROOMS, BR-05 (BY ROLE) FOR EQUIPMENT. ONE PLACE FOR FR-13 AND FR-45 (REVIEW FINDING R-01)
        if resource.type is ResourceType.ROOM:
            return "BR-04", MAX_ROOM_LENGTH
        return "BR-05", self.max_equipment_length

    @staticmethod
    def for_role(role: Role) -> RolePolicy:
        if role is Role.STUDENT:
            return StudentPolicy()
        if role is Role.STAFF:
            return StaffPolicy()
        # A-06: THE LAB MANAGER DOES NOT RESERVE
        raise ValueError(f"role {role} does not make reservations")


class StudentPolicy(RolePolicy):
    role = Role.STUDENT
    horizon = timedelta(days=14)
    max_equipment_length = timedelta(hours=72)
    max_active = 2
    late_return_block = timedelta(days=7)

    def may_book(self, resource: Resource) -> bool:
        return resource.min_role is Role.STUDENT              # FR-15

    def needs_approval(self, resource: Resource) -> bool:
        return resource.requires_approval                      # FR-17


class StaffPolicy(RolePolicy):
    role = Role.STAFF
    horizon = timedelta(days=30)
    max_equipment_length = timedelta(hours=168)
    max_active = 5
    late_return_block = None

    def may_book(self, resource: Resource) -> bool:
        return True

    def needs_approval(self, resource: Resource) -> bool:
        return False                                           # A-04: STAFF ARE PRIORITY USERS
