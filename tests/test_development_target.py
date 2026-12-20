"""The development allowlist is independent of the disposable database path."""

from unittest.mock import Mock

import pytest
from alembic.config import CommandLine

from agent_reliability.migration_target import (
    INITIAL_REVISION,
    development_mode,
    verify_development,
)


@pytest.mark.parametrize(
    "args",
    [
        ["downgrade", "base"],
        ["upgrade", "head"],
        ["upgrade", "base"],
        ["upgrade", "--sql", INITIAL_REVISION],
        ["stamp", "base"],
        ["revision", "--autogenerate"],
        ["upgrade", "other"],
    ],
)
def test_refuse_other_commands(args: list[str]) -> None:
    opts = CommandLine().parser.parse_args(["-x", "target=shopsphere", *args])
    with pytest.raises(ValueError):
        development_mode(opts, None)


@pytest.mark.parametrize(
    "args,selector",
    [
        ([], None),
        (["target=shopsphere"], "shopsphere_test"),
        (["target=shopsphere_test"], None),
        (["target=shopsphere", "target=shopsphere"], None),
        (["target=other"], "shopsphere_test"),
    ],
)
def test_ambiguous_or_missing_selection(args: list[str], selector: str | None) -> None:
    opts = CommandLine().parser.parse_args(
        [i for a in args for i in ("-x", a)] + ["check"]
    )
    with pytest.raises(ValueError):
        development_mode(opts, selector)


def test_allowed_paths() -> None:
    parser = CommandLine().parser
    assert (
        development_mode(
            parser.parse_args(["-x", "target=shopsphere", "upgrade", INITIAL_REVISION]),
            None,
        )
        == "upgrade"
    )
    assert (
        development_mode(parser.parse_args(["-x", "target=shopsphere", "check"]), None)
        == "check"
    )
    assert development_mode(None, "shopsphere_test") is None


@pytest.mark.parametrize(
    "identity",
    [
        ("shopsphere_test", "123", True),
        ("shopsphere", "other", True),
        ("shopsphere", "123", False),
    ],
)
def test_wrong_server(identity: tuple) -> None:
    connection = Mock()
    connection.exec_driver_sql.return_value.one.return_value = identity
    with pytest.raises(RuntimeError):
        verify_development(connection, "123", "upgrade")


def test_nonempty_development() -> None:
    connection = Mock()
    connection.exec_driver_sql.return_value.one.return_value = (
        "shopsphere",
        "123",
        True,
    )
    connection.exec_driver_sql.return_value.first.return_value = (1,)
    with pytest.raises(RuntimeError, match="empty"):
        verify_development(connection, "123", "upgrade")
