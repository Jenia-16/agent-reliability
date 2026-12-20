"""Service-owned transactions, operation serialization and purchase locks."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import event, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models import (
    ActionApproval,
    Customer,
    Order,
    OrderItem,
    ProductVariant,
    Refund,
    Replacement,
    SupportTicket,
)
from .access import active_owner, validate_reference
from .accounting import (
    Balance,
    RefundEntry,
    Usage,
    order_total,
    payment_balance,
    remaining_quantity,
)
from .context import CustomerContext
from .errors import BusinessError, ErrorCode
from .orders import OrderService


def require(ok: object, code: ErrorCode = ErrorCode.INVALID_REQUEST) -> None:
    if not ok:
        raise BusinessError(code)


def owned[T](value: T | None) -> T:
    if value is None:
        raise BusinessError(ErrorCode.NOT_FOUND_OR_UNAUTHORIZED)
    return value


def identifier(value: UUID) -> UUID:
    require(isinstance(value, UUID))
    return value


def _guard_changes(session: Session, flush_context: object, instances: object) -> None:
    """Only lifecycle columns may change on rows loaded by this service."""
    require(not session.deleted, ErrorCode.CONFLICT)
    lifecycle = {"status", "updated_at", "completed_at", "failure_code"}
    permitted = {
        ActionApproval: {"status", "approved_at", "consumed_at", "expires_at"},
        Refund: lifecycle,
        Replacement: lifecycle,
        SupportTicket: set(),
        ProductVariant: {"stock_quantity", "updated_at"},
        Order: {"updated_at", "payment_status"},
    }
    for obj in session.dirty:
        allowed = permitted.get(type(obj), set())
        state = inspect(obj)
        if (
            isinstance(obj, Order)
            and state.attrs.order_status.history.deleted in (["pending"], ["confirmed"])
            and obj.order_status == "cancelled"
        ):
            allowed = allowed | {
                "order_status",
                "cancelled_at",
                "cancellation_approval_id",
                "cancellation_idempotency_key",
            }
        require(
            all(a.key in allowed or not a.history.has_changes() for a in state.attrs),
            ErrorCode.CONFLICT,
        )


@dataclass
class Purchase:
    order: Order
    items: dict[UUID, OrderItem]
    refunds: list[Refund]
    replacements: list[Replacement]

    def balance(self, *, reconcile: bool = False) -> Balance:
        o = self.order
        require(
            order_total(
                ((i.quantity, i.unit_net_amount) for i in self.items.values()),
                o.shipping_charge,
                o.platform_fee,
            )
            == (o.item_subtotal, o.total_amount),
            ErrorCode.INCONSISTENT,
        )
        result = payment_balance(
            o.total_amount,
            o.amount_paid,
            (RefundEntry(r.refund_amount, r.status) for r in self.refunds),
            collection_failed=o.payment_status == "failed",
        )
        require(
            reconcile or result.payment_status == o.payment_status,
            ErrorCode.INCONSISTENT,
        )
        return result

    def remaining(self, item: OrderItem) -> int:
        return remaining_quantity(
            item.quantity,
            (
                Usage(r.quantity, r.status)
                for r in self.refunds
                if r.order_item_id == item.order_item_id
            ),
            (
                Usage(r.quantity, r.status)
                for r in self.replacements
                if r.order_item_id == item.order_item_id
            ),
        )


@dataclass
class Work:
    session: Session
    customer: Customer
    approval: ActionApproval | None
    ticket: SupportTicket | None

    def purchase(self, key: str | UUID, *, item: bool = False) -> Purchase:
        """Shared order mutex, then ordered lines, refunds and replacements."""
        s = self.session
        if item:
            order_id = (
                select(OrderItem.order_id)
                .where(OrderItem.order_item_id == identifier(key))
                .scalar_subquery()
            )
            condition = Order.order_id == order_id
        elif isinstance(key, UUID):
            condition = Order.order_id == key
        else:
            validate_reference(key)
            condition = Order.order_reference == key
        o = owned(
            s.scalar(
                select(Order)
                .where(condition, Order.customer_id == self.customer.customer_id)
                .with_for_update()
            )
        )
        items = {
            i.order_item_id: i
            for i in s.scalars(
                select(OrderItem)
                .where(OrderItem.order_id == o.order_id)
                .order_by(OrderItem.order_item_id)
                .with_for_update()
            )
        }
        require(items, ErrorCode.INCONSISTENT)
        refunds = list(
            s.scalars(
                select(Refund)
                .where(Refund.order_id == o.order_id)
                .order_by(Refund.refund_id)
                .with_for_update()
            )
        )
        replacements = list(
            s.scalars(
                select(Replacement)
                .where(Replacement.order_item_id.in_(items.keys()))
                .order_by(Replacement.replacement_id)
                .with_for_update()
            )
        )
        return Purchase(o, items, refunds, replacements)


class Operations(OrderService):
    @contextmanager
    def _work(
        self, context: CustomerContext, operation: UUID | None = None
    ) -> Iterator[Work]:
        """Keep commit errors distinct from failures before commit."""
        predicate = active_owner(context)
        committing = False
        try:
            with self._sessions.begin() as s:
                event.listen(s, "before_flush", _guard_changes)
                s.execute(text("SET LOCAL lock_timeout = '3s'"))
                if operation is not None:
                    key = int.from_bytes(identifier(operation).bytes[:8], signed=True)
                    s.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
                customer = owned(
                    s.scalar(
                        select(Customer).where(predicate).with_for_update(read=True)
                    )
                )
                approval = ticket = None
                if operation is not None:
                    approval = s.scalar(
                        select(ActionApproval)
                        .where(ActionApproval.operation_id == operation)
                        .with_for_update()
                    )
                    ticket = s.scalar(
                        select(SupportTicket)
                        .where(SupportTicket.idempotency_key == operation)
                        .with_for_update()
                    )
                    for row in (approval, ticket):
                        if row is not None:
                            require(
                                row.customer_id == customer.customer_id,
                                ErrorCode.NOT_FOUND_OR_UNAUTHORIZED,
                            )
                    if ticket and approval:
                        require(
                            ticket.approval_id == approval.approval_id
                            and approval.action_type == "create_support_ticket",
                            ErrorCode.CONFLICT,
                        )
                yield Work(s, customer, approval, ticket)
                s.flush()
                committing = True
        except (SQLAlchemyError, OSError):
            raise BusinessError(
                ErrorCode.UNKNOWN if committing else ErrorCode.SERVICE_UNAVAILABLE
            ) from None
        except (ValueError, ArithmeticError, KeyError, AttributeError, TypeError):
            raise BusinessError(ErrorCode.INCONSISTENT) from None
