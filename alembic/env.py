"""Require a verified test target or an explicitly allowed development command."""

from agent_reliability.migration_target import migration_connection, require_empty_test
from agent_reliability.models import Base
from alembic import context

with migration_connection(context.config.cmd_opts) as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_type=True
    )
    with context.begin_transaction():
        if context.config.attributes.get("require_empty_test"):
            require_empty_test(connection)
        context.run_migrations()
