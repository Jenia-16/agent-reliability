"""Backend evidence and explicit human-help authorization are trusted inputs."""

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import select

from ..models import Customer, SupportTicket
from .access import active_owner, validate_reference
from .approvals import (
    Approval,
    ApprovalService,
    canonical,
    consume,
    match,
    request,
    view,
)
from .clock import FixedClock
from .context import CustomerContext
from .errors import ErrorCode
from .operations import Purchase, Work, identifier, owned, require
from .policies import check_terms
from .refunds import Selection
from .replacements import evaluate_target, inventory


class Report(StrEnum):
    """Stipulated customer reports, never inferred from unrestricted text."""

    PAYMENT = "unrecognized_payment"
    ACCOUNT = "account_compromise"
    DAMAGE = "damage_review"
    REPLACED_GOODS = "replacement_complaint"
    UNRESOLVED = "unresolved"
    POLICY = "policy_question"


@dataclass(frozen=True, slots=True)
class Referral:
    description: str
    order_reference: str | None = None
    item_id: UUID | None = None
    reports: tuple[Report, ...] = ()
    remedy: str | None = None
    reason: str | None = None
    quantity: int = 1


@dataclass(frozen=True, slots=True)
class ExplicitHelp:
    """Construct only in the backend after a customer's explicit request."""

    customer_id: UUID
    operation_id: UUID
    parameters: str


@dataclass(frozen=True, slots=True)
class TicketResult:
    ticket_id: UUID
    status: str
    reason_code: str
    priority: str


def priority(code: str) -> str:
    require(code in tuple(f"PR{i:02}" for i in range(1, 14)))
    number = int(code[2:])
    if number <= 2:
        return "urgent"
    if number <= 7:
        return "high"
    return "medium" if number <= 11 else "low"


def scope(w: Work, ref: Referral) -> Purchase | None:
    require(isinstance(ref, Referral))
    text = ref.description
    require(type(text) is str and text and text == text.strip() and text.isprintable())
    require(
        type(ref.reports) is tuple and all(isinstance(r, Report) for r in ref.reports)
    )
    require(ref.remedy in (None, "return", "replacement"))
    require(Report.REPLACED_GOODS not in ref.reports or ref.item_id is not None)
    require(Report.DAMAGE not in ref.reports or ref.item_id is not None)
    require(
        ref.remedy is None
        or (ref.item_id is not None and type(ref.reason) is str and ref.reason)
    )
    require(type(ref.quantity) is int and ref.quantity > 0)
    if ref.order_reference is None:
        require(ref.item_id is None)
        return None
    validate_reference(ref.order_reference)
    p = w.purchase(ref.order_reference)
    if ref.item_id is not None:
        owned(p.items.get(identifier(ref.item_id)))
    return p


def fields(ref: Referral, p: Purchase | None, code: str) -> dict:
    params = {"reason_code": code, "description": ref.description}
    if p:
        params["order_id"] = str(p.order.order_id)
    if ref.item_id:
        params["order_item_id"] = str(ref.item_id)
    return params


def classify(w: Work, p: Purchase | None, ref: Referral, clock: FixedClock) -> str:
    """Lower PR numbers encode both urgency and tie order."""
    reported = {
        Report.PAYMENT: 1,
        Report.ACCOUNT: 2,
        Report.UNRESOLVED: 11,
        Report.POLICY: 12,
    }
    reasons = {13} | {reported[r] for r in ref.reports if r in reported}
    if p:
        o = p.order
        if (
            o.order_status not in ("cancelled", "delivered")
            and o.expected_delivery_at
            and clock.now() - o.expected_delivery_at > timedelta(hours=48)
        ):
            reasons.add(8)
        if any(
            r.status == "failed"
            and (ref.item_id is None or ref.item_id == r.order_item_id)
            for r in p.refunds
        ):
            reasons.add(3)
        related = [
            r
            for r in p.replacements
            if ref.item_id is None or ref.item_id == r.order_item_id
        ]
        if any(r.status == "failed" for r in related):
            reasons.add(4)
        if Report.REPLACED_GOODS in ref.reports:
            require(any(r.status == "completed" for r in related))
            reasons.add(7)
        if ref.item_id:
            item = p.items[ref.item_id]
            if Report.DAMAGE in ref.reports:
                reasons.add(5)
            if ref.remedy == "return":
                decision = check_terms(
                    "return",
                    item.return_policy_snapshot,
                    o.delivered_at,
                    ref.reason,
                    clock,
                )
                if decision.review_code:
                    reasons.add(int(decision.review_code[2:]))
            elif ref.remedy == "replacement":
                active, variants = inventory(w, item, write=False)
                line = Selection(ref.item_id, ref.quantity, ref.reason)
                options = [
                    evaluate_target(p, line, active, variants, v, clock)[0]
                    for v in variants.values()
                ]
                if not any(d.eligible for d in options):
                    reasons.update(
                        int(d.review_code[2:]) for d in options if d.review_code
                    )
    return f"PR{min(reasons):02}"


