"""Live tests on the marked disposable database. Every seed transaction rolls back."""

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import Connection, event, func, select
from sqlalchemy.exc import OperationalError

from agent_reliability.migration_target import (
    TEST_DB,
    isolated_connection,
    require_empty_test,
)
from agent_reliability.models import Base
from agent_reliability.seed import loader
from agent_reliability.seed.dataset import generate

pytestmark = pytest.mark.integration
tables = Base.metadata.tables


def assert_empty(db: Connection) -> None:
    for t in tables.values():
        assert db.execute(t.select().limit(1)).first() is None


def test_round_trip_noop_and_generated_values(db: Connection) -> None:
    data = generate()
    assert "388 rows verified" in loader._process(db, data, write=True)
    for name, rows in data.tables.items():
        assert db.scalar(select(func.count()).select_from(tables[name])) == len(rows)
    items = tables["order_items"].c
    assert db.scalar(
        select(items.unit_net_amount).where(
            items.order_item_id == data.tables["order_items"]["O06.1"]["order_item_id"]
        )
    ) == Decimal("1000.00")
    assert db.scalar(select(func.sum(items.quantity * items.unit_net_amount))) == sum(
        o["item_subtotal"] for o in data.tables["orders"].values()
    )
    with pytest.raises(RuntimeError, match="empty business tables"):
        require_empty_test(db)
    statements = []

    def capture(conn, cursor, statement, params, context, many):
        if context.isinsert or context.isupdate or context.isdelete:
            statements.append(statement)

    event.listen(db, "before_cursor_execute", capture)
    try:
        assert loader._process(db, data, write=True) == "exact match, no changes"
    finally:
        event.remove(db, "before_cursor_execute", capture)
    assert not statements


@pytest.mark.parametrize("kind", ["partial", "unrelated", "changed", "extra", "json"])
def test_conflicts_preserved(db: Connection, kind: str) -> None:
    data = generate()
    customers = tables["customers"]
    first = data.tables["customers"]["C01"]
    if kind in ("partial", "unrelated"):
        row = first.copy()
        if kind == "unrelated":
            row.update(customer_id=uuid4(), email="unrelated@example.com")
        db.execute(customers.insert(), row)
    else:
        loader._process(db, data, write=True)
        if kind == "changed":
            db.execute(
                customers.update()
                .where(customers.c.customer_id == first["customer_id"])
                .values(name="Changed fixture")
            )
        elif kind == "extra":
            db.execute(
                customers.insert(),
                {**first, "customer_id": uuid4(), "email": "extra@example.com"},
            )
        else:
            approvals = tables["action_approvals"]
            auth = data.tables["action_approvals"]["A/X07"]
            params = {**auth["action_parameters"], "quantity": True}
            db.execute(
                approvals.update()
                .where(approvals.c.approval_id == auth["approval_id"])
                .values(action_parameters=params)
            )

    def snapshot():
        return [
            db.execute(t.select().order_by(*t.primary_key.columns)).all()
            for t in Base.metadata.sorted_tables
        ]

    before = snapshot()
    with pytest.raises(loader.Conflict):
        loader._process(db, data, write=True)
    assert snapshot() == before


@pytest.mark.parametrize("failure", ["interrupted", "readback"])
def test_command_rollback(monkeypatch, db: Connection, failure: str) -> None:
    if failure == "interrupted":
        original = Connection.execute

        def interrupt(conn, statement, *args, **kwargs):
            if (
                getattr(statement, "is_insert", False)
                and statement.table.name == "order_items"
            ):
                assert (
                    conn.scalar(select(func.count()).select_from(tables["orders"]))
                    == 56
                )
                raise KeyboardInterrupt
            return original(conn, statement, *args, **kwargs)

        monkeypatch.setattr(Connection, "execute", interrupt)
        with pytest.raises(KeyboardInterrupt):
            loader.run("verify", TEST_DB)
    else:
        original = loader.expected_row

        def wrong_net(name, row):
            expected = original(name, row)
            if name == "order_items":
                expected["unit_net_amount"] += Decimal("0.01")
            return expected

        monkeypatch.setattr(loader, "expected_row", wrong_net)
        with pytest.raises(loader.Conflict, match="unit_net_amount"):
            loader.run("verify", TEST_DB)
    assert_empty(db)


def test_read_only_inspection_and_successful_rollback(
    db: Connection, monkeypatch
) -> None:
    original = loader._compare
    modes = []

    def record_mode(conn, data):
        modes.append(conn.exec_driver_sql("SHOW transaction_read_only").scalar_one())
        return original(conn, data)

    monkeypatch.setattr(loader, "_compare", record_mode)
    assert loader.run("inspect", TEST_DB) == "empty"
    assert "388 rows verified" in loader.run("verify", TEST_DB)
    assert modes == ["on", "off", "off"]
    assert_empty(db)


def test_contention(db: Connection) -> None:
    # A second backend cannot take the loader's writer lock until release.
    db.exec_driver_sql("LOCK TABLE public.customers IN SHARE ROW EXCLUSIVE MODE")
    with isolated_connection() as contender:
        try:
            with pytest.raises(OperationalError) as caught:
                loader._process(contender, generate(), write=True)
            assert caught.value.orig.sqlstate == "55P03"
        finally:
            contender.rollback()
    assert_empty(db)
