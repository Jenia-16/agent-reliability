from decimal import Decimal as D
from decimal import localcontext

import pytest

from agent_reliability.services.accounting import (
    RefundEntry,
    Usage,
    order_total,
    payment_balance,
    remaining_quantity,
    unit_net_amount,
)


def test_exact_split_paise_and_fees():
    with localcontext() as ctx:
        ctx.prec = 4
        first = unit_net_amount(D(900), D("33.33"), D("66.67"))
        last = unit_net_amount(D(900), D("33.34"), D("66.66"))
        assert (first, last) == (D("933.34"), D("933.32"))
        assert order_total([(2, first), (1, last)], D(49), D(9)) == (D(2800), D(2858))


def test_settlement_reservation_and_cancellation():
    paid = D(2120)
    assert payment_balance(paid, paid, []).available == paid
    settled = payment_balance(paid, paid, [RefundEntry(D(2000), "completed")])
    assert settled.payment_status == "partially_refunded"
    assert settled.retained == settled.available == D(120)
    reserved = payment_balance(paid, paid, [RefundEntry(paid, "processing")])
    assert reserved.retained == paid and reserved.available == 0
    assert reserved.payment_status == "paid"
    assert (
        payment_balance(paid, paid, [RefundEntry(paid, "completed")]).payment_status
        == "refunded"
    )
    assert (
        payment_balance(paid, D(0), [], collection_failed=True).payment_status
        == "failed"
    )
    assert payment_balance(paid, D(0), []).payment_status == "unpaid"


def test_uncertain_and_failed():
    balance = payment_balance(
        D(100),
        D(100),
        [
            RefundEntry(D(50), "completed"),
            RefundEntry(D(5), "initiated"),
            RefundEntry(D(10), "processing"),
            RefundEntry(D(25), "failed"),
        ],
    )
    assert (balance.retained, balance.reserved, balance.available) == (
        D(50),
        D(15),
        D(35),
    )
    refunds = [Usage(1, "completed"), Usage(1, "failed")]
    replacements = [Usage(1, "completed")]
    assert remaining_quantity(3, refunds, replacements) == 1
    assert remaining_quantity(3, refunds, [*replacements, Usage(1, "processing")]) == 0
    with pytest.raises(ValueError):
        remaining_quantity(2, refunds, [*replacements, Usage(1, "initiated")])


@pytest.mark.parametrize(
    "amount", [0.1, D("NaN"), D("Infinity"), D(-1), D("0.001"), D(10000000000)]
)
def test_invalid_money(amount):
    with pytest.raises(ValueError):
        unit_net_amount(amount, D(0), D(0))


@pytest.mark.parametrize(
    "function,args",
    [
        (unit_net_amount, (D(5), D(6), D(9))),
        (order_total, ([], D(0), D(0))),
        (payment_balance, (D(10), D(9), [])),
        (payment_balance, (D(0), D(0), [])),
        (payment_balance, (D(10), D(10), [RefundEntry(D(11), "processing")])),
        (payment_balance, (D(10), D(10), [RefundEntry(D(0), "failed")])),
        (remaining_quantity, (1, [Usage(True, "completed")], [])),
        (remaining_quantity, (1, [], [Usage(1, "pending")])),
    ],
)
def test_inconsistent_inputs(function, args):
    with pytest.raises(ValueError):
        function(*args)
