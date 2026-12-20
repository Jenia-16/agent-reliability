"""Authorization and detached results against the rollback-only v1 fixture."""

from dataclasses import FrozenInstanceError, asdict
from datetime import UTC
from decimal import Decimal

import pytest
from sqlalchemy import Connection, event, update

from agent_reliability.models import Customer
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import (
    BusinessError,
    CustomerContext,
    CustomerSummary,
    OrderService,
    ReplacementStatus,
)

pytestmark = pytest.mark.integration


def subject(alias: str) -> CustomerContext:
    return CustomerContext(uid(alias))


def test_owner_views_and_no_writes(lookups: OrderService, db: Connection) -> None:
    statements = []

    def capture(conn, cursor, statement, parameters, context, many):
        statements.append(statement.split()[0].upper())

    event.listen(db, "before_cursor_execute", capture)
    try:
        customer = lookups.get_customer(subject("C02"))
        assert customer == CustomerSummary("silver", AS_OF)
        assert set(asdict(customer)) == {"membership_tier", "observed_at"}
        assert lookups.list_customer_orders(subject("C32")) == ()
        orders = lookups.list_customer_orders(subject("C02"))
        assert isinstance(orders, tuple)
        assert [o.order_reference for o in orders] == [
            "SS-26-10046",
            "SS-26-10002",
            "SS-26-10032",
        ]
        assert all(
            o.observed_at == AS_OF and o.ordered_at.tzinfo is UTC for o in orders
        )
        result = lookups.get_order(subject("C02"), "SS-26-10032")
        assert result.summary == orders[-1]
        assert result.summary.order_status == "shipped"
        assert result.tracking_reference == "DEMO-TRACK-0032"
        assert result.delivered_at is None
        assert isinstance(result.items, tuple)
        assert set(asdict(result)) == {
            "summary",
            "payment_status",
            "tracking_reference",
            "expected_delivery_at",
            "shipped_at",
            "delivered_at",
            "cancelled_at",
            "items",
        }
        with pytest.raises(FrozenInstanceError):
            result.items[0].quantity = 5
        missing = lookups.get_order(subject("C05"), "SS-26-10035")
        assert missing.tracking_reference is missing.expected_delivery_at is None
        history = lookups.get_order(subject("C01"), "SS-26-10031")
        assert len(history.items) == 2
        order = lookups.get_order(subject("C07"), "SS-26-10007")
        line = next(item for item in order.items if item.order_item_id == uid("O07.1"))
        assert line.unit_net_amount == Decimal("199.00")
        assert line.quantity == 3
        assert line.replacements == (ReplacementStatus(1, "completed"),)
    finally:
        event.remove(db, "before_cursor_execute", capture)
    assert set(statements) == {"SAVEPOINT", "SELECT", "RELEASE"}
    assert statements.count("SELECT") == 7


def test_indistinguishable_denials(lookups: OrderService, db: Connection) -> None:
    owner = subject("C01")
    reference = "SS-26-10001"
    assert lookups.get_order(owner, reference).summary.order_reference == reference
    errors = []

    def denied(call, *args):
        with pytest.raises(BusinessError) as caught:
            call(*args)
        error = caught.value
        errors.append((error.code.value, str(error), repr(error)))

    denied(lookups.get_order, subject("C02"), reference)
    denied(lookups.get_order, owner, "UNKNOWN")
    for context in (subject("C31"), subject("missing")):
        denied(lookups.get_customer, context)
        denied(lookups.list_customer_orders, context)
        denied(lookups.get_order, context, reference)
    db.execute(
        update(Customer)
        .where(Customer.customer_id == owner.customer_id)
        .values(is_active=False)
    )
    denied(lookups.get_customer, owner)
    denied(lookups.list_customer_orders, owner)
    denied(lookups.get_order, owner, reference)
    assert len(set(errors)) == 1
    assert errors[0][:2] == ("NOT_FOUND_OR_UNAUTHORIZED",) * 2
    assert reference not in errors[0][2]
