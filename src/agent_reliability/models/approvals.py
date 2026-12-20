"""Approval row shape and exact deadlines. Services enforce transitions."""

from uuid import UUID

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import (
    Base,
    Document,
    Instant,
    Key,
    Now,
    check,
    choices,
    objects,
    reference,
    unique,
)


class ActionApproval(Base):
    __tablename__ = "action_approvals"
    approval_id: Mapped[Key]
    operation_id: Mapped[UUID]
    customer_id: Mapped[UUID]
    action_type: Mapped[str] = mapped_column(String(30))
    action_parameters: Mapped[Document]
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[Now]
    approved_at: Mapped[Instant | None]
    expires_at: Mapped[Instant]
    consumed_at: Mapped[Instant | None]
    __table_args__ = (
        reference("approvals_customer", "customer_id", "customers"),
        unique("approvals_operation", "operation_id"),
        unique("approvals_pair", "approval_id", "operation_id"),
        unique("approvals_owner", "approval_id", "operation_id", "customer_id"),
        objects("action_parameters"),
        choices(
            "action_type",
            "cancel_order initiate_refund initiate_replacement create_support_ticket",
        ),
        choices("status", "pending approved consumed rejected expired"),
        check(
            "grant",
            "(status = 'expired' OR (approved_at IS NOT NULL) = (status IN ('approved','consumed'))) AND (consumed_at IS NOT NULL) = (status = 'consumed')",
        ),
        check(
            "deadline",
            "isfinite(created_at) AND isfinite(expires_at) AND ((approved_at IS NULL AND expires_at = created_at + interval '30 minutes') OR (approved_at IS NOT NULL AND approved_at >= created_at AND approved_at < created_at + interval '30 minutes' AND expires_at = approved_at + interval '15 minutes'))",
        ),
        check(
            "consumption",
            "consumed_at IS NULL OR (approved_at IS NOT NULL AND consumed_at >= approved_at AND consumed_at < expires_at)",
        ),
        Index("ix_approvals_customer_status", "customer_id", "status"),
    )
