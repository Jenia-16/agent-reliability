"""One exact, sorted refund selection per operation."""

from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from uuid import UUID

from sqlalchemy import select

from ..models import ActionApproval, Customer, Order, Refund
from .access import active_owner, validate_reference
from .accounting import inr
from .approvals import (
    Approval,
    ApprovalService,
    canonical,
    consume,
    match,
    request,
    view,
)
from .cancellation import RefundResult, refund_result, refund_row
from .clock import Clock, FixedClock
from .context import CustomerContext
from .eligibility import Claim, refund_decision
from .errors import ErrorCode
from .operations import Purchase, identifier, owned, require
from .policies import Decision


@dataclass(frozen=True, slots=True)
class Selection:
    item_id: UUID
    quantity: int
    reason: str

    def __post_init__(self) -> None:
        identifier(self.item_id)
        require(
            type(self.quantity) is int
            and self.quantity > 0
            and type(self.reason) is str
            and bool(self.reason)
        )


@dataclass(frozen=True, slots=True)
class LineDecision:
    item_id: UUID
    remaining: int
    decision: Decision


def evaluate(
    p: Purchase, lines: tuple[Selection, ...], verified: bool, clock: Clock
) -> tuple[LineDecision, ...]:
    require(
        lines
        and type(lines) is tuple
        and all(isinstance(line, Selection) for line in lines)
    )
    require(len({line.item_id for line in lines}) == len(lines))
    balance = p.balance()
    results = []
    for line in sorted(lines, key=lambda x: x.item_id):
        item = owned(p.items.get(line.item_id))
        remaining = p.remaining(item)
        claim = Claim(
            item.return_policy_snapshot,
            p.order.delivered_at,
            line.reason,
            line.quantity,
            remaining,
            item.unit_net_amount,
        )
        decision = refund_decision(
            claim, clock, balance, p.order.payment_method, verified
        )
        results.append(LineDecision(line.item_id, remaining, decision))
    return tuple(results)


def group_terms(
    p: Purchase, lines: tuple[Selection, ...], verified: bool, clock: Clock
) -> dict:
    decisions = evaluate(p, lines, verified, clock)
    items = []
    total = Decimal("0.00")
    for line, result in zip(
        sorted(lines, key=lambda x: x.item_id), decisions, strict=True
    ):
        require(result.decision.eligible, ErrorCode.INELIGIBLE)
        amount = result.decision.amount
        with localcontext(Context(prec=28)):
            total += amount
        items.append(
            {
                "order_item_id": str(line.item_id),
                "quantity": line.quantity,
                "reason_code": line.reason,
                "amount": str(amount),
            }
        )
    require(total <= p.balance().available, ErrorCode.INELIGIBLE)
    return {
        "order_id": str(p.order.order_id),
        "currency": "INR",
        "items": items,
        "total": str(inr(total)),
        "refund_destination_type": decisions[0].decision.destination,
    }


def selection(data: dict) -> tuple[Selection, ...]:
    return tuple(
        Selection(UUID(i["order_item_id"]), i["quantity"], i["reason_code"])
        for i in data["items"]
    )


def refund_group(p: Purchase, row: ActionApproval) -> tuple[RefundResult, ...]:
    records = sorted(
        (r for r in p.refunds if r.operation_id == row.operation_id),
        key=lambda r: str(r.order_item_id),
    )
    require(
        records
        and all(
            r.approval_id == row.approval_id
            and r.refund_type == "item_return"
            and r.refund_destination_type == records[0].refund_destination_type
            for r in records
        ),
        ErrorCode.INCONSISTENT,
    )
    with localcontext(Context(prec=28)):
        total = sum(r.refund_amount for r in records)
    params = {
        "schema_version": 1,
        "order_id": str(p.order.order_id),
        "currency": "INR",
        "items": [
            {
                "order_item_id": str(r.order_item_id),
                "quantity": r.quantity,
                "reason_code": r.reason_code,
                "amount": str(r.refund_amount),
            }
            for r in records
        ],
        "total": str(total),
        "refund_destination_type": records[0].refund_destination_type,
    }
    require(
        canonical(row.action_parameters) == canonical(params), ErrorCode.INCONSISTENT
    )
    return tuple(map(refund_result, records))


class RefundService(ApprovalService):
    def check_refund_eligibility(
        self,
        context: CustomerContext,
        order_reference: str,
        lines: tuple[Selection, ...] | str,
    ) -> tuple[LineDecision, ...]:
        """A reason string evaluates all remaining units and reports exclusions."""
        validate_reference(order_reference)
        with self._work(context) as w:
            p = w.purchase(order_reference)
            if isinstance(lines, str):
                lines = tuple(
                    Selection(i.order_item_id, p.remaining(i) or 1, lines)
                    for i in p.items.values()
                )
            return evaluate(
                p,
                lines,
                w.customer.refund_destination_verified,
                FixedClock(self._clock.now()),
            )

    def request_refund(
        self,
        context: CustomerContext,
        operation: UUID,
        order_reference: str,
        lines: tuple[Selection, ...],
    ) -> Approval:
        validate_reference(order_reference)
        require(
            type(lines) is tuple
            and lines
            and all(isinstance(line, Selection) for line in lines)
        )
        with self._work(context, identifier(operation)) as w:
            p = w.purchase(order_reference)
            if w.approval:
                data = w.approval.action_parameters
                require(
                    w.approval.action_type == "initiate_refund"
                    and data["order_id"] == str(p.order.order_id)
                    and selection(data)
                    == tuple(sorted(lines, key=lambda i: i.item_id)),
                    ErrorCode.CONFLICT,
                )
                return view(w.approval)
            clock = FixedClock(self._clock.now())
            params = group_terms(
                p, lines, w.customer.refund_destination_verified, clock
            )
            return request(w, operation, "initiate_refund", params, clock.now())

    def initiate_refund(
        self, context: CustomerContext, approval: Approval
    ) -> tuple[RefundResult, ...]:
        require(isinstance(approval, Approval))
        with self._work(context, identifier(approval.operation_id)) as w:
            row = match(w, approval, "initiate_refund")
            data = row.action_parameters
            p = w.purchase(UUID(data["order_id"]))
            if row.status != "consumed":
                clock = FixedClock(self._clock.now())
                params = group_terms(
                    p, selection(data), w.customer.refund_destination_verified, clock
                )
                require(
                    canonical({"schema_version": 1, **params}) == approval.parameters,
                    ErrorCode.CONFLICT,
                )
                consume(row, clock.now())
                for line in params["items"]:
                    refund = refund_row(row, row.consumed_at, line)
                    w.session.add(refund)
                    p.refunds.append(refund)
            return refund_group(p, row)

    def get_refund_status(
        self, context: CustomerContext, refund_id: UUID
    ) -> RefundResult:
        query = (
            select(Refund)
            .join(Order, Order.order_id == Refund.order_id)
            .join_from(Order, Customer, Customer.customer_id == Order.customer_id)
            .where(active_owner(context), Refund.refund_id == identifier(refund_id))
        )
        with self._read() as (session, _):
            return refund_result(owned(session.scalar(query)))
