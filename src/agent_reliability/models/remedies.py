"""Structural constraints shared by refunds and replacements."""

from uuid import UUID

from sqlalchemy import Index, String, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Constraint

from .base import (
    Base,
    Instant,
    Key,
    Money,
    Now,
    amounts,
    check,
    choices,
    labels,
    reference,
    unique,
)


def lifecycle() -> tuple[Constraint, ...]:
    return (
        choices("status", "initiated processing completed failed"),
        check(
            "completion",
            "(completed_at IS NOT NULL) = (status = 'completed') AND updated_at >= created_at AND (completed_at IS NULL OR completed_at BETWEEN created_at AND updated_at)",
        ),
        labels("failure_code"),
        check(
            "failure",
            "status = 'processing' OR (failure_code IS NOT NULL) = (status = 'failed')",
        ),
    )


class Refund(Base):
    __tablename__ = "refunds"
    refund_id: Mapped[Key]
    order_id: Mapped[UUID]
    order_item_id: Mapped[UUID | None]
    approval_id: Mapped[UUID]
    operation_id: Mapped[UUID]
    refund_type: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[int | None]
    refund_amount: Mapped[Money]
    refund_destination_type: Mapped[str] = mapped_column(String(30))
    reason_code: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20))
    idempotency_key: Mapped[UUID]
    failure_code: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    completed_at: Mapped[Instant | None]
    __table_args__ = (
        *lifecycle(),
        reference("refunds_order", "order_id", "orders"),
        reference("refunds_item", "order_id order_item_id", "order_items"),
        reference("refunds_approval", "approval_id operation_id", "action_approvals"),
        unique("refunds_key", "idempotency_key"),
        unique("refunds_operation_item", "operation_id", "order_item_id"),
        Index(
            "uq_refunds_cancellation",
            "operation_id",
            unique=True,
            postgresql_where=text("order_item_id IS NULL"),
        ),
        choices("refund_destination_type", "original_source verified_cod"),
        check(
            "kind",
            "(refund_type = 'item_return' AND order_item_id IS NOT NULL AND quantity IS NOT NULL AND quantity > 0 AND reason_code IN ('damaged','defective','incorrect_product','change_of_mind','size_issue','colour_preference')) OR (refund_type = 'order_cancellation' AND order_item_id IS NULL AND quantity IS NULL AND reason_code = 'order_cancellation')",
        ),
        amounts("refund_amount"),
        check("positive", "refund_amount > 0"),
        Index("ix_refunds_order_status", "order_id", "status"),
        Index("ix_refunds_item_status", "order_item_id", "status"),
    )


class Replacement(Base):
    __tablename__ = "replacements"
    replacement_id: Mapped[Key]
    order_item_id: Mapped[UUID]
    replacement_variant_id: Mapped[UUID]
    approval_id: Mapped[UUID]
    quantity: Mapped[int]
    replacement_type: Mapped[str] = mapped_column(String(30))
    reason_code: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20))
    idempotency_key: Mapped[UUID]
    failure_code: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    completed_at: Mapped[Instant | None]
    __table_args__ = (
        *lifecycle(),
        reference("replacements_item", "order_item_id", "order_items"),
        reference(
            "replacements_variant",
            "replacement_variant_id",
            "product_variants",
            "variant_id",
        ),
        reference(
            "replacements_approval",
            "approval_id idempotency_key",
            "action_approvals",
            "approval_id operation_id",
        ),
        unique("replacements_approval", "approval_id"),
        unique("replacements_key", "idempotency_key"),
        check("quantity", "quantity > 0"),
        choices(
            "replacement_type",
            "same_product size_exchange colour_exchange size_colour_exchange",
        ),
        choices(
            "reason_code",
            "damaged defective incorrect_product size_issue colour_preference",
        ),
        Index("ix_replacements_item_status", "order_item_id", "status"),
    )
