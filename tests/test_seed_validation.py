"""Corruption exists only in independent in-memory copies."""

from datetime import timedelta
from decimal import Decimal

import pytest

from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.seed.validation import validate


@pytest.mark.parametrize(
    "table,key,field,value",
    [
        ("customers", "C01", "email", "bad"),
        ("products", "Soap", "return_policy_override", {"window_days": 5}),
        ("order_items", "O04.1", "return_policy_snapshot", None),
        ("order_items", "O04.1", "replacement_policy_snapshot", {"allowed": "true"}),
        ("order_items", "O05.1", "unit_tax", Decimal("0.00")),
        ("order_items", "O06.1", "unit_net_amount", Decimal("1000.00")),
        ("orders", "O06", "payment_status", "refunded"),
        ("orders", "O07", "amount_paid", Decimal("10.00")),
        ("orders", "O07", "ordered_at", AS_OF.replace(tzinfo=None)),
        ("orders", "O54", "order_status", "confirmed"),
        ("refunds", "R07", "refund_amount", Decimal("199.01")),
        ("refunds", "R11B", "order_id", uid("O02")),
        ("refunds", "R15", "refund_destination_type", "original_source"),
        ("refunds", "R52", "quantity", 1),
        ("replacements", "X22", "replacement_variant_id", uid("Mug1")),
        ("replacements", "X23", "reason_code", "size_issue"),
        ("replacements", "X07", "approval_id", uid("approval/X12")),
        ("support_tickets", "T01", "priority", "medium"),
        ("support_tickets", "T09", "customer_id", uid("C01")),
        ("support_tickets", "T13", "idempotency_key", uid("op/X07")),
        ("action_approvals", "A/X12", "status", "approved"),
        ("action_approvals", "A/X22", "customer_id", uid("C02")),
        ("product_variants", "Cable1", "stock_quantity", 15),
    ],
)
def test_invalid_rows(table, key, field, value):
    data = generate()
    data.tables[table][key][field] = value
    with pytest.raises(ValueError):
        validate(data)


def test_consumption_and_grant_deadlines():
    for grant in (True, False):
        data = generate()
        a = data.tables["action_approvals"]["A/cancel/O52"]
        if grant:
            a["created_at"] = a["approved_at"] - timedelta(minutes=30)
        else:
            a["consumed_at"] = a["expires_at"]
        with pytest.raises(ValueError, match="deadline"):
            validate(data)


def test_changed_selection():
    data = generate()
    data.tables["action_approvals"]["A/return/O11"]["action_parameters"]["items"][0][
        "quantity"
    ] = 2
    with pytest.raises(ValueError, match="payload"):
        validate(data)


def test_transient_stock_even_for_failed_attempt():
    data = generate()
    data.opening["Cable1"] = 0
    data.tables["product_variants"]["Cable1"]["stock_quantity"] = 0
    with pytest.raises(ValueError, match="X25 stock"):
        validate(data)


def test_overlapping_entitlement():
    data = generate()
    data.tables["replacements"]["X07"]["quantity"] = 3
    data.tables["action_approvals"]["A/X07"]["action_parameters"]["quantity"] = 3
    with pytest.raises(ValueError, match="entitlement"):
        validate(data)


def test_initiation_evidence():
    data = generate()
    data.history["X22"]["price"] = Decimal("600.00")
    with pytest.raises(ValueError, match="exchange price"):
        validate(data)
    data = generate()
    data.history["O15"]["cod_verified"] = False
    with pytest.raises(ValueError, match="verification"):
        validate(data)
    data = generate()
    data.tables["orders"]["O32"]["expected_delivery_at"] = data.tables[
        "support_tickets"
    ]["T08"]["created_at"] - timedelta(hours=48)
    with pytest.raises(ValueError, match="overdue"):
        validate(data)
