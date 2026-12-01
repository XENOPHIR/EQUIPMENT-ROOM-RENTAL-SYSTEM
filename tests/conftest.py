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


# ---- EVERY TEST CASE WITH ITS REQUIREMENTS AND RESULT -> JSON (USED BY tools/make_reports.py) ----

_CASES: dict[str, dict] = {}


def pytest_addoption(parser):
    parser.addoption("--results-json", default=None, help="write every test case with requirements and result here")


def pytest_collection_modifyitems(config, items):
    for item in items:
        req, technique = item.get_closest_marker("req"), item.get_closest_marker("technique")
        _CASES[item.nodeid] = {
            "file": item.path.name,
            "function": item.originalname,
            "case": item.callspec.id if hasattr(item, "callspec") else "",
            "requirements": list(req.args) if req else [],
            "technique": technique.args[0] if technique else "",
            "doc": " ".join((item.function.__doc__ or "").split()),
            "outcome": "not run",
            "message": "",
        }


def pytest_runtest_logreport(report):
    case = _CASES.get(report.nodeid)
    if case is not None and (report.when == "call" or report.outcome != "passed"):
        case["outcome"] = report.outcome
        if report.failed:
            case["message"] = (report.longreprtext or "failed").strip().splitlines()[-1][:200]


def pytest_sessionfinish(session, exitstatus):
    target = session.config.getoption("--results-json")
    if target:
        import json
        import platform
        import sys
        from pathlib import Path

        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_text(json.dumps({"python": sys.version.split()[0], "platform": platform.system(),
                                            "cases": list(_CASES.values())}, indent=1), encoding="utf-8")
