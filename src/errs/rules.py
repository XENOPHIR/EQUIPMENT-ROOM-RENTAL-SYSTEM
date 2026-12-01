"""BOOKING RULES: ONE SMALL OBJECT PER RULE. ALL RULES RUN, SO A REFUSAL LISTS EVERY VIOLATION (FR-18).

rule_id IS WHAT THE USER SEES (THE BR ID WHEN THERE IS ONE), requirement IS THE FR THE RULE IMPLEMENTS.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from errs.domain import (
    LEAD_TIME,
    MAX_ROOM_LENGTH,
    MIN_LENGTH,
    Reservation,
    Resource,
    ResourceStatus,
    ResourceType,
    RolePolicy,
    User,
)

TIME = "%d.%m.%Y %H:%M"


def duration(delta: timedelta) -> str:
    # "60 min", "4 h", "72 h", "4 h 30 min" - THE FORMAT USED IN THE ACCEPTANCE CRITERIA
    minutes = int(delta.total_seconds() // 60)
    if minutes <= 60:
        return f"{minutes} min"                 # BR-01 IS "60 MIN" IN THE SPEC, NOT "1 H"
    hours, rest = divmod(minutes, 60)
    return f"{hours} h" if rest == 0 else f"{hours} h {rest} min"


@dataclass(frozen=True)
class Violation:
    rule_id: str
    message: str

    def __str__(self) -> str:
        return f"{self.rule_id}: {self.message}"


@dataclass
class BookingContext:
    """EVERYTHING THE RULES NEED, COLLECTED ONCE BY THE SERVICE (SEQUENCE DIAGRAM UC-03)."""

    user: User
    resource: Resource
    start: datetime
    end: datetime
    now: datetime
    policy: RolePolicy
    active_count: int
    blocking: list[Reservation]
    last_late_return: datetime | None


class Rule(Protocol):
    rule_id: str
    requirement: str

    def check(self, ctx: BookingContext) -> Violation | None: ...


class ResourceAvailable:
    rule_id = requirement = "FR-16"

    def check(self, ctx: BookingContext) -> Violation | None:
        if ctx.resource.status is not ResourceStatus.AVAILABLE:
            return Violation(self.rule_id, f"resource is {ctx.resource.status}, only AVAILABLE resources can be booked")
        return None


class MinimumRole:
    rule_id = requirement = "FR-15"

    def check(self, ctx: BookingContext) -> Violation | None:
        if not ctx.policy.may_book(ctx.resource):
            return Violation(self.rule_id, f"resource needs at least role {ctx.resource.min_role}")
        return None


class LateReturnBlock:
    rule_id, requirement = "BR-08", "FR-21"

    def check(self, ctx: BookingContext) -> Violation | None:
        block = ctx.policy.late_return_block
        if block is None or ctx.last_late_return is None:
            return None
        until = ctx.last_late_return + block
        if ctx.now < until:
            return Violation(self.rule_id, f"no new requests for {block.days} days after a late return "
                                           f"(until {until:{TIME}})")
        return None


class LeadTime:
    rule_id, requirement = "BR-01", "FR-11"

    def check(self, ctx: BookingContext) -> Violation | None:
        earliest = ctx.now + LEAD_TIME
        if ctx.start < earliest:
            return Violation(self.rule_id, f"start at least {duration(LEAD_TIME)} from now "
                                           f"(earliest {earliest:{TIME}})")
        return None


class Horizon:
    rule_id, requirement = "BR-02", "FR-12"

    def check(self, ctx: BookingContext) -> Violation | None:
        latest = ctx.now + ctx.policy.horizon
        if ctx.start > latest:
            return Violation(self.rule_id, f"start at most {ctx.policy.horizon.days} days ahead "
                                           f"for role {ctx.policy.role} (latest {latest:{TIME}})")
        return None


class Length:
    rule_id, requirement = "BR-03/04/05", "FR-13"

    def check(self, ctx: BookingContext) -> Violation | None:
        length = ctx.end - ctx.start
        if length < MIN_LENGTH:
            return Violation("BR-03", f"minimum length is {duration(MIN_LENGTH)}")
        if ctx.resource.type is ResourceType.ROOM:
            rule_id, limit = "BR-04", MAX_ROOM_LENGTH
        else:
            rule_id, limit = "BR-05", ctx.policy.max_equipment_length
        if length > limit:
            kind = "a room" if ctx.resource.type is ResourceType.ROOM else f"equipment for role {ctx.policy.role}"
            return Violation(rule_id, f"maximum length for {kind} is {duration(limit)}")
        return None


class ActiveLimit:
    rule_id, requirement = "BR-06", "FR-14"

    def check(self, ctx: BookingContext) -> Violation | None:
        if ctx.active_count >= ctx.policy.max_active:
            return Violation(self.rule_id, f"at most {ctx.policy.max_active} active reservations "
                                           f"for role {ctx.policy.role}")
        return None


class NoOverlap:
    rule_id = requirement = "FR-10"

    def check(self, ctx: BookingContext) -> Violation | None:
        if ctx.blocking:
            other = ctx.blocking[0]
            # NFR-07: NO NAME OR USER ID OF THE OTHER BORROWER
            return Violation(self.rule_id, f"the resource is busy {other.start:{TIME}} - {other.end:%H:%M}")
        return None


class BookingRules:
    """THE ORDER IS THE CHECK ORDER OF UC-03; ALL RULES RUN EVERY TIME."""

    def __init__(self, rules: list[Rule] | None = None) -> None:
        self.rules: list[Rule] = rules if rules is not None else [
            ResourceAvailable(), MinimumRole(), LateReturnBlock(), LeadTime(),
            Horizon(), Length(), ActiveLimit(), NoOverlap(),
        ]

    def check(self, ctx: BookingContext) -> list[Violation]:
        return [v for v in (rule.check(ctx) for rule in self.rules) if v is not None]
