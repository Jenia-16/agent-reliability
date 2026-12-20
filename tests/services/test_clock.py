from datetime import UTC, datetime, timedelta, timezone

import pytest

from agent_reliability.services import FixedClock, SystemClock


def test_fixed_clock_preserves_instant() -> None:
    local = datetime(
        2026, 12, 9, 17, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))
    )
    clock = FixedClock(local)
    assert clock.now() == clock.now() == datetime(2026, 12, 9, 12, tzinfo=UTC)
    assert clock.now().tzinfo is UTC


def test_naive_time_rejected() -> None:
    with pytest.raises(ValueError):
        FixedClock(datetime(2026, 12, 9))


def test_system_clock() -> None:
    before = datetime.now(UTC)
    observed = SystemClock().now()
    assert observed.tzinfo is UTC
    assert before <= observed <= datetime.now(UTC)
