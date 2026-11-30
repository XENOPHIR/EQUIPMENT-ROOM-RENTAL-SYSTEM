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
