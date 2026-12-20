"""Customer and order reads scoped to a single active owner."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ..models import Customer, Order, OrderItem, Product, ProductVariant, Replacement
from .access import active_owner, validate_reference
from .clock import Clock, SystemClock, as_utc
from .context import CustomerContext
from .contracts import (
    CustomerSummary,
    OrderDetails,
    OrderLine,
    OrderSummary,
    ReplacementStatus,
)
from .errors import BusinessError, ErrorCode


def _summary(order: Order, observed_at: datetime) -> OrderSummary:
    return OrderSummary(
        order.order_reference,
        order.order_status,
        as_utc(order.ordered_at),
        order.total_amount,
        observed_at,
    )


def _optional_time(value: datetime | None) -> datetime | None:
    return as_utc(value) if value is not None else None


class OrderService:
    """Inject the session factory and clock once at the application boundary."""

    def __init__(
        self, sessions: sessionmaker[Session], clock: Clock | None = None
    ) -> None:
        self._sessions = sessions
        self._clock = SystemClock() if clock is None else clock

    @contextmanager
    def _read(self) -> Iterator[tuple[Session, datetime]]:
        observed_at = as_utc(self._clock.now())
        try:
            with self._sessions.begin() as session:
                yield session, observed_at
        except SQLAlchemyError:
            raise BusinessError(ErrorCode.SERVICE_UNAVAILABLE) from None

    def get_customer(self, context: CustomerContext) -> CustomerSummary:
        """Return only membership information for the active subject."""
        query = select(Customer.membership_tier).where(active_owner(context))
        with self._read() as (session, now):
            tier = session.scalar(query)
            if tier is None:
                raise BusinessError(ErrorCode.NOT_FOUND_OR_UNAUTHORIZED)
            return CustomerSummary(tier, now)

    def list_customer_orders(
        self, context: CustomerContext
    ) -> tuple[OrderSummary, ...]:
        """List newest first, preserving the active customer with no orders."""
        query = (
            select(Order)
            .select_from(Customer)
            .outerjoin(Order, Order.customer_id == Customer.customer_id)
            .where(active_owner(context))
            .order_by(Order.ordered_at.desc(), Order.order_reference)
        )
        with self._read() as (session, now):
            orders = session.scalars(query).all()
            if not orders:
                raise BusinessError(ErrorCode.NOT_FOUND_OR_UNAUTHORIZED)
            return tuple(_summary(order, now) for order in orders if order is not None)

    def get_order(self, context: CustomerContext, order_reference: str) -> OrderDetails:
        """Load tracking, purchased lines and replacement status in one snapshot."""
        validate_reference(order_reference)
        query = (
            select(Order, OrderItem, ProductVariant.sku, Product.name, Replacement)
            .select_from(Customer)
            .join(Order, Order.customer_id == Customer.customer_id)
            .join(OrderItem, OrderItem.order_id == Order.order_id)
            .join(ProductVariant, ProductVariant.variant_id == OrderItem.variant_id)
            .join(Product, Product.product_id == ProductVariant.product_id)
            .outerjoin(
                Replacement, Replacement.order_item_id == OrderItem.order_item_id
            )
            .where(active_owner(context), Order.order_reference == order_reference)
            .order_by(
                OrderItem.order_item_id,
                Replacement.created_at,
                Replacement.replacement_id,
            )
        )
        with self._read() as (session, now):
            rows = session.execute(query).all()
            if not rows:
                raise BusinessError(ErrorCode.NOT_FOUND_OR_UNAUTHORIZED)
            order = rows[0][0]
            lines = {}
            statuses = {}
            for _, item, sku, name, replacement in rows:
                key = item.order_item_id
                lines[key] = (sku, name, item.quantity, item.unit_net_amount)
                history = statuses.setdefault(key, [])
                if replacement is not None:
                    history.append(
                        ReplacementStatus(replacement.quantity, replacement.status)
                    )
            return OrderDetails(
                summary=_summary(order, now),
                payment_status=order.payment_status,
                tracking_reference=order.tracking_reference,
                expected_delivery_at=_optional_time(order.expected_delivery_at),
                shipped_at=_optional_time(order.shipped_at),
                delivered_at=_optional_time(order.delivered_at),
                cancelled_at=_optional_time(order.cancelled_at),
                items=tuple(
                    OrderLine(key, *line, tuple(statuses[key]))
                    for key, line in lines.items()
                ),
            )
