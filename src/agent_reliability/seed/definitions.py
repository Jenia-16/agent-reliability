"""Stable identities and offline fixture representation."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

VERSION = "shopsphere-demo-v1"
AS_OF = datetime(2026, 12, 9, 12, tzinfo=UTC)
KOLKATA = ZoneInfo("Asia/Kolkata")
NAMESPACE = UUID("061a7152-1f37-4774-9330-6d2ec90315fe")
type Row = dict[str, Any]


def uid(key: str) -> UUID:
    return uuid5(NAMESPACE, f"{VERSION}/{key}")


def money(value: int | str) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"))


def net(item: Row) -> Decimal:
    return item["unit_price_at_purchase"] - item["unit_discount"] + item["unit_tax"]


@dataclass
class Dataset:
    """Aliases and supporting evidence are outside the table columns."""

    tables: dict[str, dict[str, Row]] = field(
        default_factory=lambda: {
            k: {}
            for k in [
                "customers",
                "products",
                "product_variants",
                "orders",
                "order_items",
                "refunds",
                "replacements",
                "support_tickets",
                "action_approvals",
            ]
        }
    )
    opening: dict[str, int] = field(default_factory=dict)
    history: dict[str, Row] = field(default_factory=dict)
