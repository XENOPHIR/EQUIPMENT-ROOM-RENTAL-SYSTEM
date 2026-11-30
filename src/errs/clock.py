"""CLOCK IS INJECTED EVERYWHERE, SO TIME RULES CAN BE TESTED AT EXACT MINUTES."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        # WHOLE MINUTES ONLY: AT 10:30:45 IT IS STILL 10:30 (AC-26.1)
        return datetime.now().replace(second=0, microsecond=0)


class FixedClock:
    """TEST CLOCK. TIME MOVES ONLY WHEN THE TEST SAYS SO."""

    def __init__(self, moment: datetime) -> None:
        self._now = moment

    def now(self) -> datetime:
        return self._now

    def set(self, moment: datetime) -> None:
        self._now = moment

    def advance(self, delta: timedelta | None = None, **kwargs: int) -> None:
        self._now += delta if delta is not None else timedelta(**kwargs)
