"""Use only the existing guarded disposable connection and its outer rollback."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Connection
from sqlalchemy.orm import Session, sessionmaker

from agent_reliability.seed import loader
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import AS_OF
from agent_reliability.services import FixedClock, OrderService


@pytest.fixture
def service_sessions(db: Connection) -> Iterator[sessionmaker[Session]]:
    """Each service transaction joins the test-owned connection by savepoint."""
    outer = db.get_transaction()
    assert outer is not None and outer.is_active
    data = generate()
    result = loader._process(db, data, write=True)
    assert result == "388 rows verified across 9 tables"
    try:
        yield sessionmaker(bind=db, join_transaction_mode="create_savepoint")
    finally:
        assert db.get_transaction() is outer and outer.is_active
        assert not db.in_nested_transaction()


@pytest.fixture
def lookups(service_sessions: sessionmaker[Session]) -> OrderService:
    return OrderService(service_sessions, FixedClock(AS_OF))