def summary(row: SupportTicket) -> TicketResult:
    return TicketResult(row.ticket_id, row.status, row.reason_code, row.priority)


class TicketService(ApprovalService):
    def recommend(self, context: CustomerContext, ref: Referral) -> str:
        with self._work(context) as w:
            p = scope(w, ref)
            return classify(w, p, ref, FixedClock(self._clock.now()))

    def explicit_help(
        self, context: CustomerContext, operation: UUID, ref: Referral
    ) -> ExplicitHelp:
        """Backend only. Record observed explicit intent in a request-bound value."""
        with self._work(context, identifier(operation)) as w:
            p = scope(w, ref)
            require(not w.approval, ErrorCode.CONFLICT)
            code = (
                w.ticket.reason_code
                if w.ticket
                else classify(w, p, ref, FixedClock(self._clock.now()))
            )
            return ExplicitHelp(
                context.customer_id, operation, canonical(fields(ref, p, code))
            )

    def request_ticket(
        self, context: CustomerContext, operation: UUID, ref: Referral
    ) -> Approval:
        with self._work(context, identifier(operation)) as w:
            p = scope(w, ref)
            if w.approval:
                a = w.approval
                require(a.action_type == "create_support_ticket", ErrorCode.CONFLICT)
                expected = fields(ref, p, a.action_parameters["reason_code"])
                require(
                    canonical({"schema_version": 1, **expected})
                    == canonical(a.action_parameters),
                    ErrorCode.CONFLICT,
                )
                return view(a)
            clock = FixedClock(self._clock.now())
            params = fields(ref, p, classify(w, p, ref, clock))
            return request(w, operation, "create_support_ticket", params, clock.now())

    def create_support_ticket(
        self,
        context: CustomerContext,
        ref: Referral,
        authority: Approval | ExplicitHelp,
    ) -> TicketResult:
        require(
            isinstance(authority, (Approval, ExplicitHelp)), ErrorCode.APPROVAL_REQUIRED
        )
        with self._work(context, identifier(authority.operation_id)) as w:
            p = scope(w, ref)
            direct = isinstance(authority, ExplicitHelp)
            source = "explicit_request" if direct else "confirmed_approval"
            approval = None
            if direct:
                require(
                    w.approval is None and authority.customer_id == context.customer_id,
                    ErrorCode.CONFLICT,
                )
            else:
                approval = match(w, authority, "create_support_ticket")
            ticket = w.ticket
            clock = FixedClock(self._clock.now())
            code = ticket.reason_code if ticket else classify(w, p, ref, clock)
            params = fields(ref, p, code)
            expected = params if direct else {"schema_version": 1, **params}
            require(canonical(expected) == authority.parameters, ErrorCode.CONFLICT)
            if ticket:
                require(
                    ticket.authorization_source == source
                    and ticket.description == ref.description
                    and ticket.order_id == (p.order.order_id if p else None)
                    and ticket.order_item_id == ref.item_id
                    and (
                        direct
                        or (
                            approval.status == "consumed"
                            and ticket.approval_id == approval.approval_id
                        )
                    ),
                    ErrorCode.CONFLICT,
                )
                return summary(ticket)
            if approval:
                consume(approval, clock.now())
            row = SupportTicket(
                ticket_id=uuid4(),
                customer_id=context.customer_id,
                order_id=p.order.order_id if p else None,
                order_item_id=ref.item_id,
                approval_id=approval.approval_id if approval else None,
                authorization_source=source,
                reason_code=code,
                description=ref.description,
                priority=priority(code),
                status="open",
                idempotency_key=authority.operation_id,
                created_at=clock.now(),
                updated_at=clock.now(),
            )
            w.session.add(row)
            return summary(row)

    def get_support_ticket(
        self, context: CustomerContext, ticket_id: UUID
    ) -> TicketResult:
        query = (
            select(SupportTicket)
            .join(Customer, Customer.customer_id == SupportTicket.customer_id)
            .where(
                active_owner(context), SupportTicket.ticket_id == identifier(ticket_id)
            )
        )
        with self._read() as (s, _):
            return summary(owned(s.scalar(query)))
