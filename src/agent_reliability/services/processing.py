"""Backend-only simulated outcomes. Never expose as customer actions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select

from ..models import Customer, Order, OrderItem, Refund, Replacement
from .access import active_owner
from .approvals import ApprovalService
from .cancellation import RefundResult, cancellation_result, refund_result
from .clock import as_utc
from .context import CustomerContext
from .errors import ErrorCode
from .operations import identifier, owned, require
from .refunds import refund_group
from .replacements import ReplacementResult, existing, inventory, result


def transition(row: Refund | Replacement, event: str, now: datetime) -> bool:
    """Return whether the event changed the prior locked state."""
    states = {
        "start": "processing",
        "uncertain": "processing",
        "complete": "completed",
        "confirmed_failure": "failed",
    }
    require(type(event) is str and event in states)
    target = states[event]
    if row.status == target and (event != "uncertain" or row.failure_code):
        return False
    require(
        row.status in ("initiated", "processing")
        and (event != "complete" or row.status == "processing")
        and now >= row.updated_at,
        ErrorCode.INELIGIBLE,
    )
    row.status = target
    row.updated_at = now
    row.failure_code = {
        "uncertain": "REVIEW_UNKNOWN",
        "confirmed_failure": "CONFIRMED_NOT_FULFILLED",
    }.get(event)
    if target == "completed":
        row.completed_at = now
    return True


class ProcessingService(ApprovalService):
    def advance_refund(
        self, context: CustomerContext, refund_id: UUID, event: str
    ) -> RefundResult:
        """Settle one persisted refund independently of the other group members."""
        query = (
            select(Refund.operation_id, Refund.order_id)
            .join(Order, Order.order_id == Refund.order_id)
            .join_from(Order, Customer, Customer.customer_id == Order.customer_id)
            .where(active_owner(context), Refund.refund_id == identifier(refund_id))
        )
        with self._read() as (s, _):
            operation, order = owned(s.execute(query).first())
        with self._work(context, operation) as w:
            p = w.purchase(order)
            row = owned(next((r for r in p.refunds if r.refund_id == refund_id), None))
            a = owned(w.approval)
            require(
                a.status == "consumed"
                and row.operation_id == operation
                and row.approval_id == a.approval_id,
                ErrorCode.INCONSISTENT,
            )
            if row.refund_type == "item_return":
                require(a.action_type == "initiate_refund", ErrorCode.INCONSISTENT)
                refund_group(p, a)
            else:
                require(a.action_type == "cancel_order", ErrorCode.INCONSISTENT)
                cancellation_result(p, a)
            p.balance()
            now = as_utc(self._clock.now())
            if transition(row, event, now) and row.status == "completed":
                p.order.payment_status = p.balance(reconcile=True).payment_status
                p.order.updated_at = now
            return refund_result(row)

    def advance_replacement(
        self, context: CustomerContext, replacement_id: UUID, event: str
    ) -> ReplacementResult:
        """Only the first confirmed failure restores previously reserved stock."""
        query = (
            select(Replacement.idempotency_key, Order.order_id)
            .select_from(Replacement)
            .join(OrderItem, OrderItem.order_item_id == Replacement.order_item_id)
            .join(Order, Order.order_id == OrderItem.order_id)
            .join(Customer, Customer.customer_id == Order.customer_id)
            .where(
                active_owner(context),
                Replacement.replacement_id == identifier(replacement_id),
            )
        )
        with self._read() as (s, _):
            operation, order = owned(s.execute(query).first())
        with self._work(context, operation) as w:
            p = w.purchase(order)
            a = owned(w.approval)
            require(
                a.status == "consumed" and a.action_type == "initiate_replacement",
                ErrorCode.INCONSISTENT,
            )
            row = existing(p, a)
            require(row.replacement_id == replacement_id, ErrorCode.CONFLICT)
            item = p.items[row.order_item_id]
            p.remaining(item)
            _, variants = inventory(w, item, write=True)
            now = as_utc(self._clock.now())
            if transition(row, event, now) and row.status == "failed":
                target = variants[row.replacement_variant_id]
                target.stock_quantity += row.quantity
                target.updated_at = now
            return result(row)
