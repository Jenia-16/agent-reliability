"""Cross-check the pure calculations with stored PostgreSQL facts only."""

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from agent_reliability.models import (
    ActionApproval,
    Order,
    OrderItem,
    Refund,
    Replacement,
)
from agent_reliability.services.accounting import (
    RefundEntry,
    item_amount,
    order_total,
    payment_balance,
    unit_net_amount,
)
from agent_reliability.services.eligibility import price_matches
from agent_reliability.services.policies import check_terms_at, read_snapshot

pytestmark = pytest.mark.integration


def test_stored_amounts_and_policies(service_sessions: sessionmaker[Session]) -> None:
    with service_sessions.begin() as session:
        items = session.scalars(select(OrderItem)).all()
        assert len(items) == 124
        for item in items:
            read_snapshot("return", item.return_policy_snapshot)
            read_snapshot("replacement", item.replacement_policy_snapshot)
            assert (
                unit_net_amount(
                    item.unit_price_at_purchase, item.unit_discount, item.unit_tax
                )
                == item.unit_net_amount
            )

        orders = session.scalars(select(Order)).all()
        refunds = session.scalars(select(Refund)).all()
        assert len(orders) == 56
        for order in orders:
            lines = [
                (i.quantity, i.unit_net_amount)
                for i in items
                if i.order_id == order.order_id
            ]
            assert order_total(lines, order.shipping_charge, order.platform_fee) == (
                order.item_subtotal,
                order.total_amount,
            )
            entries = [
                RefundEntry(r.refund_amount, r.status)
                for r in refunds
                if r.order_id == order.order_id
            ]
            result = payment_balance(
                order.total_amount,
                order.amount_paid,
                entries,
                collection_failed=order.payment_status == "failed",
            )
            assert result.payment_status == order.payment_status


def test_initiation_terms(service_sessions: sessionmaker[Session]) -> None:
    with service_sessions.begin() as session:
        returns = session.execute(
            select(Refund, OrderItem, Order.delivered_at)
            .select_from(Refund)
            .join(OrderItem, OrderItem.order_item_id == Refund.order_item_id)
            .join(Order, Order.order_id == OrderItem.order_id)
        ).all()
        assert len(returns) == 11
        for row, line, delivered in returns:
            assert check_terms_at(
                "return",
                line.return_policy_snapshot,
                delivered,
                row.reason_code,
                row.created_at,
            ).eligible
            assert item_amount(row.quantity, line.unit_net_amount) == row.refund_amount

        replacements = session.execute(
            select(
                Replacement,
                OrderItem,
                Order.delivered_at,
                ActionApproval.action_parameters,
            )
            .select_from(Replacement)
            .join(OrderItem, OrderItem.order_item_id == Replacement.order_item_id)
            .join(Order, Order.order_id == OrderItem.order_id)
            .join(ActionApproval, ActionApproval.approval_id == Replacement.approval_id)
        ).all()
        assert len(replacements) == 10
        for row, line, delivered, params in replacements:
            assert check_terms_at(
                "replacement",
                line.replacement_policy_snapshot,
                delivered,
                row.reason_code,
                row.created_at,
                replacement_type=row.replacement_type,
            ).eligible
            offer = (
                Decimal(params["target_price"]) if "target_price" in params else None
            )
            assert price_matches(row.replacement_type, line.unit_net_amount, offer)
