"""Check PostgreSQL features outside autogenerate's reliable coverage."""

import pytest
from sqlalchemy import Connection, inspect

from agent_reliability.models import Base

pytestmark = pytest.mark.integration


def test_catalog(db: Connection) -> None:
    inspector = inspect(db)
    assert set(inspector.get_table_names()) == set(Base.metadata.tables) | {
        "alembic_version"
    }
    for table in Base.metadata.sorted_tables:
        columns = inspector.get_columns(table.name)
        assert [c["name"] for c in columns] == list(table.c.keys())
        for actual, col in zip(columns, table.c, strict=True):
            assert actual["nullable"] == col.nullable
            assert actual["type"].compile(db.dialect) == col.type.compile(db.dialect)
            if col.computed is not None:
                assert actual["computed"]["persisted"]
                assert (
                    actual["computed"]["sqltext"].replace("(", "").replace(")", "")
                    == "unit_price_at_purchase - unit_discount + unit_tax"
                )
            else:
                assert actual["default"] == (
                    str(col.server_default.arg) if col.server_default else None
                )
        constraints = db.exec_driver_sql(
            """SELECT conname FROM pg_constraint WHERE conrelid=%s::regclass AND convalidated""",
            (table.name,),
        )
        assert set(constraints.scalars()) == {c.name for c in table.constraints}
        for fk in inspector.get_foreign_keys(table.name):
            assert fk["options"]["ondelete"] == "RESTRICT"
    assert (
        db.exec_driver_sql(
            "SELECT count(*) FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace"
        ).scalar_one()
        == 16
    )


def test_postgres_indexes(db: Connection) -> None:
    indexes = dict(
        db.exec_driver_sql(
            """SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public'"""
        ).all()
    )
    assert "NULLS NOT DISTINCT" in indexes["uq_variants_attributes"]
    assert "UNIQUE INDEX" in indexes["uq_refunds_cancellation"]
    assert indexes["uq_refunds_cancellation"].endswith(
        "(operation_id) WHERE (order_item_id IS NULL)"
    )
    for index, columns in {
        "ix_orders_history": "customer_id, ordered_at DESC",
        "ix_tickets_history": "customer_id, created_at DESC",
        "ix_approvals_customer_status": "customer_id, status",
        "ix_refunds_order_status": "order_id, status",
        "ix_refunds_item_status": "order_item_id, status",
        "ix_replacements_item_status": "order_item_id, status",
    }.items():
        assert indexes[index].endswith(f"({columns})")
