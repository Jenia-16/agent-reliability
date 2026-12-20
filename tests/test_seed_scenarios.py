"""Check facts available to future scenarios without invoking services."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

import pytest

from agent_reliability.models import Base
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import AS_OF, KOLKATA, net, uid
from agent_reliability.seed.scenarios import SCENARIOS


@pytest.fixture
def rows():
    return generate().tables


def test_traceability(rows):
    assert set(SCENARIOS) == {f"SC{i:02}" for i in range(1, 23)}
    assert {uc for uses, _ in SCENARIOS.values() for uc in uses.split()} == {
        f"{i:02}" for i in range(1, 8)
    }
    assert {x["reason_code"] for x in rows["support_tickets"].values()} == {
        f"PR{i:02}" for i in range(1, 14) if i != 6
    }


def test_table_shapes(rows):
    assert rows.keys() == Base.metadata.tables.keys()
    for name, table in Base.metadata.tables.items():
        keys = set()
        for row in rows[name].values():
            assert row.keys() == {c.name for c in table.columns if c.computed is None}
            pk = tuple(row[c.name] for c in table.primary_key)
            assert pk not in keys
            keys.add(pk)
            for col in table.columns:
                if col.computed is None:
                    assert col.nullable or row[col.name] is not None
                    if isinstance(row[col.name], str) and col.type.length:
                        assert len(row[col.name]) <= col.type.length
            for fk in table.foreign_key_constraints:
                local = tuple(row[e.parent.name] for e in fk.elements)
                if None not in local:
                    assert any(
                        local == tuple(r[e.column.name] for e in fk.elements)
                        for r in rows[fk.referred_table.name].values()
                    )


def test_terms(rows):
    def windows(key):
        line = rows["order_items"][key]
        return tuple(
            line[m + "_policy_snapshot"]["window_days"]
            for m in ("return", "replacement")
        )

    assert windows("O01.1") == (21, 10)
    assert windows("O02.1") == (None, 7)
    assert windows("O03.1") == (None, None)
    assert windows("O04.1") == (15, 15)
    assert windows("O04.2") == (7, 7)
    assert windows("O04.3") == (None, 7)
    assert windows("O05.1") == (30, 15)
    assert rows["products"]["Jacket"]["return_policy_override"] is None


def test_clock(rows):
    orders = rows["orders"]
    for key, days in [
        ("O01", 18),
        ("O02", 2),
        ("O04", 10),
        ("O05", 18),
        ("O10", 7),
        ("O29", 0),
    ]:
        assert (
            AS_OF.astimezone(KOLKATA).date()
            - orders[key]["delivered_at"].astimezone(KOLKATA).date()
        ).days == days
    assert (AS_OF + timedelta(hours=6, minutes=30)).astimezone(KOLKATA).day == 10
    assert AS_OF - orders["O34"]["expected_delivery_at"] == timedelta(hours=48)
    assert (
        orders["O35"]["expected_delivery_at"]
        is orders["O35"]["tracking_reference"]
        is None
    )
    assert orders["O32"]["customer_id"] == orders["O02"]["customer_id"] == uid("C02")
    assert orders["O01"]["customer_id"] != uid("C02")
    assert orders["O47"]["amount_paid"] == orders["O55"]["amount_paid"] == 0
    assert orders["O41"]["amount_paid"] > 0
    assert (
        orders["O54"]["payment_status"] == "paid"
        and rows["refunds"]["R54"]["status"] == "failed"
    )
    assert (
        orders["O14"]["payment_method"] == "cod"
        and not rows["customers"]["C14"]["refund_destination_verified"]
    )


def test_quantity_and_allocations(rows):
    items = rows["order_items"]
    assert (
        items["O07.1"]["quantity"]
        - rows["refunds"]["R07"]["quantity"]
        - rows["replacements"]["X07"]["quantity"]
        == 1
    )
    assert net(items["O29.2"]) == 0
    assert [
        sum(items[k][f] * items[k]["quantity"] for k in ("O30.1", "O30.2"))
        for f in ("unit_discount", "unit_tax")
    ] == [Decimal("100.00"), Decimal("200.00")]
    a, b = rows["refunds"]["R11"], rows["refunds"]["R11B"]
    assert (
        a["operation_id"] == b["operation_id"] and a["approval_id"] == b["approval_id"]
    )
    assert a["idempotency_key"] != b["idempotency_key"]
    assert rows["replacements"]["X12"]["failure_code"] == "REVIEW_UNKNOWN"
    assert rows["product_variants"]["Lamp1"]["stock_quantity"] == 3
    assert rows["product_variants"]["Tee1"]["stock_quantity"] == 1
    assert rows["product_variants"]["Kettle1"]["stock_quantity"] == 0


def test_exchange_prices(rows):
    assert net(rows["order_items"]["O09.1"]) == 800
    assert [
        rows["product_variants"][f"Shirt{i}"]["current_price"] for i in range(1, 7)
    ] == [1200, 800, 800, 800, 600, 1200]
    assert rows["replacements"]["X16"]["replacement_variant_id"] == uid("Shirt1")
    assert net(rows["order_items"]["O16.2"]) == 800


def test_distributions(rows):
    buyers = Counter(o["customer_id"] for o in rows["orders"].values())
    assert len(buyers) == 30 and sum(n > 1 for n in buyers.values()) == 14
    assert Counter(
        Counter(i["order_id"] for i in rows["order_items"].values()).values()
    ) == {1: 16, 2: 19, 3: 14, 4: 7}
    levels = [v["stock_quantity"] for v in rows["product_variants"].values()]
    assert [
        sum(lo <= n <= hi for n in levels)
        for lo, hi in [(0, 0), (1, 1), (2, 5), (6, 20), (21, 100)]
    ] == [7, 6, 14, 25, 20]
    assert all(c["email"].endswith("@example.com") for c in rows["customers"].values())
