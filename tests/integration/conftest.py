"""Run against an identified disposable database and roll back each fixture."""

from collections.abc import Iterator

import pytest
from alembic.config import Config
from sqlalchemy import Connection

from agent_reliability.migration_target import isolated_connection
from agent_reliability.models import Base
from alembic import command


@pytest.fixture(scope="session")
def migrated(pytestconfig: pytest.Config) -> Iterator[Connection]:
    if not pytestconfig.getoption("--postgres"):
        pytest.skip("requires --postgres")
    command.upgrade(Config("alembic.ini"), "head")
    with isolated_connection() as connection:
        yield connection
        for table in Base.metadata.sorted_tables:
            assert connection.execute(table.select().limit(1)).first() is None


@pytest.fixture
def db(migrated: Connection) -> Iterator[Connection]:
    transaction = migrated.begin()
    try:
        yield migrated
    finally:
        transaction.rollback()
