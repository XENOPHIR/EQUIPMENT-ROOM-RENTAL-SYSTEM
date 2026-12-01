"""SHARED FIXTURES: A FRESH IN-MEMORY DATABASE FOR EVERY TEST."""

from types import SimpleNamespace

import pytest

from errs.db import Database
from errs.domain import ResourceType, Role
from errs.repositories import (
    AuditRepository,
    DamageReportRepository,
    ReservationRepository,
    ResourceRepository,
    UserRepository,
)

from helpers import make_resource, make_user


@pytest.fixture
def db():
    database = Database(":memory:")
    database.init_schema()
    yield database
    database.close()


@pytest.fixture
def repos(db):
    return SimpleNamespace(
        db=db,
        users=UserRepository(db),
        resources=ResourceRepository(db),
        reservations=ReservationRepository(db),
        damages=DamageReportRepository(db),
        audit=AuditRepository(db),
    )


@pytest.fixture
def seeded(repos):
    # ONE USER PER ROLE, ONE CAMERA (NEEDS APPROVAL), ONE ROOM (NO APPROVAL)
    repos.users.add(make_user("S1001", Role.STUDENT, "Aysel Student"))
    repos.users.add(make_user("T2001", Role.STAFF, "Rauf Staff"))
    repos.users.add(make_user("M3001", Role.LAB_MANAGER, "Leyla Manager"))
    repos.resources.add(make_resource("CAM-01"))
    repos.resources.add(make_resource("R-204", ResourceType.ROOM, requires_approval=False, category="Study room"))
    return repos


# ---- SERVICE LEVEL (INTEGRATION): REAL SQLITE IN MEMORY + FIXED CLOCK AT 01.12.2026 10:00 ----

PIN = "1234"


@pytest.fixture(scope="session")
def pin_hash():
    # PBKDF2 IS SLOW ON PURPOSE (NFR-05): HASH THE TEST PIN ONCE FOR THE WHOLE RUN
    from errs.services import hash_pin

    return hash_pin(PIN)


@pytest.fixture
def clock():
    from errs.clock import FixedClock

    from helpers import at

    return FixedClock(at("2026-12-01 10:00"))


@pytest.fixture
def app(db, clock, pin_hash):
    from errs.domain import User
    from errs.services import Services, Session

    services = Services.create(db, clock)
    repos = SimpleNamespace(users=UserRepository(db), resources=ResourceRepository(db),
                            reservations=ReservationRepository(db), damages=DamageReportRepository(db),
                            audit=AuditRepository(db))
    salt, digest = pin_hash
    for user_id, role, name in [("S1", Role.STUDENT, "Aysel Student"), ("S2", Role.STUDENT, "Kamran Student"),
                                ("T1", Role.STAFF, "Rauf Staff"), ("M1", Role.LAB_MANAGER, "Leyla Manager")]:
        repos.users.add(User(user_id, name, role, salt, digest))
    repos.resources.add(make_resource("CAM-01"))                                        # NEEDS APPROVAL
    repos.resources.add(make_resource("LAP-01", requires_approval=False, category="Laptop"))
    repos.resources.add(make_resource("OSC-01", min_role=Role.STAFF, category="Oscilloscope"))
    repos.resources.add(make_resource("R-204", ResourceType.ROOM, requires_approval=False, category="Study room"))
    return SimpleNamespace(
        s=services, db=db, clock=clock, repos=repos,
        student=Session("S1", Role.STUDENT), student2=Session("S2", Role.STUDENT),
        staff=Session("T1", Role.STAFF), manager=Session("M1", Role.LAB_MANAGER),
    )
