"""Cancel and initiate reimbursement within the same service transaction."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from ..models import ActionApproval, Refund
from .access import validate_reference
from .approvals import (
    Approval,
    ApprovalService,
    canonical,
    consume,
    match,
    request,
    view,
)
from .clock import as_utc
from .context import CustomerContext
from .errors import ErrorCode
from .operations import Purchase, identifier, require


@dataclass(frozen=True, slots=True)
class RefundResult:
    refund_id: UUID
    order_item_id: UUID | None
    quantity: int | None
    amount: Decimal
    destination: str
    status: str
    review_code: str | None


def refund_result(row: Refund) -> RefundResult:
    return RefundResult(
        row.refund_id,
        row.order_item_id,
        row.quantity,
        row.refund_amount,
        row.refund_destination_type,
        row.status,
        "PR03"
        if row.status == "failed"
        else "REVIEW_UNKNOWN"
        if row.failure_code
        else None,
    )


@dataclass(frozen=True, slots=True)
class Cancellation:
    order_reference: str
    cancelled_at: datetime
    refund: RefundResult | None


def refund_row(row: ActionApproval, now: datetime, line: dict | None = None) -> Refund:
    """Create one independently keyed row under the locked approval."""
    data = row.action_parameters
    return Refund(
        refund_id=uuid4(),
        idempotency_key=uuid4(),
        operation_id=row.operation_id,
        approval_id=row.approval_id,
        order_id=UUID(data["order_id"]),
        order_item_id=UUID(line["order_item_id"]) if line else None,
        quantity=line["quantity"] if line else None,
        reason_code=line["reason_code"] if line else "order_cancellation",
        refund_type="item_return" if line else "order_cancellation",
        refund_amount=Decimal(line["amount"] if line else data["refund_amount"]),
        refund_destination_type=data["refund_destination_type"],
        status="initiated",
        created_at=now,
        updated_at=now,
    )


def cancellation_terms(p: Purchase, verified: bool) -> dict:
    o = p.order
    require(o.order_status in ("pending", "confirmed"), ErrorCode.INELIGIBLE)
    require(
        not any(r.refund_type == "order_cancellation" for r in p.refunds),
        ErrorCode.INCONSISTENT,
    )
    balance = p.balance()
    require(not balance.amount_paid or balance.available > 0, ErrorCode.INCONSISTENT)
    params = {
        "order_id": str(o.order_id),
        "currency": "INR",
        "refund_amount": str(balance.available),
    }
    if balance.available:
        cod = o.payment_method == "cod"
        require(not cod or verified, ErrorCode.INELIGIBLE)
        params["refund_destination_type"] = "verified_cod" if cod else "original_source"
    return params


def cancellation_result(p: Purchase, row: ActionApproval) -> Cancellation:
    o = p.order
    rows = [
        r
        for r in p.refunds
        if r.refund_type == "order_cancellation" or r.operation_id == row.operation_id
    ]
    require(
        o.order_status == "cancelled"
        and o.cancellation_idempotency_key == row.operation_id
        and o.cancellation_approval_id == row.approval_id
        and len(rows) == int(o.amount_paid > 0),
        ErrorCode.INCONSISTENT,
    )
    params = {
        "schema_version": 1,
        "order_id": str(o.order_id),
        "currency": "INR",
        "refund_amount": "0.00",
    }
    if rows:
        r = rows[0]
        require(
            r.operation_id == row.operation_id
            and r.approval_id == row.approval_id
            and r.refund_type == "order_cancellation",
            ErrorCode.INCONSISTENT,
        )
        params.update(
            refund_amount=str(r.refund_amount),
            refund_destination_type=r.refund_destination_type,
        )
    require(
        canonical(params) == canonical(row.action_parameters), ErrorCode.INCONSISTENT
    )
    return Cancellation(
        o.order_reference, o.cancelled_at, refund_result(rows[0]) if rows else None
    )


class CancellationService(ApprovalService):
    def request_cancellation(
        self, context: CustomerContext, operation: UUID, order_reference: str
    ) -> Approval:
        validate_reference(order_reference)
        with self._work(context, identifier(operation)) as w:
            p = w.purchase(order_reference)
            if w.approval:
                require(
                    w.approval.action_type == "cancel_order"
                    and w.approval.action_parameters.get("order_id")
                    == str(p.order.order_id),
                    ErrorCode.CONFLICT,
                )
                return view(w.approval)
            params = cancellation_terms(p, w.customer.refund_destination_verified)
            return request(
                w, operation, "cancel_order", params, as_utc(self._clock.now())
            )

    def cancel_order(
        self, context: CustomerContext, approval: Approval
    ) -> Cancellation:
        require(isinstance(approval, Approval))
        with self._work(context, identifier(approval.operation_id)) as w:
            row = match(w, approval, "cancel_order")
            p = w.purchase(UUID(row.action_parameters["order_id"]))
            if row.status == "consumed":
                return cancellation_result(p, row)
            params = cancellation_terms(p, w.customer.refund_destination_verified)
            now = as_utc(self._clock.now())
            require(
                canonical({"schema_version": 1, **params}) == approval.parameters,
                ErrorCode.CONFLICT,
            )
            consume(row, now)
            o = p.order
            o.order_status = "cancelled"
            o.cancelled_at = o.updated_at = now
            o.cancellation_idempotency_key = row.operation_id
            o.cancellation_approval_id = row.approval_id
            if o.amount_paid:
                refund = refund_row(row, now)
                w.session.add(refund)
                p.refunds.append(refund)
            return cancellation_result(p, row)
