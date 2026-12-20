"""Purchase history and generated per-unit amounts."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Computed, Index, String, desc
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base,
    Document,
    Instant,
    Key,
    Money,
    Now,
    amounts,
    check,
    choices,
    labels,
    objects,
    reference,
    unique,
)


class Order(Base):
    __tablename__ = "orders"
    order_id: Mapped[Key]
    order_reference: Mapped[str] = mapped_column(String(40))
    customer_id: Mapped[UUID]
    order_status: Mapped[str] = mapped_column(String(20))
    payment_method: Mapped[str] = mapped_column(String(20))
    payment_status: Mapped[str] = mapped_column(String(25))
    item_subtotal: Mapped[Money]
    shipping_charge: Mapped[Money]
    platform_fee: Mapped[Money]
    total_amount: Mapped[Money]
    amount_paid: Mapped[Money]
    ordered_at: Mapped[Instant]
    expected_delivery_at: Mapped[Instant | None]
    shipped_at: Mapped[Instant | None]
    delivered_at: Mapped[Instant | None]
    cancelled_at: Mapped[Instant | None]
    tracking_reference: Mapped[str | None] = mapped_column(String(100))
    cancellation_approval_id: Mapped[UUID | None]
    cancellation_idempotency_key: Mapped[UUID | None]
    updated_at: Mapped[Now]
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order", passive_deletes="all"
    )
    __table_args__ = (
        reference("orders_customer", "customer_id", "customers"),
        reference(
            "orders_approval",
            "cancellation_approval_id cancellation_idempotency_key customer_id",
            "action_approvals",
            "approval_id operation_id customer_id",
        ),
        unique("orders_reference", "order_reference"),
        unique("orders_owner", "order_id", "customer_id"),
        unique("orders_approval", "cancellation_approval_id"),
        unique("orders_operation", "cancellation_idempotency_key"),
        labels("order_reference", "tracking_reference"),
        choices("order_status", "pending confirmed shipped delivered cancelled"),
        choices("payment_method", "upi credit_card debit_card net_banking cod"),
        choices("payment_status", "unpaid paid failed partially_refunded refunded"),
        amounts(
            "item_subtotal",
            "shipping_charge",
            "platform_fee",
            "total_amount",
            "amount_paid",
        ),
        check("total", "total_amount = item_subtotal + shipping_charge + platform_fee"),
        check(
            "collection",
            "CASE WHEN payment_status IN ('unpaid','failed') THEN amount_paid = 0 ELSE amount_paid = total_amount AND amount_paid > 0 END",
        ),
        check(
            "cancellation",
            " AND ".join(
                f"({field} IS NOT NULL) = (order_status = 'cancelled')"
                for field in (
                    "cancelled_at",
                    "cancellation_approval_id",
                    "cancellation_idempotency_key",
                )
            ),
        ),
        check(
            "delivery",
            "(shipped_at IS NOT NULL) = (order_status IN ('shipped','delivered')) AND (delivered_at IS NOT NULL) = (order_status = 'delivered')",
        ),
        check(
            "timeline",
            "updated_at >= greatest(ordered_at, shipped_at, delivered_at, cancelled_at) AND ordered_at <= least(shipped_at, cancelled_at, expected_delivery_at, updated_at) AND (delivered_at IS NULL OR delivered_at >= shipped_at)",
        ),
        Index("ix_orders_history", "customer_id", desc("ordered_at")),
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    order_item_id: Mapped[Key]
    order_id: Mapped[UUID]
    variant_id: Mapped[UUID]
    quantity: Mapped[int]
    unit_price_at_purchase: Mapped[Money]
    unit_discount: Mapped[Money]
    unit_tax: Mapped[Money]
    unit_net_amount: Mapped[Money] = mapped_column(
        Computed("unit_price_at_purchase - unit_discount + unit_tax", persisted=True)
    )
    return_policy_snapshot: Mapped[Document | None]
    replacement_policy_snapshot: Mapped[Document | None]
    created_at: Mapped[Now]
    order: Mapped[Order] = relationship(back_populates="items")
    __table_args__ = (
        reference("items_order", "order_id", "orders"),
        reference("items_variant", "variant_id", "product_variants"),
        unique("items_order_item", "order_id", "order_item_id"),
        check("quantity", "quantity > 0"),
        check("discount", "unit_discount <= unit_price_at_purchase"),
        amounts(
            "unit_price_at_purchase", "unit_discount", "unit_tax", "unit_net_amount"
        ),
        objects("return_policy_snapshot", "replacement_policy_snapshot"),
    )
