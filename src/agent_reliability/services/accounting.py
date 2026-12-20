"""INR and entitlement arithmetic for already scoped order and line facts."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from itertools import chain

_ZERO = Decimal("0.00")
_CENT = Decimal("0.01")
_MAX = Decimal("9999999999.99")


@dataclass(frozen=True, slots=True)
class RefundEntry:
    amount: Decimal
    status: str


@dataclass(frozen=True, slots=True)
class Usage:
    quantity: int
    status: str


@dataclass(frozen=True, slots=True)
class Balance:
    amount_paid: Decimal
    payment_status: str
    retained: Decimal
    reserved: Decimal
    available: Decimal


def inr(value: Decimal) -> Decimal:
    """Require an exact, nonnegative NUMERIC(12,2) value. Never round a charge."""
    if (
        not isinstance(value, Decimal)
        or not value.is_finite()
        or not _ZERO <= value <= _MAX
    ):
        raise ValueError("Invalid INR amount")
    exact = value.quantize(_CENT, context=Context(prec=28))
    if value != exact:
        raise ValueError("Fractional paise")
    return exact


def _positive(quantity: int) -> int:
    if type(quantity) is not int or not 1 <= quantity <= 2147483647:
        raise ValueError("Invalid quantity")
    return quantity


def unit_net_amount(price: Decimal, discount: Decimal, tax: Decimal) -> Decimal:
    """Apply the historical allocations once, per unit."""
    with localcontext(Context(prec=28)):
        base = inr(price) - inr(discount)
        if base < 0:
            raise ValueError("Discount exceeds price")
        return inr(base + inr(tax))


def item_amount(quantity: int, unit_net: Decimal) -> Decimal:
    """Standard returns never include order-level charges."""
    with localcontext(Context(prec=28)):
        return inr(_positive(quantity) * inr(unit_net))


def order_total(
    lines: Iterable[tuple[int, Decimal]], shipping: Decimal, platform_fee: Decimal
) -> tuple[Decimal, Decimal]:
    """Return the reconciled item subtotal and total including fees."""
    with localcontext(Context(prec=28)):
        subtotal = _ZERO
        count = 0
        for count, (quantity, net) in enumerate(lines, 1):
            subtotal = inr(subtotal + item_amount(quantity, net))
        if not count:
            raise ValueError("Order has no items")
        return subtotal, inr(subtotal + inr(shipping) + inr(platform_fee))


def _consumes(status: str) -> bool:
    if status not in ("initiated", "processing", "completed", "failed"):
        raise ValueError("Unknown remedy status")
    return status != "failed"


def payment_balance(
    total: Decimal,
    amount_paid: Decimal,
    refunds: Iterable[RefundEntry],
    *,
    collection_failed: bool = False,
) -> Balance:
    """Reconcile one order. Available includes fees for cancellation accounting."""
    total, paid = inr(total), inr(amount_paid)
    if (
        not total
        or paid not in (_ZERO, total)
        or type(collection_failed) is not bool
        or (paid and collection_failed)
    ):
        raise ValueError("Invalid collection")
    with localcontext(Context(prec=28)):
        retained, reserved = paid, _ZERO
        for row in refunds:
            amount = inr(row.amount)
            if not amount or amount > paid:
                raise ValueError("Invalid refund amount")
            if not _consumes(row.status):
                continue
            if row.status == "completed":
                retained -= amount
            else:
                reserved += amount
            if reserved > retained:
                raise ValueError("Overdrawn payment")
        if not paid:
            status = "failed" if collection_failed else "unpaid"
        elif retained == paid:
            status = "paid"
        else:
            status = "partially_refunded" if retained else "refunded"
        return Balance(paid, status, retained, reserved, retained - reserved)


def remaining_quantity(
    purchased: int, refunds: Iterable[Usage], replacements: Iterable[Usage]
) -> int:
    """Count item-level usage only. Cancellation refunds have no line quantity."""
    remaining = _positive(purchased)
    for row in chain(refunds, replacements):
        quantity = _positive(row.quantity)
        if quantity > purchased:
            raise ValueError("Invalid historical quantity")
        if _consumes(row.status):
            remaining -= quantity
        if remaining < 0:
            raise ValueError("Overdrawn entitlement")
    return remaining
