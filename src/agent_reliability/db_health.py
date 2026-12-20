"""Read-only connectivity check for the configured PostgreSQL database."""

import re
import sys

from psycopg import Error as PsycopgError
from sqlalchemy.exc import SQLAlchemyError

from .config import load_settings
from .database import create_db_engine


def check_database() -> str:
    """Validate the connection and return only the numeric server version."""
    settings = load_settings()
    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            result, database, user, version, timezone = connection.exec_driver_sql(
                "SELECT 1, current_database(), current_user, "
                "current_setting('server_version'), current_setting('TimeZone')"
            ).one()
            if (result, database, user, timezone) != (
                1,
                settings.database,
                settings.username,
                "UTC",
            ):
                raise ValueError("Unexpected database identity or session settings")
            match = re.match(r"[0-9]+(?:\.[0-9]+)+\b", version)
            if not match:
                raise ValueError("Unexpected PostgreSQL version")
            return match.group()
    finally:
        engine.dispose()


def main() -> int:
    """Report a safe summary without echoing configuration or driver errors."""
    try:
        version = check_database()
    except (ValueError, OSError, SQLAlchemyError, PsycopgError):
        # The CLI boundary must never render driver exceptions or connection URLs.
        print(
            "Database health check: FAILED. Check settings and database availability.",
            file=sys.stderr,
        )
        return 1
    print("Database health check: SUCCESS")
    print("SELECT 1: 1")
    print("Database and user: match configured values")
    print(f"PostgreSQL: {version}")
    print("Timezone: UTC")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
