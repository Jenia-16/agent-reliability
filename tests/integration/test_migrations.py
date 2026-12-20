"""Exercise both directions only through the guarded Alembic environment."""

import pytest
from alembic.config import Config
from sqlalchemy import Connection, inspect

from agent_reliability.models import Base
from alembic import command

pytestmark = pytest.mark.integration


def test_round_trip(migrated: Connection) -> None:
    config = Config("alembic.ini")
    expected = set(Base.metadata.tables) | {"alembic_version"}
    assert set(inspect(migrated).get_table_names()) == expected
    migrated.rollback()
    config.attributes["require_empty_test"] = True
    command.downgrade(config, "base")
    del config.attributes["require_empty_test"]
    try:
        assert inspect(migrated).get_table_names() == ["alembic_version"]
        assert (
            migrated.exec_driver_sql(
                "SELECT count(*) FROM alembic_version"
            ).scalar_one()
            == 0
        )
    finally:
        migrated.rollback()
        command.upgrade(config, "head")
    assert set(inspect(migrated).get_table_names()) == expected
    migrated.rollback()
    command.check(config)
