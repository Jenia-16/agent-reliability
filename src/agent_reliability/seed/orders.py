"""Purchase facts, including exact preallocated paise and historical snapshots."""

from datetime import UTC, datetime, timedelta

from .catalog import policy
from .definitions import AS_OF, Dataset, Row, money, net, uid

# Each entry pins the line order used by the scenario map.
LINES = {
    1: "Blender1 Mug1",
    2: "Novel1 Atlas1",
    3: "Soap1 Cream1",
    4: "Shirt1 Phones1 Watch1",
    5: "Jacket1 Scarf1",
    6: "Lamp1",
    7: "Mug1 Pan1",
    8: "Tee1 Tee2",
    9: "Shirt1 Pants1",
    10: "Phones1",
    11: "Pan1 Mug1 Rack1",
    12: "Lamp1 Mug2",
    13: "Novel1",
    14: "Mouse1 Cable1",
    15: "Pan1",
    16: "Pan1 Shirt1",
    17: "Kurta1",
    18: "Mixer1 Lamp2",
    19: "Mug1 Mug2",
    20: "Hoodie1",
    21: "Mouse1",
    22: "Shirt1",
    23: "Denim1",
    24: "Denim1",
    25: "Cable1",
    26: "Denim1",
    27: "Shirt1",
    28: "Kettle1 Mug2",
    29: "Pan1 Cable1",
    30: "Lamp2 Lamp2",
    31: "Hub1 Memoir1",
    52: "Lamp1",
}
AGES = [
    18,
    2,
    2,
    10,
    18,
    6,
    4,
    3,
    4,
    7,
    8,
    4,
    6,
    2,
    7,
    5,
    5,
    6,
    3,
    2,
    5,
    4,
    5,
    5,
    3,
    4,
    5,
    3,
    0,
    2,
    45,
]


def purchase(data: Dataset, key: str, sku: str, qty: int, at: datetime) -> Row:
    variant = data.tables["product_variants"][sku]
    product = data.tables["products"][sku[:-1]]
    price = variant["current_price"]
    if sku == "Shirt1" and at < AS_OF - timedelta(days=6):
        price = money(800)
    discount = money(100 if key.startswith(("O06.", "O52.")) else int(price) // 20)
    tax = money(100 if key.startswith(("O06.", "O52.")) else int(price) // 10)
    base = price + discount - tax
    if key == "O29.2":
        discount, base, tax = price, price, money(0)
    if key.startswith("O30."):
        base = money(900)
        discount = money("33.33" if key.endswith("1") else "33.34")
        tax = money("66.67" if key.endswith("1") else "66.66")
    return {
        "order_item_id": uid(key),
        "order_id": uid(key[:3]),
        "variant_id": uid(sku),
        "quantity": qty,
        "unit_price_at_purchase": base,
        "unit_discount": discount,
        "unit_tax": tax,
        "return_policy_snapshot": policy(
            product, False, sku.startswith("Jacket") and at < product["updated_at"]
        ),
        "replacement_policy_snapshot": policy(product, True),
        "created_at": at,
    }


def orders(data: Dataset) -> None:
    items = data.tables["order_items"]
    # Pin one-line purchases, then distribute the remaining basket sizes.
    sizes = iter([1, 4, 3, 2, 3, 4, 3, 3] * 2 + [3, 4, 3, 2, 4, 4, 3, 3])
    choices = [
        s
        for s, v in data.tables["product_variants"].items()
        if v["is_active"] and s != "Jacket1"
    ]
    methods = {
        **dict.fromkeys([3, 7, 14, 15, 26, 32, 34, 40, 43, 47, 55], "cod"),
        **dict.fromkeys([1, 5, 9, 11, 12, 18, 21, 23, 33, 41, 49, 52], "credit_card"),
        **dict.fromkeys([2, 6, 13, 19, 25, 35, 42, 53], "debit_card"),
        **dict.fromkeys([4, 17, 31, 37, 51], "net_banking"),
    }
    for i in range(1, 57):
        key = f"O{i:02}"
        customer = i if i <= 30 else (i - 31) % 14 + 1
        state = (
            "delivered"
            if i <= 31
            else "shipped"
            if i <= 39
            else "confirmed"
            if i <= 46
            else "pending"
            if i <= 51
            else "cancelled"
        )
        method = methods.get(i, "upi")
        delivered = (
            AS_OF - timedelta(days=AGES[i - 1], hours=i % 6) if i <= 31 else None
        )
        if i == 10:
            delivered = datetime(2026, 12, 1, 20, tzinfo=UTC)
        age = 8 if i in (32, 33, 34, 55) else 3 if i <= 39 else 1 if i <= 51 else 9
        ordered = (
            delivered - timedelta(days=3, hours=6)
            if delivered
            else AS_OF - timedelta(days=age, minutes=13 * i)
        )
        shipped = ordered + timedelta(days=1) if i <= 39 else None
        expected = ordered + timedelta(days=4)
        if i in (32, 33, 34):
            expected = AS_OF - timedelta(hours={32: 70, 33: 72, 34: 48}[i])
        if i == 35:
            expected = None
        cancelled = ordered + timedelta(hours=2) if i >= 52 else None
        if i in LINES:
            skus = LINES[i].split()
        else:
            size = next(sizes)
            skus = [choices[(i * 11 + j * 7) % len(choices)] for j in range(size)]
        subtotal = money(0)
        for j, sku in enumerate(skus, 1):
            alias = f"{key}.{j}"
            qty = (
                3
                if alias == "O07.1"
                else 2
                if j == 1 and i in (6, 12, 19, 26, 30, 36, 42, 48, 52)
                else 1
            )
            items[alias] = purchase(data, alias, sku, qty, ordered)
            subtotal += qty * net(items[alias])
        shipping = money(
            100 if i in (6, 52) else 0 if i % 3 == 0 or subtotal >= 2000 else 49
        )
        fee = money(20 if i in (6, 52) else 0 if i == 15 else 9)
        total = subtotal + shipping + fee
        payment = (
            "failed"
            if i in (49, 51)
            else "unpaid"
            if (method == "cod" and not delivered) or i in (48, 56)
            else "paid"
        )
        data.tables["orders"][key] = {
            "order_id": uid(key),
            "order_reference": f"SS-26-{10000 + i}",
            "customer_id": uid(f"C{customer:02}"),
            "order_status": state,
            "payment_method": method,
            "payment_status": payment,
            "item_subtotal": subtotal,
            "shipping_charge": shipping,
            "platform_fee": fee,
            "total_amount": total,
            "amount_paid": total if payment == "paid" else money(0),
            "ordered_at": ordered,
            "expected_delivery_at": expected,
            "shipped_at": shipped,
            "delivered_at": delivered,
            "cancelled_at": cancelled,
            "tracking_reference": f"DEMO-TRACK-{i:04}" if shipped and i != 35 else None,
            "cancellation_approval_id": None,
            "cancellation_idempotency_key": None,
            "updated_at": cancelled or delivered or shipped or ordered,
        }
        data.history[key] = {
            "cod_verified": data.tables["customers"][f"C{customer:02}"][
                "refund_destination_verified"
            ]
            if method == "cod"
            else None,
            "collected_at": (delivered if method == "cod" else ordered)
            if payment == "paid"
            else None,
            "prior_status": ("pending" if i in (55, 56) else "confirmed")
            if cancelled
            else None,
        }
