"""Pure, per-line decisions using trusted facts for one evaluation instant."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from .accounting import Balance, inr, item_amount
from .clock import Clock
from .policies import Decision, check_terms


@dataclass(frozen=True, slots=True)
class Claim:
    """Use only the snapshot for the requested remedy and its shared remainder."""

    snapshot: object
    delivered_at: datetime | None
    reason: str
    quantity: int
    remaining: int
    unit_net: Decimal

    def check_quantity(self) -> Decision | None:
        if type(self.quantity) is not int or self.quantity <= 0:
            return Decision("INVALID_QUANTITY")
        if type(self.remaining) is not int or self.quantity > self.remaining:
            return Decision("INSUFFICIENT_QUANTITY")
        return None


@dataclass(frozen=True, slots=True)
class Variant:
    product_id: UUID
    sku: str
    size: str | None
    colour: str | None


def refund_decision(
    claim: Claim,
    clock: Clock,
    balance: Balance,
    method: str,
    destination_verified: bool,
) -> Decision:
    """Quote one positive item amount from a previously reconciled order."""
    terms = check_terms(
        "return", claim.snapshot, claim.delivered_at, claim.reason, clock
    )
    if not terms.eligible:
        return terms
    if blocked := claim.check_quantity():
        return blocked
    if not balance.amount_paid:
        return Decision("NOT_COLLECTED")
    amount = item_amount(claim.quantity, claim.unit_net)
    if not amount:
        return Decision("ZERO_VALUE")
    if amount > balance.available:
        return Decision("INSUFFICIENT_BALANCE")
    if method == "cod":
        if destination_verified is not True:
            return Decision("DESTINATION_UNVERIFIED")
        destination = "verified_cod"
    elif method in ("credit_card", "debit_card", "upi", "net_banking"):
        destination = "original_source"
    else:
        raise ValueError("Unknown payment method")
    return Decision("ELIGIBLE", amount=amount, destination=destination)


def variant_relationship(source: Variant, target: Variant) -> str | None:
    """Derive the actual type from stable variant attributes."""
    if source.product_id != target.product_id:
        return None
    size = source.size != target.size
    colour = source.colour != target.colour
    if source.sku == target.sku:
        return None if size or colour else "same_product"
    if size and colour:
        return "size_colour_exchange"
    if size:
        return "size_exchange"
    return "colour_exchange" if colour else None


def price_matches(
    kind: str, historical_net: Decimal, target_price: Decimal | None
) -> bool:
    """Compare the target offer at evaluation time. Same SKU needs no offer price."""
    net = inr(historical_net)
    if kind == "same_product":
        return True
    return (
        kind in ("size_exchange", "colour_exchange", "size_colour_exchange")
        and target_price is not None
        and inr(target_price) == net
    )


def replacement_decision(
    claim: Claim,
    clock: Clock,
    source: Variant,
    target: Variant,
    target_price: Decimal | None,
    stock: int,
    active: bool,
) -> Decision:
    """Evaluate one target with current product/variant availability."""
    kind = variant_relationship(source, target)
    if kind is None:
        return Decision("INVALID_VARIANT")
    terms = check_terms(
        "replacement",
        claim.snapshot,
        claim.delivered_at,
        claim.reason,
        clock,
        replacement_type=kind,
    )
    if not terms.eligible:
        return terms
    if blocked := claim.check_quantity():
        return blocked
    if not price_matches(kind, claim.unit_net, target_price):
        return Decision("PRICE_MISMATCH")
    if active is not True or type(stock) is not int or stock < claim.quantity:
        return Decision("STOCK_UNAVAILABLE", "PR09")
    return Decision("ELIGIBLE")
