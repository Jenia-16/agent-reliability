"""Separate disposable testing from the one approved development upgrade."""

import os
import subprocess
from argparse import Namespace
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

from sqlalchemy import Connection, inspect
from sqlalchemy.exc import SQLAlchemyError

from alembic import command

from .config import DatabaseSettings, load_settings
from .database import create_db_engine
from .models import Base

TEST_DB = "shopsphere_test"
DEV_DB = "shopsphere"
DEV_SEED_SELECTOR = "SHOPSPHERE_DEV_SEED_DB"
INITIAL_REVISION = "5e0847b01152"
MARKER = "agent-reliability:disposable:shopsphere_test:v1"


def test_settings(
    settings: DatabaseSettings, selection: str | None
) -> DatabaseSettings:
    if selection != TEST_DB or DEV_SEED_SELECTOR in os.environ:
        raise ValueError("Explicit local shopsphere_test selection required")
    require_local(settings)
    return replace(settings, database=TEST_DB)


def require_local(settings: DatabaseSettings) -> None:
    if (
        settings.host,
        settings.port,
        settings.database,
        settings.username,
    ) != ("127.0.0.1", 5433, "shopsphere", "shopsphere"):
        raise ValueError("Unexpected local database configuration")


def compose_cluster() -> str:
    """Match the live SQL server against the project's running Compose service."""

    def docker(*args: str) -> str:
        return subprocess.check_output(
            ["docker", "compose", "-f", "compose.yaml", *args],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=15,
        ).strip()

    if (
        docker("ps", "db", "--format", "{{.Health}}") != "healthy"
        or docker("port", "db", "5432") != "127.0.0.1:5433"
    ):
        raise RuntimeError("Unexpected Compose database or port")
    control = docker(
        "exec",
        "-T",
        "--user",
        "postgres",
        "db",
        "pg_controldata",
        "/var/lib/postgresql/data",
    )
    for line in control.splitlines():
        if (
            line.startswith("Database system identifier:")
            and line.split()[-1].isdigit()
        ):
            return line.split()[-1]
    raise RuntimeError("Could not identify Compose cluster")


def verify_test(connection: Connection, cluster: str) -> None:
    identity = connection.exec_driver_sql("""
        SELECT current_database(), system_identifier::text, shobj_description(d.oid,'pg_database'),
        current_user = session_user AND current_user = pg_get_userbyid(datdba) AND current_user = 'shopsphere'
        AND NOT EXISTS (SELECT FROM pg_extension WHERE extname = 'vector')
        AND current_schema()='public' AND current_setting('TimeZone')='UTC'
        AND current_setting('server_version_num')::int / 10000 = 16
        FROM pg_database d CROSS JOIN pg_control_system() WHERE datname=current_database()
    """).one()
    if tuple(identity) != (TEST_DB, cluster, MARKER, True):
        raise RuntimeError("Refusing unidentified database")


def guard_business_tables(connection: Connection, *, write: bool) -> None:
    """Pin the reviewed public schema for the rest of this transaction."""
    connection.exec_driver_sql("SET LOCAL lock_timeout = '1500ms'")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
    connection.exec_driver_sql("SET LOCAL search_path = public, pg_temp")
    names = sorted(Base.metadata.tables)
    expected = set(names) | {"alembic_version"}
    if set(inspect(connection).get_table_names(schema="public")) != expected:
        raise RuntimeError("Unexpected business schema")
    # Only fixed model names enter SQL. Readers use a consistent read-only snapshot.
    tables = ", ".join("public." + name for name in names)
    if write:
        connection.exec_driver_sql("LOCK TABLE public.alembic_version IN SHARE MODE")
        connection.exec_driver_sql(f"LOCK TABLE {tables} IN SHARE ROW EXCLUSIVE MODE")
    revision = (
        connection.exec_driver_sql("SELECT version_num FROM public.alembic_version")
        .scalars()
        .all()
    )
    if revision != [INITIAL_REVISION]:
        raise RuntimeError("Unexpected migration revision")
    owned = connection.exec_driver_sql("""
        SELECT relname FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
        AND pg_get_userbyid(relowner) = current_user AND NOT relrowsecurity
    """)
    if set(owned.scalars()) != expected:
        raise RuntimeError("Unexpected table ownership or visibility")


