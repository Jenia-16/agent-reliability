from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from uuid import UUID

import pytest

from agent_reliability.services import FixedClock
from agent_reliability.services.accounting import RefundEntry, payment_balance
from agent_reliability.services.eligibility import (
    Claim,
    Variant,
    price_matches,
    refund_decision,
    replacement_decision,
)
from agent_reliability.services.policies import check_terms, check_terms_at

AT = datetime(2026, 1, 1, tzinfo=UTC)
CLOCK = FixedClock(AT)
TERMS = {
    "schema_version": 1,
    "policy_version": "harbor-v1",
    "allowed": True,
    "window_days": 15,
    "allowed_reasons": ["damaged", "size_issue", "colour_preference"],
}
RETURN = Claim(TERMS, AT, "damaged", 2, 2, D(1000))
EXCHANGE = replace(
    RETURN,
    snapshot=dict(
        TERMS,
        allowed_types=[
            "same_product",
            "size_exchange",
            "colour_exchange",
            "size_colour_exchange",
        ],
    ),
    unit_net=D(800),
)
SOURCE = Variant(UUID(int=1), "sku-1", "S", "red")
PAID = payment_balance(D(2120), D(2120), [])


def test_return_fees_and_cod():
    result = refund_decision(RETURN, CLOCK, PAID, "credit_card", False)
    assert (
        result.eligible
        and result.amount == D(2000)
        and result.destination == "original_source"
    )
    assert PAID.available == D(2120)
    assert (
        refund_decision(RETURN, CLOCK, PAID, "cod", False).code
        == "DESTINATION_UNVERIFIED"
    )
    assert (
        refund_decision(RETURN, CLOCK, PAID, "cod", True).destination == "verified_cod"
    )
    assert (
        refund_decision(RETURN, CLOCK, PAID, "cod", 1).code == "DESTINATION_UNVERIFIED"
    )


def test_collection_and_reserved_funds():
    unpaid = payment_balance(D(2120), D(0), [])
    reserved = payment_balance(D(2120), D(2120), [RefundEntry(D(121), "processing")])
    assert refund_decision(RETURN, CLOCK, unpaid, "upi", False).code == "NOT_COLLECTED"
    assert (
        refund_decision(RETURN, CLOCK, reserved, "upi", False).code
        == "INSUFFICIENT_BALANCE"
    )


@pytest.mark.parametrize(
    "remaining,qty,code",
    [
        (0, 1, "INSUFFICIENT_QUANTITY"),
        (1, 2, "INSUFFICIENT_QUANTITY"),
        (1, True, "INVALID_QUANTITY"),
        (2, 0, "INVALID_QUANTITY"),
    ],
)
def test_shared_limits(remaining, qty, code):
    args = {"remaining": remaining, "quantity": qty}
    assert (
        refund_decision(replace(RETURN, **args), CLOCK, PAID, "upi", False).code == code
    )
    assert (
        replacement_decision(
            replace(EXCHANGE, **args), CLOCK, SOURCE, SOURCE, D(1200), 2, True
        ).code
        == code
    )


def test_zero_value_same_sku():
    assert (
        refund_decision(replace(RETURN, unit_net=D(0)), CLOCK, PAID, "upi", False).code
        == "ZERO_VALUE"
    )
    assert replacement_decision(
        replace(EXCHANGE, unit_net=D(0)), CLOCK, SOURCE, SOURCE, D(1200), 2, True
    ).eligible


@pytest.mark.parametrize(
    "size,colour,reason,price,code",
    [
        ("M", "red", "size_issue", 800, "ELIGIBLE"),
        ("S", "blue", "colour_preference", 800, "ELIGIBLE"),
        ("M", "blue", "size_issue", 800, "ELIGIBLE"),
        ("M", "blue", "colour_preference", 800, "ELIGIBLE"),
        ("M", "blue", "damaged", 600, "PRICE_MISMATCH"),
        ("M", "blue", "damaged", 1200, "PRICE_MISMATCH"),
        ("S", "blue", "size_issue", 800, "REASON_NOT_ALLOWED"),
        ("M", "red", "colour_preference", 800, "REASON_NOT_ALLOWED"),
        ("M", "red", "change_of_mind", 800, "REASON_NOT_ALLOWED"),
    ],
)
def test_variant_relationships(size, colour, reason, price, code):
    target = replace(SOURCE, sku="sku-2", size=size, colour=colour)
    assert (
        replacement_decision(
            replace(EXCHANGE, reason=reason), CLOCK, SOURCE, target, D(price), 2, True
        ).code
        == code
    )


def test_target_guards():
    assert replacement_decision(
        EXCHANGE, CLOCK, SOURCE, SOURCE, D(1200), 2, True
    ).eligible
    assert (
        replacement_decision(
            EXCHANGE, CLOCK, SOURCE, SOURCE, D(1200), 1, True
        ).review_code
        == "PR09"
    )
    assert (
        replacement_decision(
            EXCHANGE, CLOCK, SOURCE, SOURCE, D(1200), 2, False
        ).review_code
        == "PR09"
    )
    assert (
        replacement_decision(
            EXCHANGE,
            CLOCK,
            SOURCE,
            replace(SOURCE, product_id=UUID(int=2)),
            D(800),
            2,
            True,
        ).code
        == "INVALID_VARIANT"
    )
    assert (
        replacement_decision(
            replace(EXCHANGE, reason="size_issue"),
            CLOCK,
            SOURCE,
            SOURCE,
            D(800),
            2,
            True,
        ).code
        == "REASON_NOT_ALLOWED"
    )


def test_history_uses_earlier_terms_and_initiation():
    terms = dict(TERMS, policy_version="jacket-30-v1", window_days=30)
    created = AT + timedelta(days=18)
    assert check_terms_at("return", terms, AT, "damaged", created).eligible
    assert (
        check_terms(
            "return", terms, AT, "damaged", FixedClock(AT + timedelta(days=31))
        ).code
        == "WINDOW_EXPIRED"
    )


def test_historical_price_evidence_and_exact_paise():
    assert price_matches("same_product", D(800), None)
    assert not price_matches("size_exchange", D(800), None)
    assert not price_matches("size_exchange", D(800), D("800.01"))
    assert not price_matches("size_exchange", D(800), D("799.99"))


def test_delivery_and_missing_replacement_history():
    assert (
        refund_decision(
            replace(RETURN, delivered_at=None), CLOCK, PAID, "upi", False
        ).code
        == "NOT_DELIVERED"
    )
    assert (
        replacement_decision(
            replace(EXCHANGE, snapshot=None), CLOCK, SOURCE, SOURCE, None, 2, True
        ).review_code
        == "PR06"
    )
