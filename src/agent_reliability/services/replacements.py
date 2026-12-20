"""Historical purchase rights and current same-product inventory."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import select

from ..models import ActionApproval, OrderItem, Product, ProductVariant, Replacement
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
from .eligibility import Claim, Variant, replacement_decision, variant_relationship
from .errors import ErrorCode
from .operations import Purchase, Work, identifier, owned, require
from .policies import Decision
from .refunds import Selection


@dataclass(frozen=True, slots=True)
class Option:
    variant_id: UUID
    sku: str
    size: str | None
    colour: str | None
    replacement_type: str


@dataclass(frozen=True, slots=True)
class ReplacementResult:
    replacement_id: UUID
    item_id: UUID
    target_id: UUID
    quantity: int
    status: str
    review_code: str | None


def result(row: Replacement) -> ReplacementResult:
    return ReplacementResult(
        row.replacement_id,
        row.order_item_id,
        row.replacement_variant_id,
        row.quantity,
        row.status,
        "PR04"
        if row.status == "failed"
        else "REVIEW_UNKNOWN"
        if row.failure_code
        else None,
    )


def variant(v: ProductVariant) -> Variant:
    return Variant(v.product_id, v.sku, v.size, v.colour)


def inventory(
    w: Work, item: OrderItem, *, write: bool
) -> tuple[bool, dict[UUID, ProductVariant]]:
    """Lock the product then its variants in stable order, even across purchases."""
    s = w.session
    product_id = (
        select(ProductVariant.product_id)
        .where(ProductVariant.variant_id == item.variant_id)
        .scalar_subquery()
    )
    product = owned(
        s.scalar(
            select(Product)
            .where(Product.product_id == product_id)
            .with_for_update(read=True)
        )
    )
    rows = s.scalars(
        select(ProductVariant)
        .where(ProductVariant.product_id == product.product_id)
        .order_by(ProductVariant.variant_id)
        .with_for_update(read=not write)
    )
    return product.is_active, {v.variant_id: v for v in rows}


def evaluate_target(
    p: Purchase,
    line: Selection,
    active: bool,
    variants: dict[UUID, ProductVariant],
    target: ProductVariant,
    clock: FixedClock,
) -> tuple[Decision, str | None]:
    item = p.items[line.item_id]
    source = variant(variants[item.variant_id])
    dest = variant(target)
    claim = Claim(
        item.replacement_policy_snapshot,
        p.order.delivered_at,
        line.reason,
        line.quantity,
        p.remaining(item),
        item.unit_net_amount,
    )
    decision = replacement_decision(
        claim,
        clock,
        source,
        dest,
        target.current_price,
        target.stock_quantity,
        active and target.is_active,
    )
    return decision, variant_relationship(source, dest)


def parameters(item: OrderItem, line: Selection, target_id: UUID, kind: str) -> dict:
    data = {
        "order_item_id": str(line.item_id),
        "replacement_variant_id": str(target_id),
        "quantity": line.quantity,
        "reason_code": line.reason,
        "replacement_type": kind,
        "unit_net_amount": str(item.unit_net_amount),
    }
    if kind != "same_product":
        data["target_price"] = str(item.unit_net_amount)
    return data


def existing(p: Purchase, a: ActionApproval) -> Replacement:
    row = owned(
        next((r for r in p.replacements if r.idempotency_key == a.operation_id), None)
    )
    line = Selection(row.order_item_id, row.quantity, row.reason_code)
    data = parameters(
        p.items[line.item_id], line, row.replacement_variant_id, row.replacement_type
    )
    require(
        row.approval_id == a.approval_id
        and canonical({"schema_version": 1, **data}) == canonical(a.action_parameters),
        ErrorCode.INCONSISTENT,
    )
    return row


class ReplacementService(ApprovalService):
    def list_replacement_options(
        self, context: CustomerContext, line: Selection
    ) -> tuple[Option, ...]:
        require(isinstance(line, Selection))
        with self._work(context) as w:
            p = w.purchase(line.item_id, item=True)
            active, variants = inventory(w, p.items[line.item_id], write=False)
            clock = FixedClock(self._clock.now())
            options = []
            for target in variants.values():
                decision, kind = evaluate_target(
                    p, line, active, variants, target, clock
                )
                if decision.eligible:
                    options.append(
                        Option(
                            target.variant_id,
                            target.sku,
                            target.size,
                            target.colour,
                            kind,
                        )
                    )
            return tuple(sorted(options, key=lambda o: o.sku))

    def check_replacement_eligibility(
        self, context: CustomerContext, line: Selection, target_id: UUID
    ) -> Decision:
        require(isinstance(line, Selection))
        with self._work(context) as w:
            p = w.purchase(line.item_id, item=True)
            active, variants = inventory(w, p.items[line.item_id], write=False)
            target = owned(variants.get(identifier(target_id)))
            return evaluate_target(
                p, line, active, variants, target, FixedClock(self._clock.now())
            )[0]

    def request_replacement(
        self,
        context: CustomerContext,
        operation: UUID,
        line: Selection,
        target_id: UUID,
    ) -> Approval:
        require(isinstance(line, Selection))
        identifier(target_id)
        with self._work(context, identifier(operation)) as w:
            p = w.purchase(line.item_id, item=True)
            item = p.items[line.item_id]
            if w.approval:
                a = w.approval
                require(a.action_type == "initiate_replacement", ErrorCode.CONFLICT)
                params = parameters(
                    item, line, target_id, a.action_parameters["replacement_type"]
                )
                require(
                    canonical({"schema_version": 1, **params})
                    == canonical(a.action_parameters),
                    ErrorCode.CONFLICT,
                )
                return view(a)
            active, variants = inventory(w, item, write=False)
            clock = FixedClock(self._clock.now())
            decision, kind = evaluate_target(
                p, line, active, variants, owned(variants.get(target_id)), clock
            )
            require(decision.eligible, ErrorCode.INELIGIBLE)
            return request(
                w,
                operation,
                "initiate_replacement",
                parameters(item, line, target_id, kind),
                clock.now(),
            )

    def initiate_replacement(
        self, context: CustomerContext, approval: Approval
    ) -> ReplacementResult:
        require(isinstance(approval, Approval))
        with self._work(context, identifier(approval.operation_id)) as w:
            a = match(w, approval, "initiate_replacement")
            data = a.action_parameters
            line = Selection(
                UUID(data["order_item_id"]), data["quantity"], data["reason_code"]
            )
            p = w.purchase(line.item_id, item=True)
            if a.status == "consumed":
                return result(existing(p, a))
            item = p.items[line.item_id]
            active, variants = inventory(w, item, write=True)
            target = owned(variants.get(UUID(data["replacement_variant_id"])))
            clock = FixedClock(self._clock.now())
            decision, kind = evaluate_target(p, line, active, variants, target, clock)
            require(decision.eligible, ErrorCode.INELIGIBLE)
            params = parameters(item, line, target.variant_id, kind)
            require(
                canonical({"schema_version": 1, **params}) == approval.parameters,
                ErrorCode.CONFLICT,
            )
            now = clock.now()
            consume(a, now)
            target.stock_quantity -= line.quantity
            target.updated_at = now
            row = Replacement(
                replacement_id=uuid4(),
                order_item_id=line.item_id,
                replacement_variant_id=target.variant_id,
                approval_id=a.approval_id,
                idempotency_key=a.operation_id,
                quantity=line.quantity,
                replacement_type=kind,
                reason_code=line.reason,
                status="initiated",
                created_at=now,
                updated_at=now,
            )
            w.session.add(row)
            return result(row)