def require_empty_test(connection: Connection) -> None:
    """Refuse migration testing while holding locks against competing inserts."""
    guard_business_tables(connection, write=True)
    for table in Base.metadata.sorted_tables:
        if connection.execute(table.select().limit(1)).first() is not None:
            raise RuntimeError("Migration tests require empty business tables")


@contextmanager
def isolated_connection() -> Iterator[Connection]:
    """Keep the validated connection for the entire migration or test session."""
    settings = test_settings(load_settings(), os.getenv("SHOPSPHERE_TEST_DB"))
    cluster = compose_cluster()
    engine = create_db_engine(settings)
    try:
        try:
            connection = engine.connect()
        except SQLAlchemyError:
            raise RuntimeError(
                "Test connection failed. Check local settings."
            ) from None
        with connection:
            verify_test(connection, cluster)
            connection.commit()
            yield connection
    finally:
        engine.dispose()


def development_mode(options: Namespace | None, test_target: str | None) -> str | None:
    """Reserve development for exact CLI commands. Programmatic tests stay isolated."""
    if DEV_SEED_SELECTOR in os.environ:
        raise ValueError("Unset the development seed selector before using Alembic")
    selectors = getattr(options, "x", None)
    if not selectors and test_target == TEST_DB:
        return None
    if selectors != ["target=shopsphere"] or test_target is not None:
        raise ValueError("Select exactly one approved database target")
    operation = options.cmd[0]
    if operation is command.check:
        return "check"
    if (
        operation is command.upgrade
        and options.revision == INITIAL_REVISION
        and not options.sql
    ):
        return "upgrade"
    raise ValueError("Development permits only the initial upgrade and check")


def verify_development(connection: Connection, cluster: str, mode: str) -> None:
    """Verify the live development target and revision inside the transaction."""
    identity = connection.exec_driver_sql("""
        SELECT current_database(), system_identifier::text,
            current_user = session_user AND current_user = pg_get_userbyid(datdba)
            AND current_user = 'shopsphere' AND current_schema() = 'public'
            AND current_setting('TimeZone') = 'UTC'
            AND current_setting('server_version_num') = '160016'
            AND NOT starts_with(COALESCE(shobj_description(oid, 'pg_database'), ''), 'agent-reliability:disposable:')
            AND NOT EXISTS (SELECT FROM pg_extension WHERE extname = 'vector')
        FROM pg_database CROSS JOIN pg_control_system() WHERE datname=current_database()
    """).one()
    if tuple(identity) != ("shopsphere", cluster, True):
        raise RuntimeError("Unexpected development server or configuration")
    if mode == "upgrade":
        if connection.exec_driver_sql("""
            SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
            LIMIT 1
        """).first():
            raise RuntimeError("Initial upgrade requires an empty development database")
    elif mode != "check" or connection.exec_driver_sql(
        "SELECT version_num FROM public.alembic_version"
    ).scalars().all() != [INITIAL_REVISION]:
        raise RuntimeError("Unexpected development revision")


@contextmanager
def migration_connection(options: Namespace | None) -> Iterator[Connection]:
    mode = development_mode(options, os.getenv("SHOPSPHERE_TEST_DB"))
    if mode is None:
        with isolated_connection() as connection:
            yield connection
        return
    settings = load_settings()
    require_local(settings)
    cluster = compose_cluster()
    engine = create_db_engine(settings)
    try:
        try:
            connection = engine.connect()
        except SQLAlchemyError:
            raise RuntimeError("Development connection failed") from None
        with connection, connection.begin():
            if mode == "check":
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            verify_development(connection, cluster, mode)
            yield connection
    finally:
        engine.dispose()
