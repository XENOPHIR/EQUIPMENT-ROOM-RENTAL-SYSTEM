"""SMALL BUILDERS FOR TEST DATA. TIMES ARE WRITTEN LIKE IN THE SPEC: '2026-12-07 10:00'."""

from datetime import datetime

from errs.domain import Reservation, ReservationStatus, Resource, ResourceType, Role, User


def at(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


def make_user(user_id: str = "S1001", role: Role = Role.STUDENT, name: str = "Test User") -> User:
    return User(user_id, name, role, pin_salt="00", pin_hash="00")


def make_resource(resource_id: str = "CAM-01", type: ResourceType = ResourceType.EQUIPMENT,
                  requires_approval: bool = True, min_role: Role = Role.STUDENT,
                  category: str = "Camera") -> Resource:
    return Resource(resource_id, f"Item {resource_id}", type, category, "Lab 3-12", requires_approval, min_role)


def make_reservation(start: str, end: str, status: ReservationStatus = ReservationStatus.APPROVED,
                     user_id: str = "S1001", resource_id: str = "CAM-01",
                     created: str = "2026-12-01 09:00") -> Reservation:
    return Reservation(user_id, resource_id, at(start), at(end), status, at(created))


def verifies(*requirements: str, by: str):
    """TRACEABILITY: WHICH REQUIREMENTS A TEST VERIFIES AND WITH WHICH DESIGN TECHNIQUE."""
    import pytest

    def mark(test):
        return pytest.mark.technique(by)(pytest.mark.req(*requirements)(test))

    return mark
