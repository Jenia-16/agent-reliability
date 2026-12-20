"""Fail closed before contacting an unintended server."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from agent_reliability.config import DatabaseSettings
from agent_reliability.migration_target import MARKER, TEST_DB, verify_test
from agent_reliability.migration_target import test_settings as select_target


@pytest.mark.parametrize(
    "target", [None, "", "shopsphere", "other", "shopsphere_test "]
)
def test_explicit_target(target: str | None) -> None:
    with pytest.raises(ValueError):
        select_target(DatabaseSettings("synthetic"), target)


@pytest.mark.parametrize(
    "override",
    [
        {"host": "example.invalid"},
        {"port": 5432},
        {"database": "other"},
        {"username": "other"},
    ],
)
def test_local_only(override: dict) -> None:
    with pytest.raises(ValueError):
        select_target(
            replace(DatabaseSettings("synthetic"), **override), "shopsphere_test"
        )


@pytest.mark.parametrize(
    "identity",
    [
        ("shopsphere", "123", MARKER, True),
        (TEST_DB, "999", MARKER, True),
        (TEST_DB, "123", None, True),
        (TEST_DB, "123", "unrelated", True),
        (TEST_DB, "123", MARKER, False),
    ],
)
def test_refuse_unmarked_or_wrong_database(identity: tuple) -> None:
    connection = Mock()
    connection.exec_driver_sql.return_value.one.return_value = identity
    with pytest.raises(RuntimeError):
        verify_test(connection, "123")
