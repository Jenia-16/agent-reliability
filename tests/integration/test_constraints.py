"""Synthetic records exist only inside rolled-back PostgreSQL transactions."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Connection
from sqlalchemy.exc import DataError, IntegrityError

from agent_reliability.database import create_session_factory
from agent_reliability.models import Base, Product, ProductVariant

pytestmark = pytest.mark.integration
START = datetime(2025, 1, 1, tzinfo=UTC)
MINUTE = timedelta(minutes=1)
Row = dict[str, Any]


def insert(db: Connection, name: str, values: Row) -> Row:
    table = Base.metadata.tables[name]
    return dict(
        db.execute(table.insert().values(**values).returning(table)).mappings().one()
    )


def reject(db: Connection, name: str, values: Row, constraint: str) -> None:
    """Use savepoints so expected errors cannot invalidate the outer transaction."""
    with pytest.raises(IntegrityError) as caught, db.begin_nested():
        insert(db, name, values)
    assert caught.value.orig.diag.constraint_name == constraint


CUSTOMER = {
    "name": "Test",
    "email": "test@example.invalid",
    "membership_tier": "standard",
}
PRODUCT = {"name": "Sample", "category": "Books"}
ORDER = {
    "order_reference": "ORD-1",
    "order_status": "confirmed",
    "payment_method": "upi",
    "payment_status": "paid",
    "item_subtotal": 10,
    "shipping_charge": 1,
    "platform_fee": 1,
    "total_amount": 12,
    "amount_paid": 12,
    "ordered_at": START,
}
APPROVAL = {
    "action_type": "initiate_refund",
    "action_parameters": {"schema_version": 1},
    "status": "pending",
    "created_at": START,
    "expires_at": START + 30 * MINUTE,
}


@pytest.fixture
def rows(db: Connection) -> dict[str, Row]:
    customer = insert(db, "customers", CUSTOMER)
    owner = {"customer_id": customer["customer_id"]}
    product = insert(db, "products", PRODUCT)
    variant = {
        "product_id": product["product_id"],
        "sku": "SKU-1",
        "current_price": 10,
        "stock_quantity": 1,
    }
    variant_id = insert(db, "product_variants", variant)["variant_id"]
    order = ORDER | owner
    order_id = insert(db, "orders", order)["order_id"]
    item = {
        "order_id": order_id,
        "variant_id": variant_id,
        "quantity": 1,
        "unit_price_at_purchase": 11,
        "unit_discount": Decimal("1.50"),
        "unit_tax": Decimal("0.50"),
    }
    purchase = insert(db, "order_items", item)
    assert purchase["unit_net_amount"] == Decimal("10.00")
    item_id = purchase["order_item_id"]
    approval = APPROVAL | owner | {"operation_id": uuid4()}
    grant = insert(db, "action_approvals", approval)
    binding = {
        "approval_id": grant["approval_id"],
        "operation_id": grant["operation_id"],
    }
    refund = dict(
        **binding,
        order_id=order_id,
        order_item_id=item_id,
        refund_type="item_return",
        quantity=1,
        refund_amount=10,
        refund_destination_type="original_source",
        reason_code="damaged",
        status="initiated",
        idempotency_key=uuid4(),
    )
    ticket = dict(
        **owner,
        order_id=order_id,
        order_item_id=item_id,
        authorization_source="explicit_request",
        reason_code="PR13",
        description="Help",
        priority="low",
        status="open",
        idempotency_key=uuid4(),
    )
    replacement = {
        "order_item_id": item_id,
        "replacement_variant_id": variant_id,
        "approval_id": grant["approval_id"],
        "idempotency_key": grant["operation_id"],
        "quantity": 1,
        "replacement_type": "same_product",
        "reason_code": "damaged",
        "status": "initiated",
    }
    return {
        "customers": customer,
        "product_variants": variant,
        "orders": order,
        "order_items": item,
        "action_approvals": approval,
        "refunds": refund,
        "support_tickets": ticket,
        "replacements": replacement,
    }


def test_keys_and_deletion(db: Connection, rows: dict[str, Row]) -> None:
    customer = rows["customers"]
    assert customer["is_active"] and not customer["refund_destination_verified"]
    reject(
        db, "customers", customer | {"email": "other@example.invalid"}, "pk_customers"
    )
    reject(db, "customers", CUSTOMER, "uq_customers_email")
    reject(db, "orders", rows["orders"], "uq_orders_reference")
    reject(
        db,
        "product_variants",
        rows["product_variants"] | {"size": "L"},
        "uq_variants_sku",
    )
    reject(db, "action_approvals", rows["action_approvals"], "uq_approvals_operation")
    with pytest.raises(IntegrityError) as error, db.begin_nested():
        db.execute(Base.metadata.tables["orders"].delete())
    assert error.value.orig.diag.constraint_name == "fk_items_order"


@pytest.mark.parametrize("attributes", [{}, {"size": "M"}, {"colour": "Blue"}])
def test_variant_nulls(db: Connection, rows: dict[str, Row], attributes: Row) -> None:
    variant = rows["product_variants"] | attributes
    if attributes:
        insert(db, "product_variants", variant | {"sku": "SKU-2"})
    reject(db, "product_variants", variant | {"sku": "SKU-3"}, "uq_variants_attributes")


@pytest.mark.parametrize("value", ["Infinity", "-Infinity"])
def test_infinite_money(db: Connection, rows: dict[str, Row], value: str) -> None:
    with pytest.raises(DataError) as caught, db.begin_nested():
        insert(
            db,
            "product_variants",
            rows["product_variants"]
            | {"sku": "ALT", "size": "S", "current_price": Decimal(value)},
        )
    assert caught.value.orig.sqlstate == "22003"


@pytest.mark.parametrize(
    ("table", "changes", "constraint"),
    [
        ("product_variants", {"stock_quantity": -1}, "ck_product_variants_stock"),
        ("product_variants", {"current_price": -1}, "ck_product_variants_amounts"),
        (
            "product_variants",
            {"current_price": Decimal("NaN")},
            "ck_product_variants_amounts",
        ),
        ("orders", {"order_status": "bogus"}, "ck_orders_order_status"),
        ("orders", {"amount_paid": 11}, "ck_orders_collection"),
        ("orders", {"item_subtotal": 9}, "ck_orders_total"),
        (
            "orders",
            {"order_status": "cancelled", "cancelled_at": START},
            "ck_orders_cancellation",
        ),
        ("orders", {"order_status": "shipped"}, "ck_orders_delivery"),
        ("orders", {"expected_delivery_at": START - MINUTE}, "ck_orders_timeline"),
        ("order_items", {"quantity": 0}, "ck_order_items_quantity"),
        # Discount exceeds 11.00 but tax keeps the generated amount nonnegative.
        ("order_items", {"unit_discount": Decimal("11.25")}, "ck_order_items_discount"),
        ("order_items", {"unit_tax": -1}, "ck_order_items_amounts"),
        ("order_items", {"variant_id": uuid4()}, "fk_items_variant"),
        ("order_items", {"return_policy_snapshot": []}, "ck_order_items_objects"),
        ("refunds", {"quantity": None}, "ck_refunds_kind"),
        ("refunds", {"quantity": 0}, "ck_refunds_kind"),
        ("refunds", {"refund_type": "order_cancellation"}, "ck_refunds_kind"),
        ("refunds", {"refund_amount": 0}, "ck_refunds_positive"),
        ("refunds", {"refund_amount": Decimal("NaN")}, "ck_refunds_amounts"),
        ("refunds", {"operation_id": uuid4()}, "fk_refunds_approval"),
        ("refunds", {"status": "failed"}, "ck_refunds_failure"),
        ("refunds", {"status": "completed"}, "ck_refunds_completion"),
        ("replacements", {"quantity": 0}, "ck_replacements_quantity"),
        (
            "replacements",
            {"reason_code": "change_of_mind"},
            "ck_replacements_reason_code",
        ),
        ("replacements", {"idempotency_key": uuid4()}, "fk_replacements_approval"),
        (
            "replacements",
            {"status": "completed", "completed_at": START},
            "ck_replacements_completion",
        ),
        ("support_tickets", {"order_id": None}, "ck_support_tickets_item"),
        ("support_tickets", {"status": "resolved"}, "ck_support_tickets_resolution"),
        (
            "support_tickets",
            {"authorization_source": "confirmed_approval"},
            "ck_support_tickets_authority",
        ),
        ("support_tickets", {"description": "  "}, "ck_support_tickets_labels"),
        ("action_approvals", {"action_parameters": []}, "ck_action_approvals_objects"),
        ("action_approvals", {"status": "approved"}, "ck_action_approvals_grant"),
        (
            "action_approvals",
            {"expires_at": START + 29 * MINUTE},
            "ck_action_approvals_deadline",
        ),
        (
            "action_approvals",
            {
                "status": "approved",
                "approved_at": START + 30 * MINUTE,
                "expires_at": START + 45 * MINUTE,
            },
            "ck_action_approvals_deadline",
        ),
        (
            "action_approvals",
            {
                "status": "consumed",
                "approved_at": START + 15 * MINUTE,
                "consumed_at": START + 30 * MINUTE,
            },
            "ck_action_approvals_consumption",
        ),
    ],
)
def test_invalid_rows(
    db: Connection, rows: dict[str, Row], table: str, changes: Row, constraint: str
) -> None:
    reject(db, table, rows[table] | changes, constraint)


def test_composite_keys(db: Connection, rows: dict[str, Row]) -> None:
    other = insert(db, "customers", CUSTOMER | {"email": "other@example.invalid"})[
        "customer_id"
    ]
    order = insert(db, "orders", rows["orders"] | {"order_reference": "ORD-2"})
    different_order = {"order_id": order["order_id"]}
    ticket = rows["support_tickets"]
    reject(db, "support_tickets", ticket | {"customer_id": other}, "fk_tickets_order")
    reject(db, "support_tickets", ticket | different_order, "fk_tickets_item")
    reject(db, "refunds", rows["refunds"] | different_order, "fk_refunds_item")
    refund = rows["refunds"]
    confirmed = ticket | {
        "authorization_source": "confirmed_approval",
        "order_id": None,
        "order_item_id": None,
        "approval_id": refund["approval_id"],
        "idempotency_key": refund["operation_id"],
    }
    reject(
        db,
        "support_tickets",
        confirmed | {"customer_id": other},
        "fk_tickets_approval",
    )
    insert(db, "support_tickets", confirmed)
    cancelled = rows["orders"] | {
        "order_reference": "ORD-3",
        "order_status": "cancelled",
        "cancelled_at": START,
        "cancellation_approval_id": refund["approval_id"],
        "cancellation_idempotency_key": refund["operation_id"],
    }
    reject(db, "orders", cancelled | {"customer_id": other}, "fk_orders_approval")
    reject(
        db,
        "orders",
        cancelled | {"cancellation_idempotency_key": None},
        "ck_orders_cancellation",
    )
    insert(db, "orders", cancelled)


@pytest.mark.parametrize("cancellation", [True, False])
def test_refund_uniqueness(
    db: Connection, rows: dict[str, Row], cancellation: bool
) -> None:
    refund = rows["refunds"]
    if cancellation:
        refund = refund | {
            "refund_type": "order_cancellation",
            "reason_code": "order_cancellation",
            "order_item_id": None,
            "quantity": None,
        }
        reject(db, "refunds", refund | {"quantity": 1}, "ck_refunds_kind")
    insert(db, "refunds", refund)
    reject(
        db,
        "refunds",
        refund | {"idempotency_key": uuid4()},
        "uq_refunds_cancellation" if cancellation else "uq_refunds_operation_item",
    )
    if not cancellation:
        second = insert(db, "order_items", rows["order_items"])
        insert(
            db,
            "refunds",
            refund
            | {"order_item_id": second["order_item_id"], "idempotency_key": uuid4()},
        )


def test_lifecycle_shapes(db: Connection, rows: dict[str, Row]) -> None:
    for status in ("approved", "expired", "consumed"):
        approval = rows["action_approvals"] | {
            "operation_id": uuid4(),
            "status": status,
            "approved_at": START + 15 * MINUTE,
        }
        if status == "consumed":
            approval["consumed_at"] = START + 29 * MINUTE
        insert(db, "action_approvals", approval)
    insert(
        db,
        "replacements",
        rows["replacements"] | {"status": "processing", "failure_code": "review"},
    )
    insert(db, "support_tickets", rows["support_tickets"])


def test_orm_relationship(db: Connection) -> None:
    factory = create_session_factory(db.engine)
    with factory(bind=db, join_transaction_mode="create_savepoint") as session:
        product = Product(name="Sample", category="Books")
        variant = ProductVariant(
            sku="ORM", current_price=Decimal("12.34"), stock_quantity=1
        )
        product.variants.append(variant)
        session.add(product)
        session.flush()
        key = variant.variant_id
        session.expire_all()
        stored = session.get(ProductVariant, key)
        assert stored.product is product
        assert stored.current_price == Decimal("12.34")
        assert product.variants == [stored]
