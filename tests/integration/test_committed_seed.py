"""Explicitly opted-in v1 commit trials. No cleanup entry point outside tests."""

from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, event

from agent_reliability.migration_target import (
    TEST_DB,
    isolated_connection,
    require_empty_test,
)
from agent_reliability.models import Base
from agent_reliability.seed import loader
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import VERSION
from agent_reliability.seed.validation import validate

pytestmark = pytest.mark.integration


@dataclass(frozen=True)
class Origin:
    cluster: str
    database: int
    xid: str


def origin(db: Connection) -> Origin:
    """Capture this insert's physical database and PostgreSQL row version ID."""
    cluster, oid, xid = db.exec_driver_sql("""
        SELECT system_identifier::text, oid, pg_current_xact_id_if_assigned()::text
        FROM pg_control_system() CROSS JOIN pg_database WHERE datname=current_database()
    """).one()
    if xid is None:
        raise RuntimeError("No inserting transaction")
    return Origin(cluster, oid, str(int(xid) % 2**32))


def remove_trial_rows(db: Connection, created: Origin) -> None:
    """Remove only rows proven to belong to the current test's insertion."""
    data = generate()
    validate(data)
    loader._guard(db, data, write=True)
    identity = db.exec_driver_sql("""
        SELECT system_identifier::text, oid FROM pg_control_system()
        CROSS JOIN pg_database WHERE datname=current_database()
    """).one()
    if tuple(identity) != (created.cluster, created.database):
        raise loader.Conflict("Cleanup refused on different database")
    if not loader._compare(db, data):
        raise loader.Conflict("Cleanup requires a complete dataset")
    tables = Base.metadata.sorted_tables
    for table in tables:
        # Only trusted metadata names enter SQL. xmin changes on row replacement.
        versions = db.exec_driver_sql(
            f"SELECT DISTINCT xmin::text FROM public.{table.name}"
        )
        if versions.scalars().all() != [created.xid]:
            raise loader.Conflict("Cleanup refused for a different transaction")
    for table in reversed(tables):
        pk = next(iter(table.primary_key.columns))
        ids = [row[pk.name] for row in data.tables[table.name].values()]
        removed = db.execute(table.delete().where(pk.in_(ids)))
        if removed.rowcount != len(ids):
            raise loader.Conflict("Cleanup row count mismatch")
    if loader._compare(db, data):
        raise loader.Conflict("Cleanup incomplete")


@pytest.mark.parametrize("change", ["extra", "modified", "different_origin"])
def test_refuse_cleanup(db: Connection, change: str) -> None:
    data = generate()
    loader._process(db, data, write=True)
    created = origin(db)
    customers = Base.metadata.tables["customers"]
    if change == "extra":
        db.execute(
            customers.insert().values(
                name="Extra", email="extra@example.com", membership_tier="standard"
            )
        )
    elif change == "modified":
        db.execute(
            customers.update()
            .where(
                customers.c.customer_id
                == data.tables["customers"]["C01"]["customer_id"]
            )
            .values(name="Modified")
        )
    else:
        created = Origin(created.cluster, created.database, "0")
    with pytest.raises(loader.Conflict):
        remove_trial_rows(db, created)
    for table in Base.metadata.sorted_tables:
        assert len(db.execute(table.select()).all()) == len(
            data.tables[table.name]
        ) + int(change == "extra" and table.name == "customers")


@pytest.mark.parametrize(
    "lost_ack", [False, True], ids=["normal", "simulated-lost-ack"]
)
def test_committed_retry(
    migrated: Connection, pytestconfig, monkeypatch, lost_ack: bool
) -> None:
    if not pytestconfig.getoption("--committed-seed"):
        pytest.skip("requires --committed-seed")
    require_empty_test(migrated)
    migrated.rollback()
    original = loader._process
    created = None
    backends = []
    writes = []

    def observe(conn, data, *, write, target, confirm):
        assert target == TEST_DB
        nonlocal created
        backends.append(conn.exec_driver_sql("SELECT pg_backend_pid()").scalar_one())

        @event.listens_for(conn, "before_cursor_execute")
        def count_dml(connection, cursor, statement, parameters, context, many):
            if context.isinsert or context.isupdate or context.isdelete:
                writes.append(statement.split()[0])

        result = original(conn, data, write=write, target=target, confirm=confirm)
        if len(backends) == 1 and writes:
            # The loader inserted on an empty, locked target and passed read-back.
            created = origin(conn)
            if lost_ack:
                real_commit = conn.dialect.do_commit

                def commit_then_lose_ack(raw):
                    real_commit(raw)
                    raise OSError("simulated missing acknowledgement after real commit")

                monkeypatch.setattr(conn.dialect, "do_commit", commit_then_lose_ack)
        return result

    monkeypatch.setattr(loader, "_process", observe)
    try:
        if lost_ack:
            with pytest.raises(loader.CommitUncertain, match="inspect before retrying"):
                loader.run("apply", TEST_DB, confirm=VERSION)
        else:
            assert "388 rows verified" in loader.run("apply", TEST_DB, confirm=VERSION)
        assert created is not None and set(writes) == {"INSERT"}
        writes.clear()
        # Reconcile before any retry. Each run creates and disposes its own engine.
        assert loader.run("inspect", TEST_DB) == "exact match, no changes"
        assert (
            loader.run("apply", TEST_DB, confirm=VERSION) == "exact match, no changes"
        )
        assert len(set(backends)) == 3
        assert not writes
    finally:
        if created is not None:
            with isolated_connection() as cleanup, cleanup.begin():
                remove_trial_rows(cleanup, created)
    with isolated_connection() as final:
        require_empty_test(final)
