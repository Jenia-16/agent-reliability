"""Guard selection before I/O and distinguish database values from fixture evidence."""

import sys
from unittest.mock import Mock

import pytest

from agent_reliability import migration_target
from agent_reliability.migration_target import MARKER, TEST_DB
from agent_reliability.seed import loader
from agent_reliability.seed.__main__ import main
from agent_reliability.seed.dataset import generate


def test_cli_requires_confirmation(monkeypatch):
    run = Mock()
    monkeypatch.setattr(loader, "run", run)
    monkeypatch.setattr(sys, "argv", ["seed", "apply", "--target", TEST_DB])
    with pytest.raises(SystemExit):
        main()
    run.assert_not_called()


def test_cli_reports_uncertainty_without_retry(monkeypatch, capsys):
    run = Mock(side_effect=loader.CommitUncertain("Inspect before retrying."))
    monkeypatch.setattr(loader, "run", run)
    monkeypatch.setattr(
        sys,
        "argv",
        ["seed", "apply", "--target", TEST_DB, "--confirm", "shopsphere-demo-v1"],
    )
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 2
    assert "Inspect before retrying" in capsys.readouterr().err
    run.assert_called_once_with("apply", TEST_DB, confirm="shopsphere-demo-v1")


@pytest.mark.parametrize(
    "target,selector",
    [
        (None, TEST_DB),
        ("shopsphere", TEST_DB),
        (TEST_DB, None),
        (TEST_DB, "shopsphere"),
    ],
)
def test_refuse_before_connection(monkeypatch, target, selector):
    if selector:
        monkeypatch.setenv("SHOPSPHERE_TEST_DB", selector)
    else:
        monkeypatch.delenv("SHOPSPHERE_TEST_DB", raising=False)
    connect = Mock()
    monkeypatch.setattr(loader, "isolated_connection", connect)
    with pytest.raises(ValueError):
        loader.run("verify", target)
    connect.assert_not_called()


@pytest.mark.parametrize(
    "mode", ["apply", "reset", "overwrite", "force", "repair", "truncate"]
)
def test_no_implicit_commit_or_reset(monkeypatch, mode):
    monkeypatch.setenv("SHOPSPHERE_TEST_DB", TEST_DB)
    with pytest.raises(ValueError):
        loader.run(mode, TEST_DB)


@pytest.mark.parametrize(
    "mode,target,selector,confirmation",
    [
        ("apply", TEST_DB, TEST_DB, "shopsphere-demo-v2"),
        ("apply", "shopsphere", TEST_DB, "shopsphere-demo-v1"),
        ("apply", TEST_DB, "shopsphere", "shopsphere-demo-v1"),
        ("verify", TEST_DB, TEST_DB, "shopsphere-demo-v1"),
        ("inspect", TEST_DB, TEST_DB, "shopsphere-demo-v1"),
    ],
)
def test_confirmation_guard(monkeypatch, mode, target, selector, confirmation):
    monkeypatch.setenv("SHOPSPHERE_TEST_DB", selector)
    connect = Mock()
    monkeypatch.setattr(loader, "isolated_connection", connect)
    with pytest.raises(ValueError):
        loader.run(mode, target, confirm=confirmation)
    connect.assert_not_called()


def test_strict_json_comparison():
    assert not loader.same_value({"quantity": 1}, {"quantity": True})
    assert loader.same_value({"a": 1, "b": 2}, {"b": 2, "a": 1})
    assert not loader.same_value(["x", "y"], ["y", "x"])


def test_offline_evidence_not_columns():
    data = generate()
    assert "unit_net_amount" not in data.tables["order_items"]["O06.1"]
    assert (
        loader.expected_row("order_items", data.tables["order_items"]["O06.1"])[
            "unit_net_amount"
        ]
        == 1000
    )
    assert "collected_at" not in loader.expected_row(
        "orders", data.tables["orders"]["O06"]
    )


@pytest.mark.parametrize(
    "identity",
    [
        ("shopsphere", "cluster", MARKER, True),
        (TEST_DB, "other", MARKER, True),
        (TEST_DB, "cluster", None, True),
        (TEST_DB, "cluster", MARKER, False),
    ],
)
def test_refuse_changed_identity(monkeypatch, identity):
    monkeypatch.setenv("SHOPSPHERE_TEST_DB", TEST_DB)
    monkeypatch.setattr(loader, "compose_cluster", lambda: "cluster")
    db = Mock()
    db.exec_driver_sql.return_value.one.return_value = identity
    with pytest.raises(RuntimeError, match="unidentified"):
        loader._process(db, generate(), write=True)
    assert db.exec_driver_sql.call_count == 1
    db.execute.assert_not_called()


@pytest.mark.parametrize("failure", ["schema", "revision", "ownership"])
def test_catalog_refusal(monkeypatch, failure):
    db = Mock()
    inspector = Mock()
    names = set(loader.Base.metadata.tables) | {"alembic_version"}
    inspector.get_table_names.return_value = [] if failure == "schema" else names
    monkeypatch.setattr(migration_target, "inspect", lambda connection: inspector)
    db.exec_driver_sql.return_value.scalars.return_value.all.return_value = (
        [] if failure == "revision" else [migration_target.INITIAL_REVISION]
    )
    db.exec_driver_sql.return_value.scalars.return_value.__iter__ = Mock(
        return_value=iter([])
    )
    with pytest.raises(RuntimeError, match=failure):
        migration_target.guard_business_tables(db, write=True)
    db.execute.assert_not_called()
