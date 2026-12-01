"""APPLICATION LAYER: ONE SERVICE METHOD PER COMMAND (docs/03-DESIGN-MODELS.md, SECTION 6).

EVERY METHOD: CHECK THE ROLE (FR-03) -> ONE TRANSACTION (NFR-08) -> AUDIT EVERY STATUS CHANGE (FR-32).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from errs.clock import Clock
from errs.db import Database
from errs.domain import (
    CHECKOUT_GRACE,
    EARLY_CHECKOUT,
    FAILED_LOGIN_LIMIT,
    LOGIN_LOCK,
    MAX_EXTENSIONS,
    MAX_ROOM_LENGTH,
    MIN_REJECT_REASON,
    AuditEntry,
    Condition,
    DamageReport,
    IllegalTransition,
    Reservation,
    ReservationStatus,
    Resource,
    ResourceStatus,
    ResourceType,
    Role,
    RolePolicy,
    User,
)
from errs.repositories import (
    AuditRepository,
    DamageReportRepository,
    ReservationRepository,
    ResourceRepository,
    UserRepository,
)
from errs.rules import BookingContext, BookingRules, Violation, duration

PIN_FORMAT = re.compile(r"\d{4,6}")          # FR-01: 4-6 DIGITS
PBKDF2_ITERATIONS = 200_000                  # NFR-05: AT LEAST 100 000
BORROWERS = (Role.STUDENT, Role.STAFF)
MANAGER = (Role.LAB_MANAGER,)
EVERYONE = (Role.STUDENT, Role.STAFF, Role.LAB_MANAGER)


class Refused(Exception):
    """A COMMAND WAS REFUSED. CARRIES EVERY VIOLATED RULE WITH ITS ID (FR-18, NFR-04)."""

    def __init__(self, violations: list[Violation]) -> None:
        self.violations = list(violations)
        super().__init__("; ".join(str(v) for v in self.violations))

    @classmethod
    def one(cls, rule_id: str, message: str) -> Refused:
        return cls([Violation(rule_id, message)])


@dataclass(frozen=True)
class Session:
    user_id: str
    role: Role


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    label: str


def hash_pin(pin: str, salt_hex: str | None = None) -> tuple[str, str]:
    """NFR-05: SALTED PBKDF2-HMAC-SHA256. RETURNS (SALT, HASH) AS HEX."""
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return salt.hex(), digest.hex()


class BaseService:
    """LAYER SUPERTYPE: ROLE CHECK, TRANSACTION AND AUDIT LIVE HERE ONCE."""

    def __init__(self, db: Database, audit: AuditRepository, clock: Clock) -> None:
        self._db = db
        self._audit = audit
        self._clock = clock

    def _require(self, session: Session | None, *roles: Role) -> None:
        # FR-03 / NFR-06: CHECKED IN THE SERVICE, NOT ONLY HIDDEN IN THE MENU
        if session is None:
            raise Refused.one("FR-01", "log in first")
        if session.role not in roles:
            raise Refused.one("FR-03", f"not allowed for role {session.role}")

    def _record(self, actor: str | None, old: str | None, new: str, *, reservation_id: int | None = None,
                resource_id: str | None = None, note: str | None = None) -> None:
        # FR-32: ONE ENTRY PER STATUS CHANGE (AND PER EXTENSION, V1.2), ACTOR NONE = SYSTEM
        self._audit.add(AuditEntry(self._clock.now(), str(new), actor, reservation_id, resource_id,
                                   None if old is None else str(old), note=note))

    def _move(self, r: Reservation, new: ReservationStatus, actor: str | None, rule_id: str) -> None:
        old = r.status
        try:
            r.move_to(new)
        except IllegalTransition:
            raise Refused.one(rule_id, f"reservation #{r.reservation_id} is {old}, it cannot become {new}") from None
        self._record(actor, old, new, reservation_id=r.reservation_id)


class AuthService(BaseService):
    def __init__(self, db: Database, audit: AuditRepository, clock: Clock, users: UserRepository) -> None:
        super().__init__(db, audit, clock)
        self._users = users

    def login(self, user_id: str, pin: str) -> Session:
        # THE FAILURE COUNTER MUST BE SAVED EVEN WHEN THE LOGIN IS REFUSED, SO WE RAISE AFTER THE COMMIT
        refusal: Refused | None = None
        with self._db.transaction():
            now = self._clock.now()
            user = self._users.get(user_id.strip())
            if user is None:
                refusal = Refused.one("FR-01", "invalid user ID or PIN")
            elif user.locked_until is not None and now < user.locked_until:
                refusal = Refused.one("FR-02", f"locked until {user.locked_until:%H:%M}")
            elif not self._verify_pin(user, pin):
                user.failed_logins += 1
                if user.failed_logins >= FAILED_LOGIN_LIMIT:          # BR-09
                    user.locked_until, user.failed_logins = now + LOGIN_LOCK, 0
                self._users.save_login_state(user)
                refusal = Refused.one("FR-01", "invalid user ID or PIN")   # SAME TEXT: NO HINT WHICH PART
            else:
                user.failed_logins, user.locked_until = 0, None
                self._users.save_login_state(user)
        if refusal is not None:
            raise refusal
        return Session(user.user_id, user.role)

    def register_user(self, session: Session, user_id: str, full_name: str, role: Role, pin: str) -> User:
        self._require(session, *MANAGER)                         # FR-04
        return self._create_user(user_id, full_name, role, pin)

    def has_users(self) -> bool:
        return self._users.count() > 0

    def bootstrap_manager(self, user_id: str, full_name: str, pin: str) -> User:
        """FIRST START ONLY (A-08): THE FIRST ACCOUNT IS A LAB MANAGER AND NEEDS NO SESSION."""
        if self.has_users():
            raise Refused.one("FR-04", "users already exist; ask the Lab Manager for an account")
        return self._create_user(user_id, full_name, Role.LAB_MANAGER, pin)

    def _create_user(self, user_id: str, full_name: str, role: Role, pin: str) -> User:
        user_id, full_name = user_id.strip(), full_name.strip()
        problems = []
        if not user_id or " " in user_id:
            problems.append(Violation("FR-04", "user ID must be one word"))
        if not full_name:
            problems.append(Violation("FR-04", "full name is required"))
        if role not in set(Role):
            problems.append(Violation("FR-04", "role must be STUDENT, STAFF or LAB_MANAGER"))
        if not PIN_FORMAT.fullmatch(pin):
            problems.append(Violation("FR-01", "PIN must have 4-6 digits"))
        if problems:
            raise Refused(problems)
        with self._db.transaction():
            if self._users.get(user_id) is not None:
                raise Refused.one("FR-04", "user ID already exists")
            salt, digest = hash_pin(pin)
            user = User(user_id, full_name, Role(role), salt, digest)
            self._users.add(user)
        return user

    @staticmethod
    def _verify_pin(user: User, pin: str) -> bool:
        _, digest = hash_pin(pin, user.pin_salt)
        return hmac.compare_digest(digest, user.pin_hash)


class CatalogService(BaseService):
    def __init__(self, db: Database, audit: AuditRepository, clock: Clock, resources: ResourceRepository,
                 reservations: ReservationRepository) -> None:
        super().__init__(db, audit, clock)
        self._resources = resources
        self._reservations = reservations

    def list_resources(self, session: Session, type: ResourceType | None = None, category: str | None = None,
                       status: ResourceStatus | None = None) -> list[Resource]:
        self._require(session, *EVERYONE)                        # FR-07
        return self._resources.list(type, category, status)

    def schedule(self, session: Session, resource_id: str, day: date) -> list[Slot]:
        self._require(session, *EVERYONE)                        # FR-08
        if self._resources.get(resource_id) is None:
            raise Refused.one("FR-08", f"unknown resource {resource_id}")
        start = datetime.combine(day, time.min)
        slots = []
        for r in self._reservations.blocking(resource_id, start, start + timedelta(days=1)):
            if session.role is Role.LAB_MANAGER:
                label = f"{r.user_id} ({r.status})"
            elif r.user_id == session.user_id:
                label = f"your reservation ({r.status})"
            else:
                label = "Busy"                                   # NFR-07: NO OTHER NAMES
            slots.append(Slot(r.start, r.end, label))
        return slots

    def add_resource(self, session: Session, resource: Resource) -> None:
        self._require(session, *MANAGER)                         # FR-05, FR-06
        problems = []
        if not resource.resource_id.strip() or " " in resource.resource_id.strip():
            problems.append(Violation("FR-05", "resource ID must be one word"))
        if not resource.name.strip():
            problems.append(Violation("FR-05", "name is required"))
        if resource.type not in set(ResourceType):
            problems.append(Violation("FR-05", "type must be EQUIPMENT or ROOM"))
        if resource.min_role not in (Role.STUDENT, Role.STAFF):
            problems.append(Violation("FR-05", "minimum role must be STUDENT or STAFF"))
        if problems:
            raise Refused(problems)
        with self._db.transaction():
            if self._resources.get(resource.resource_id) is not None:
                raise Refused.one("FR-05", "resource ID already exists")
            resource.status = ResourceStatus.AVAILABLE
            self._resources.add(resource)
            self._record(session.user_id, None, resource.status, resource_id=resource.resource_id)

    def change_status(self, session: Session, resource_id: str, status: ResourceStatus) -> int:
        """FR-06 + FR-30. RETURNS THE NUMBER OF RESERVATIONS THAT WERE CANCELLED."""
        self._require(session, *MANAGER)
        status = ResourceStatus(status)
        with self._db.transaction():
            resource = self._resources.get(resource_id)
            if resource is None:
                raise Refused.one("FR-06", f"unknown resource {resource_id}")
            if resource.status is ResourceStatus.RETIRED:
                raise Refused.one("FR-06", "RETIRED is final")
            if resource.status is status:
                raise Refused.one("FR-06", f"resource is already {status}")
            self._resources.set_status(resource_id, status)
            self._record(session.user_id, resource.status, status, resource_id=resource_id)
            cancelled = 0
            if status is not ResourceStatus.AVAILABLE:
                for r in self._reservations.not_started(resource_id, self._clock.now()):
                    self._move(r, ReservationStatus.CANCELLED, session.user_id, "FR-30")
                    r.status_reason = "resource unavailable"
                    self._reservations.update(r)
                    cancelled += 1
        return cancelled


class ReservationService(BaseService):
    def __init__(self, db: Database, audit: AuditRepository, clock: Clock, reservations: ReservationRepository,
                 resources: ResourceRepository, users: UserRepository, rules: BookingRules | None = None) -> None:
        super().__init__(db, audit, clock)
        self._reservations = reservations
        self._resources = resources
        self._users = users
        self._rules = rules or BookingRules()

    def request(self, session: Session, resource_id: str, start: datetime, end: datetime) -> Reservation:
        self._require(session, *BORROWERS)                       # FR-09, A-06
        with self._db.transaction():
            now = self._clock.now()
            user = self._users.get(session.user_id)
            resource = self._resources.get(resource_id)
            if resource is None:
                raise Refused.one("FR-09", f"unknown resource {resource_id}")
            policy = RolePolicy.for_role(user.role)
            ctx = BookingContext(user, resource, start, end, now, policy,
                                 self._reservations.active_count(user.user_id),
                                 self._reservations.blocking(resource_id, start, end),
                                 self._reservations.last_late_return(user.user_id))
            violations = self._rules.check(ctx)
            if violations:
                raise Refused(violations)                        # FR-18: ALL OF THEM
            status = ReservationStatus.PENDING if policy.needs_approval(resource) else ReservationStatus.APPROVED
            r = Reservation(user.user_id, resource_id, start, end, status, now)     # FR-17
            self._reservations.add(r)
            self._record(user.user_id, None, status, reservation_id=r.reservation_id)
        return r

    def cancel(self, session: Session, reservation_id: int) -> Reservation:
        self._require(session, *BORROWERS)                       # FR-19
        with self._db.transaction():
            r = self._reservations.get(reservation_id)
            if r is None or r.user_id != session.user_id:
                raise Refused.one("FR-19", "not your reservation")
            if r.status not in (ReservationStatus.PENDING, ReservationStatus.APPROVED):
                raise Refused.one("FR-19", f"a {r.status} reservation cannot be cancelled")
            if self._clock.now() >= r.start:
                raise Refused.one("FR-19", "the reservation has already started")
            self._move(r, ReservationStatus.CANCELLED, session.user_id, "FR-19")
            r.status_reason = "cancelled by the owner"
            self._reservations.update(r)
        return r

    def my_reservations(self, session: Session) -> list[Reservation]:
        self._require(session, *BORROWERS)                       # FR-20, NFR-07: ONLY OWN ROWS
        return self._reservations.by_user(session.user_id)

    def pending(self, session: Session) -> list[Reservation]:
        self._require(session, *MANAGER)                         # FR-22
        return self._reservations.pending()

    def approve(self, session: Session, reservation_id: int) -> Reservation:
        self._require(session, *MANAGER)                         # FR-23
        with self._db.transaction():
            r = self._get(reservation_id, "FR-23")
            self._move(r, ReservationStatus.APPROVED, session.user_id, "FR-23")
            r.decided_by, r.decided_at = session.user_id, self._clock.now()
            self._reservations.update(r)
        return r

    def reject(self, session: Session, reservation_id: int, reason: str) -> Reservation:
        self._require(session, *MANAGER)                         # FR-23
        reason = reason.strip()
        if len(reason) < MIN_REJECT_REASON:
            raise Refused.one("FR-23", f"reason needs at least {MIN_REJECT_REASON} characters")
        with self._db.transaction():
            r = self._get(reservation_id, "FR-23")
            self._move(r, ReservationStatus.REJECTED, session.user_id, "FR-23")
            r.decided_by, r.decided_at, r.status_reason = session.user_id, self._clock.now(), reason
            self._reservations.update(r)
        return r

    def _get(self, reservation_id: int, rule_id: str) -> Reservation:
        r = self._reservations.get(reservation_id)
        if r is None:
            raise Refused.one(rule_id, f"unknown reservation #{reservation_id}")
        return r


class DeskService(BaseService):
    def __init__(self, db: Database, audit: AuditRepository, clock: Clock, reservations: ReservationRepository,
                 resources: ResourceRepository, damages: DamageReportRepository, catalog: CatalogService,
                 users: UserRepository) -> None:
        super().__init__(db, audit, clock)
        self._reservations = reservations
        self._resources = resources
        self._damages = damages
        self._catalog = catalog
        self._users = users                     # CR-01: THE LENGTH LIMIT DEPENDS ON THE BORROWER'S ROLE

    def check_out(self, session: Session, reservation_id: int) -> Reservation:
        self._require(session, *MANAGER)                         # FR-25
        with self._db.transaction():
            now = self._clock.now()
            r = self._reservations.get(reservation_id)
            if r is None:
                raise Refused.one("FR-25", f"unknown reservation #{reservation_id}")
            if r.status is not ReservationStatus.APPROVED:
                raise Refused.one("FR-25", f"reservation #{reservation_id} is {r.status}, not APPROVED")
            if now < r.start - EARLY_CHECKOUT:
                raise Refused.one("BR-10", f"too early: check-out from {r.start - EARLY_CHECKOUT:%H:%M}")
            if now > r.start + CHECKOUT_GRACE:
                raise Refused.one("BR-07", f"too late: check-out was possible until {r.start + CHECKOUT_GRACE:%H:%M}")
            resource = self._resources.get(r.resource_id)
            if resource.status is not ResourceStatus.AVAILABLE:
                raise Refused.one("FR-25", f"resource is {resource.status}")
            loan = self._reservations.on_loan(r.resource_id)
            if loan is not None:
                raise Refused.one("FR-25", f"item still on loan (reservation #{loan.reservation_id})")
            self._move(r, ReservationStatus.CHECKED_OUT, session.user_id, "FR-25")
            r.checked_out_at = now
            self._reservations.update(r)
        return r

    def record_return(self, session: Session, reservation_id: int, condition: Condition,
                      description: str | None = None) -> Reservation:
        self._require(session, *MANAGER)                         # FR-28, FR-29
        condition = Condition(condition)
        description = (description or "").strip()
        with self._db.transaction():
            r = self._reservations.get(reservation_id)
            if r is None:
                raise Refused.one("FR-28", f"unknown reservation #{reservation_id}")
            if r.status not in (ReservationStatus.CHECKED_OUT, ReservationStatus.OVERDUE):
                raise Refused.one("FR-28", f"reservation #{reservation_id} is {r.status}, not on loan")
            if condition is Condition.DAMAGED and not description:
                raise Refused.one("FR-29", "a damage description is required")
            now = self._clock.now()
            self._move(r, ReservationStatus.RETURNED, session.user_id, "FR-28")
            r.returned_at, r.return_condition = now, condition
            self._reservations.update(r)
            if condition is Condition.DAMAGED:
                self._damages.add(DamageReport(r.reservation_id, session.user_id, description, now))
                if self._resources.get(r.resource_id).status is ResourceStatus.AVAILABLE:
                    # FR-29 + FR-30 IN ONE PLACE: CatalogService CANCELS THE FUTURE RESERVATIONS
                    self._catalog.change_status(session, r.resource_id, ResourceStatus.MAINTENANCE)
        return r


    def extend_loan(self, session: Session, reservation_id: int, new_end: datetime) -> Reservation:
        """FR-45 (CR-01): ONE LATER END FOR A CHECKED_OUT LOAN, WITHIN THE LENGTH LIMIT, IF THE ITEM IS FREE."""
        self._require(session, *MANAGER)
        with self._db.transaction():
            r = self._reservations.get(reservation_id)
            if r is None:
                raise Refused.one("FR-45", f"unknown reservation #{reservation_id}")
            if r.status is not ReservationStatus.CHECKED_OUT:
                raise Refused.one("FR-45", f"only a CHECKED_OUT loan can be extended, #{reservation_id} is {r.status}")
            if r.extended_at is not None:
                raise Refused.one("BR-11", f"a loan can be extended only {MAX_EXTENSIONS} time")
            if new_end <= r.end:
                raise Refused.one("FR-45", f"the new end must be later than {r.end:%d.%m %H:%M}")
            policy = RolePolicy.for_role(self._users.get(r.user_id).role)
            resource = self._resources.get(r.resource_id)
            if resource.type is ResourceType.ROOM:
                rule_id, limit = "BR-04", MAX_ROOM_LENGTH
            else:
                rule_id, limit = "BR-05", policy.max_equipment_length
            problems = []
            if new_end - r.start > limit:
                problems.append(Violation(rule_id, f"maximum length is {duration(limit)} "
                                                   f"(latest end {r.start + limit:%d.%m %H:%M})"))
            busy = self._reservations.blocking(r.resource_id, r.end, new_end)
            if busy:
                problems.append(Violation("FR-10", f"the resource is booked from {busy[0].start:%d.%m %H:%M}"))
            if problems:
                raise Refused(problems)
            old_end = r.end
            r.end, r.extended_at = new_end, self._clock.now()
            self._reservations.update(r)
            self._record(session.user_id, r.status, r.status, reservation_id=r.reservation_id,
                         note=f"end {old_end:%d.%m %H:%M} -> {new_end:%d.%m %H:%M}")
        return r

class StatusUpdater(BaseService):
    """UC-09: RUNS BEFORE EVERY COMMAND (FR-31). ACTOR = SYSTEM."""

    def __init__(self, db: Database, audit: AuditRepository, clock: Clock,
                 reservations: ReservationRepository) -> None:
        super().__init__(db, audit, clock)
        self._reservations = reservations

    def apply(self) -> int:
        changes = 0
        with self._db.transaction():
            now = self._clock.now()
            for finder, new_status, rule_id in (
                (self._reservations.to_expire, ReservationStatus.EXPIRED, "FR-24"),
                (self._reservations.to_no_show, ReservationStatus.NO_SHOW, "FR-26"),
                (self._reservations.to_overdue, ReservationStatus.OVERDUE, "FR-27"),
            ):
                for r in finder(now):
                    self._move(r, new_status, None, rule_id)
                    self._reservations.update(r)
                    changes += 1
        return changes


class AuditService(BaseService):
    def history(self, session: Session, reservation_id: int | None = None,
                resource_id: str | None = None) -> list[AuditEntry]:
        self._require(session, *MANAGER)                         # FR-33
        if (reservation_id is None) == (resource_id is None):
            raise Refused.one("FR-33", "give either a reservation ID or a resource ID")
        if reservation_id is not None:
            return self._audit.for_reservation(reservation_id)
        return self._audit.for_resource(resource_id)


@dataclass
class Services:
    """WIRING: ONE DATABASE, ONE CLOCK, ALL SERVICES (USED BY THE CONSOLE AND BY THE TESTS)."""

    auth: AuthService
    catalog: CatalogService
    reservations: ReservationService
    desk: DeskService
    updater: StatusUpdater
    audit: AuditService
    clock: Clock

    @classmethod
    def create(cls, db: Database, clock: Clock) -> Services:
        users, resources = UserRepository(db), ResourceRepository(db)
        reservations, damages, audit = ReservationRepository(db), DamageReportRepository(db), AuditRepository(db)
        catalog = CatalogService(db, audit, clock, resources, reservations)
        return cls(
            auth=AuthService(db, audit, clock, users),
            catalog=catalog,
            reservations=ReservationService(db, audit, clock, reservations, resources, users),
            desk=DeskService(db, audit, clock, reservations, resources, damages, catalog, users),
            updater=StatusUpdater(db, audit, clock, reservations),
            audit=AuditService(db, audit, clock),
            clock=clock,
        )
