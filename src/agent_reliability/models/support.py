"""Ticket ownership and authorization references."""

from uuid import UUID

from sqlalchemy import Index, String, desc
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Instant, Key, Now, check, choices, labels, reference, unique


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    ticket_id: Mapped[Key]
    customer_id: Mapped[UUID]
    order_id: Mapped[UUID | None]
    order_item_id: Mapped[UUID | None]
    approval_id: Mapped[UUID | None]
    authorization_source: Mapped[str] = mapped_column(String(30))
    reason_code: Mapped[str] = mapped_column(String(50))
    description: Mapped[str]
    priority: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))
    idempotency_key: Mapped[UUID]
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    resolved_at: Mapped[Instant | None]
    __table_args__ = (
        reference("tickets_customer", "customer_id", "customers"),
        reference("tickets_order", "order_id customer_id", "orders"),
        reference("tickets_item", "order_id order_item_id", "order_items"),
        reference(
            "tickets_approval",
            "approval_id idempotency_key customer_id",
            "action_approvals",
            "approval_id operation_id customer_id",
        ),
        unique("tickets_approval", "approval_id"),
        unique("tickets_key", "idempotency_key"),
        check("item", "order_item_id IS NULL OR order_id IS NOT NULL"),
        check(
            "authority",
            "authorization_source = CASE WHEN approval_id IS NULL THEN 'explicit_request' ELSE 'confirmed_approval' END",
        ),
        labels("description"),
        choices("reason_code", " ".join(f"PR{i:02}" for i in range(1, 14))),
        choices("priority", "urgent high medium low"),
        choices("status", "open in_progress resolved closed"),
        check(
            "resolution",
            "updated_at >= created_at AND (status = 'closed' OR (resolved_at IS NOT NULL) = (status = 'resolved')) AND (resolved_at IS NULL OR resolved_at BETWEEN created_at AND updated_at)",
        ),
        Index("ix_tickets_history", "customer_id", desc("created_at")),
    )
