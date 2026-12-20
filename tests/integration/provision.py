"""One-time provisioning. Refuse to adopt, alter or drop an existing database."""

import os
from dataclasses import replace
from subprocess import SubprocessError

from sqlalchemy.exc import SQLAlchemyError

from agent_reliability.config import load_settings
from agent_reliability.database import create_db_engine
from agent_reliability.migration_target import (
    MARKER,
    compose_cluster,
    isolated_connection,
    test_settings,
)


def provision() -> None:
    settings = load_settings()
    test_settings(settings, os.getenv("SHOPSPHERE_TEST_DB"))
    cluster = compose_cluster()
    engine = create_db_engine(replace(settings, database="postgres"))
    try:
        with engine.connect().execution_options(
            isolation_level="AUTOCOMMIT"
        ) as connection:
            identity = connection.exec_driver_sql("""
                SELECT current_database(),system_identifier::text,
                    current_user='shopsphere' AND current_setting('server_version_num')::int / 10000 = 16,
                    EXISTS (SELECT FROM pg_database WHERE datname='shopsphere_test')
                FROM pg_control_system()
            """).one()
            if tuple(identity) != ("postgres", cluster, True, False):
                raise RuntimeError("Unexpected server or existing database")
            connection.exec_driver_sql(
                "CREATE DATABASE shopsphere_test TEMPLATE template0"
            )
            # This constant is internal to the project, never read from user input.
            connection.exec_driver_sql(
                f"COMMENT ON DATABASE shopsphere_test IS '{MARKER}'"
            )
    finally:
        engine.dispose()
    with isolated_connection():
        print("Created and verified shopsphere_test")


if __name__ == "__main__":
    try:
        provision()
    except (ValueError, RuntimeError, SQLAlchemyError, OSError, SubprocessError):
        raise SystemExit(
            "Provisioning refused or failed. Check local configuration and database existence. Never mark an existing database."
        ) from None
