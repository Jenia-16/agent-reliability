"""Development seed routing and safety checks. No live connections."""

from unittest.mock import Mock

import pytest

from agent_reliability import migration_target
from agent_reliability.config import DatabaseSettings
from agent_reliability.seed import loader
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import VERSION

DEV = "shopsphere"
TEST = "shopsphere_test"


@pytest.fixture
def selected(monkeypatch):
    monkeypatch.delenv("SHOPSPHERE_TEST_DB", raising=False)
    monkeypatch.setenv("SHOPSPHERE_DEV_SEED_DB", DEV)


@pytest.mark.parametrize(
    "mode,target,confirmation,selector,test",
    [
        ("apply", DEV, VERSION, None, None),
        ("apply", DEV, VERSION, TEST, None),
        ("apply", DEV, VERSION, DEV, TEST),
        ("inspect", DEV, VERSION, DEV, ""),
        ("apply", TEST, VERSION, DEV, TEST),
        ("apply", DEV, None, DEV, None),
        ("inspect", DEV, None, DEV, None),
        ("apply", DEV, "shopsphere-demo-v2", DEV, None),
        ("apply", DEV + " ", VERSION, DEV, None),
        ("verify", DEV, VERSION, DEV, None),
        ("reset", DEV, VERSION, DEV, None),
    ],
)
def test_reject_before_io(monkeypatch, mode, target, confirmation, selector, test):
    for key, value in [
        ("SHOPSPHERE_DEV_SEED_DB", selector),
        ("SHOPSPHERE_TEST_DB", test),
    ]:
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    generate_mock = Mock()
    monkeypatch.setattr(loader, "generate", generate_mock)
    with pytest.raises(ValueError):
        loader.run(mode, target, confirm=confirmation)
    generate_mock.assert_not_called()


def test_test_paths_refuse_development_selector(selected):
    with pytest.raises(ValueError):
        migration_target.test_settings(DatabaseSettings("synthetic"), TEST)
    with pytest.raises(ValueError):
        migration_target.development_mode(None, TEST)
    with pytest.raises(ValueError):
        loader._guard(Mock(), generate(), write=True)


@pytest.mark.parametrize(
    "identity", [(TEST, "cluster", True), (DEV, "wrong", True), (DEV, "cluster", False)]
)
def test_wrong_identity_before_writes(selected, monkeypatch, identity):
    monkeypatch.setattr(loader, "compose_cluster", lambda: "cluster")
    db = Mock()
    db.exec_driver_sql.return_value.one.return_value = identity
    with pytest.raises(RuntimeError, match="development server"):
        loader._process(db, generate(), write=True, target=DEV, confirm=VERSION)
    db.execute.assert_not_called()
