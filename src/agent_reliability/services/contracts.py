"""Detached, read-only views. No session or lazy relationships escape."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CustomerSummary:
    membership_tier: str
    observed_at: datetime


@dataclass(frozen=True, slots=True)
class OrderSummary:
    order_reference: str
    order_status: str
    ordered_at: datetime
    total_amount: Decimal
    observed_at: datetime


@dataclass(frozen=True, slots=True)
class ReplacementStatus:
    quantity: int
    status: str


@dataclass(frozen=True, slots=True)
class OrderLine:
    order_item_id: UUID
    sku: str
    product_name: str
    quantity: int
    unit_net_amount: Decimal
    replacements: tuple[ReplacementStatus, ...]


@dataclass(frozen=True, slots=True)
class OrderDetails:
    summary: OrderSummary
    payment_status: str
    tracking_reference: str | None
    expected_delivery_at: datetime | None
    shipped_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    items: tuple[OrderLine, ...]
