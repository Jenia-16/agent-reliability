"""Guarded local Core loader. Only confirmed apply can persist rows."""

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy

from sqlalchemy import Connection, inspect
from sqlalchemy.exc import SQLAlchemyError

from ..config import load_settings
from ..database import create_db_engine
from ..migration_target import (
    DEV_DB,
    DEV_SEED_SELECTOR,
    TEST_DB,
    compose_cluster,
    guard_business_tables,
    isolated_connection,
    require_local,
    verify_development,
    verify_test,
)
from ..models import Base
from .dataset import fingerprint, generate
from .definitions import VERSION, Dataset, Row, net
from .validation import validate

V1_DIGEST = "37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638"


class Conflict(RuntimeError):
    """The stored rows do not exactly represent v1."""


class CommitUncertain(RuntimeError):
    """Commit was attempted. Reconcile through an independent inspection."""


def same_value(expected: object, actual: object) -> bool:
    """Keep JSON booleans distinct from numbers, ignoring object key order."""
    if isinstance(expected, (dict, list)):
        return json.dumps(expected, sort_keys=True) == json.dumps(
            actual, sort_keys=True
        )
    return type(actual) is type(expected) and expected == actual


def expected_row(name: str, row: Row) -> Row:
    if name == "order_items":
        return {**row, "unit_net_amount": net(row)}
    return row


def _check_columns(connection: Connection) -> None:
    columns = inspect(connection).get_multi_columns(schema="public")
    for table in Base.metadata.sorted_tables:
        actual = columns.get(("public", table.name), [])
        if [c["name"] for c in actual] != list(table.c.keys()):
            raise RuntimeError("Unexpected table columns")
        for found, col in zip(actual, table.c, strict=True):
            if (
                found["nullable"] != col.nullable
                or found["type"].compile(connection.dialect)
                != col.type.compile(connection.dialect)
                or bool(found.get("computed")) != (col.computed is not None)
            ):
                raise RuntimeError("Unexpected column definition")
            if col.computed is not None:
                computed = found["computed"]
                expression = computed["sqltext"].replace("(", "").replace(")", "")
                if not computed["persisted"] or expression != str(col.computed.sqltext):
                    raise RuntimeError("Unexpected generated column")


def _compare(connection: Connection, data: Dataset) -> bool:
    """Return False only for nine empty tables. Reject any other non-match."""
    if not any(
        connection.execute(t.select().limit(1)).first() is not None
        for t in Base.metadata.sorted_tables
    ):
        return False

    # Reattach only non-persisted historical evidence for the fixture audit.
    observed = Dataset(opening=deepcopy(data.opening), history=deepcopy(data.history))
    for table in Base.metadata.sorted_tables:
        name = table.name
        pk = next(iter(table.primary_key.columns)).name
        expected = data.tables[name]
        aliases = {row[pk]: key for key, row in expected.items()}
        for record in connection.execute(table.select()).mappings():
            key = aliases.pop(record[pk], None)
            if key is None:
                raise Conflict(f"Unexpected record in {name}")
            row = expected_row(name, expected[key])
            for field, value in row.items():
                if not same_value(value, record[field]):
                    raise Conflict(f"Mismatch in {name}.{field}")
            observed.tables[name][key] = dict(record)
            observed.tables[name][key].pop("unit_net_amount", None)
        if aliases:
            raise Conflict(f"Missing records in {name}")
    validate(observed)
    return True


def _require_selector(target: str | None, confirm: str | None) -> None:
    test = os.getenv("SHOPSPHERE_TEST_DB")
    development = os.getenv(DEV_SEED_SELECTOR)
    if target == TEST_DB and test == TEST_DB and development is None:
        return
    if (
        target == DEV_DB
        and development == DEV_DB
        and test is None
        and confirm == VERSION
    ):
        return
    raise ValueError("Select exactly one approved seed target and dataset")


@contextmanager
def _development_connection() -> Iterator[Connection]:
    settings = load_settings()
    require_local(settings)
    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()


def _guard(
    connection: Connection,
    data: Dataset,
    *,
    write: bool,
    target: str = TEST_DB,
    confirm: str | None = None,
) -> None:
    """Recheck the pinned dataset and target inside the caller's transaction."""
    _require_selector(target, confirm)
    if fingerprint(data) != V1_DIGEST:
        raise ValueError("Unexpected offline fixture fingerprint")
    if target == DEV_DB:
        verify_development(connection, compose_cluster(), "check")
    else:
        verify_test(connection, compose_cluster())
    guard_business_tables(connection, write=write)
    _check_columns(connection)


def _process(
    connection: Connection,
    data: Dataset,
    *,
    write: bool,
    target: str = TEST_DB,
    confirm: str | None = None,
) -> str:
    """Compare and optionally insert under the caller's transaction."""
    _guard(connection, data, write=write, target=target, confirm=confirm)
    if _compare(connection, data):
        return "exact match, no changes"
    if not write:
        return "empty"
    for table in Base.metadata.sorted_tables:
        connection.execute(table.insert(), list(data.tables[table.name].values()))
    if not _compare(connection, data):
        raise Conflict("Missing data after insertion")
    total = sum(map(len, data.tables.values()))
    return f"{total} rows verified across {len(data.tables)} tables"


def run(mode: str, target: str | None, *, confirm: str | None = None) -> str:
    """Use the same comparison and transaction boundary on both guarded targets."""
    _require_selector(target, confirm)
    development = target == DEV_DB
    if (
        mode not in ("inspect", "verify", "apply")
        or (development and mode == "verify")
        or confirm != (VERSION if development or mode == "apply" else None)
    ):
        raise ValueError("Invalid seed mode or confirmation")
    data = generate()
    validate(data)
    connect = _development_connection if development else isolated_connection
    with connect() as connection:
        transaction = connection.begin()
        try:
            if mode == "inspect":
                connection.exec_driver_sql(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                )
            result = _process(
                connection,
                data,
                write=mode != "inspect",
                target=target,
                confirm=confirm,
            )
            if mode == "apply":
                try:
                    transaction.commit()
                except (SQLAlchemyError, OSError) as exc:
                    raise CommitUncertain(
                        "Commit outcome unknown. Reconnect and inspect before retrying."
                    ) from exc
        finally:
            if transaction.is_active:
                transaction.rollback()
    return result
