"""UTC clocks for application wiring and deterministic tests."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol


def as_utc(value: datetime) -> datetime:
    """Normalize an instant without guessing a timezone."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An aware instant is required")
    return value.astimezone(UTC)


class Clock(Protocol):
    def now(self) -> datetime:
        """Return an aware instant."""
        ...


class SystemClock:
    def now(self) -> datetime:
        """Read the current UTC instant."""
        return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class FixedClock:
    instant: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "instant", as_utc(self.instant))

    def now(self) -> datetime:
        """Return the same UTC instant for every call."""
        return self.instant
