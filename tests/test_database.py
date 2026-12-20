"""Offline engine, session and health checks with synthetic credentials."""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import URL
from sqlalchemy.exc import OperationalError

from agent_reliability import db_health
from agent_reliability.config import DatabaseSettings
from agent_reliability.database import create_db_engine, create_session_factory

SETTINGS = DatabaseSettings("synthetic@:/secret", database="sample", username="tester")
ROW = (1, "sample", "tester", "16.16 (test)", "UTC")


def test_engine_receives_url_object() -> None:
    with patch("agent_reliability.database.create_engine") as create:
        create_db_engine(SETTINGS)
    url = create.call_args.args[0]
    assert isinstance(url, URL)
    assert url.password == SETTINGS.password
    assert create.call_args.kwargs["pool_pre_ping"] is True


def test_factory_creates_independent_sessions_without_connecting() -> None:
    engine = create_db_engine(SETTINGS)
    try:
        factory = create_session_factory(engine)
        with factory() as first, factory() as second:
            assert first is not second
            assert first.get_bind() is second.get_bind() is engine
            assert not first.in_transaction()
    finally:
        engine.dispose()


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock = MagicMock()
    monkeypatch.setattr(db_health, "load_settings", lambda: SETTINGS)
    monkeypatch.setattr(db_health, "create_db_engine", lambda settings: mock)
    connection = mock.connect.return_value.__enter__.return_value
    connection.exec_driver_sql.return_value.one.return_value = ROW
    return mock


def test_success(engine: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:
    assert db_health.main() == 0
    output = capsys.readouterr().out
    assert "SUCCESS" in output and "16.16" in output and "UTC" in output
    assert SETTINGS.password not in output and SETTINGS.username not in output
    connection = engine.connect.return_value.__enter__.return_value
    assert connection.exec_driver_sql.call_args_list[0].args == (
        "SET TRANSACTION READ ONLY",
    )
    connection.commit.assert_not_called()
    engine.connect.return_value.__exit__.assert_called_once()
    engine.dispose.assert_called_once()


@pytest.mark.parametrize(
    "index,value", [(0, 0), (1, "other"), (2, "other"), (4, "EST")]
)
def test_mismatch(engine: MagicMock, index: int, value: object) -> None:
    row = list(ROW)
    row[index] = value
    connection = engine.connect.return_value.__enter__.return_value
    connection.exec_driver_sql.return_value.one.return_value = row
    assert db_health.main() == 1
    engine.dispose.assert_called_once()


@pytest.mark.parametrize("stage", ["connect", "query"])
def test_failure_is_sanitized(
    engine: MagicMock, capsys: pytest.CaptureFixture[str], stage: str
) -> None:
    error = OperationalError("sensitive SQL", {}, Exception(SETTINGS.password))
    if stage == "connect":
        engine.connect.side_effect = error
    else:
        connection = engine.connect.return_value.__enter__.return_value
        connection.exec_driver_sql.side_effect = error
    assert db_health.main() == 1
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert "FAILED" in output
    assert SETTINGS.password not in output and "sensitive SQL" not in output
    if stage == "query":
        engine.connect.return_value.__exit__.assert_called_once()
    engine.dispose.assert_called_once()


def test_configuration_error_is_sanitized(capsys: pytest.CaptureFixture[str]) -> None:
    with patch.object(
        db_health, "load_settings", side_effect=ValueError(SETTINGS.password)
    ):
        assert db_health.main() == 1
    captured = capsys.readouterr()
    assert "FAILED" in captured.err
    assert SETTINGS.password not in captured.err + captured.out
