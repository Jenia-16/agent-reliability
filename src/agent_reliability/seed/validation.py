"""Audit the closed v1 history. No service actions or database access."""

from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from .catalog import TYPES, policy
from .definitions import AS_OF, KOLKATA, Dataset, Row, net, uid
from .scenarios import SCENARIOS


def require(ok: object, context: str) -> None:
    if not ok:
        raise ValueError(context)


def validate(data: Dataset) -> None:
    """Reject inconsistent or incomplete fixture records, even under python -O."""
    try:
        audit(data)
    except (KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as exc:
        raise ValueError(f"Malformed fixture: {exc}") from exc


def audit(data: Dataset) -> None:
    t = data.tables
    aliases = {k for group in t.values() for k in group}
    require(len(aliases) == sum(map(len, t.values())), "duplicate alias")
    for code, (_, refs) in SCENARIOS.items():
        require(set(refs.split()) <= aliases, code)
    for table, field in (
        ("customers", "email"),
        ("orders", "order_reference"),
        ("product_variants", "sku"),
        ("refunds", "idempotency_key"),
        ("support_tickets", "idempotency_key"),
    ):
        require(len({r[field] for r in t[table].values()}) == len(t[table]), field)
    for group in t.values():
        for key, row in group.items():
            for field, v in row.items():
                if isinstance(v, datetime):
                    require(
                        v.utcoffset() == timedelta(0)
                        and (
                            field in ("expected_delivery_at", "expires_at")
                            or v <= AS_OF
                        ),
                        key,
                    )
                if isinstance(v, Decimal):
                    require(
                        v.is_finite() and v >= 0 and v.as_tuple().exponent == -2, key
                    )
            if "updated_at" in row:
                require(
                    row["updated_at"] >= row.get("created_at", row.get("ordered_at")),
                    key,
                )
    customers = {c["customer_id"]: c for c in t["customers"].values()}
    products = {p["product_id"]: p for p in t["products"].values()}
    variants = {v["variant_id"]: v for v in t["product_variants"].values()}
    orders = {o["order_id"]: o for o in t["orders"].values()}
    items = {x["order_item_id"]: x for x in t["order_items"].values()}
    require(
        {v["product_id"] for v in variants.values()} == products.keys(),
        "catalogue coverage",
    )
    require(
        len({(v["product_id"], v["size"], v["colour"]) for v in variants.values()})
        == len(variants),
        "variant uniqueness",
    )
    totals = Counter()
    for key, item in t["order_items"].items():
        order = orders[item["order_id"]]
        variant = variants[item["variant_id"]]
        product = products[variant["product_id"]]
        require(
            item["created_at"] == order["ordered_at"] >= variant["created_at"]
            and item["quantity"] > 0
            and item["unit_discount"] <= item["unit_price_at_purchase"]
            and "unit_net_amount" not in item,
            key,
        )
        for replacement, name in enumerate(("return", "replacement")):
            snap = item[f"{name}_policy_snapshot"]
            legacy = (
                product["product_id"] == uid("Jacket")
                and item["created_at"] < product["updated_at"]
                and not replacement
            )
            require(
                snap == policy(product, bool(replacement), legacy), key + " snapshot"
            )
            require(
                snap["allowed"]
                == bool(snap["allowed_reasons"])
                == bool(snap["window_days"])
                and (not replacement or bool(snap["allowed_types"]) == snap["allowed"]),
                key + " policy",
            )
        totals[item["order_id"]] += net(item) * item["quantity"]
    for key, o in t["orders"].items():
        ordered = o["ordered_at"]
        state = o["order_status"]
        require(
            customers[o["customer_id"]]["created_at"] <= ordered
            and totals[o["order_id"]] == o["item_subtotal"] > 0,
            key,
        )
        require(
            o["total_amount"]
            == o["item_subtotal"] + o["shipping_charge"] + o["platform_fee"],
            key + " total",
        )
        require(
            bool(o["shipped_at"]) == (state in ("shipped", "delivered"))
            and bool(o["delivered_at"]) == (state == "delivered"),
            key,
        )
        require(
            ordered
            <= (o["shipped_at"] or ordered)
            <= (o["delivered_at"] or o["updated_at"])
            <= o["updated_at"],
            key,
        )
        require((o["expected_delivery_at"] or ordered) >= ordered, key)
        for field in (
            "cancelled_at",
            "cancellation_approval_id",
            "cancellation_idempotency_key",
        ):
            require(bool(o[field]) == (state == "cancelled"), key)
        collection = data.history[key]["collected_at"]
        require(
            o["amount_paid"] == (o["total_amount"] if collection else 0),
            key + " collection",
        )
        if collection:
            require(
                ordered <= collection <= AS_OF
                and (o["payment_method"] != "cod" or collection == o["delivered_at"]),
                key,
            )
    check_operations(data, orders, items, variants)
    # v1 is closed. Also reject any unrecognised changes to curated facts.
    from .dataset import generate

    expected = generate()
    require(
        data.history == expected.history and data.opening == expected.opening,
        "historical evidence",
    )
    for table, rows in expected.tables.items():
        require(t[table].keys() == rows.keys(), table)
        for alias, row in rows.items():
            require(t[table][alias] == row, f"unexpected v1 record {alias}")
    require(t.keys() == expected.tables.keys(), "unexpected table")


def check_operations(data: Dataset, orders: dict, items: dict, variants: dict) -> None:
    t = data.tables
    history = {
        order["order_id"]: data.history[key] for key, order in t["orders"].items()
    }
    auths = {a["approval_id"]: a for a in t["action_approvals"].values()}
    operations = {a["operation_id"] for a in auths.values()}
    require(
        len(operations) == len(auths) == len(t["action_approvals"]),
        "authorization uniqueness",
    )
    used = set()
    for a in auths.values():
        start = a["created_at"]
        grant = a["approved_at"]
        require(
            a["status"] == "consumed"
            and start <= grant < start + timedelta(minutes=30)
            and grant
            <= a["consumed_at"]
            < a["expires_at"]
            == grant + timedelta(minutes=15),
            "approval deadline",
        )

    def bind(
        aid: UUID, op: UUID, customer: UUID, action: str, at: datetime, params: Row
    ) -> None:
        a = auths[aid]
        require(
            aid not in used
            and (op, customer, action, at)
            == (
                a["operation_id"],
                a["customer_id"],
                a["action_type"],
                a["consumed_at"],
            ),
            action + " identity",
        )
        require(
            a["action_parameters"] == dict(schema_version=1, **params),
            action + " payload",
        )
        used.add(aid)

    check_tickets(t, orders, items, operations, bind)
    groups = defaultdict(list)
    settled = Counter()
    events = []
    for table in ("refunds", "replacements"):
        for key, row in t[table].items():
            at = row["created_at"]
            status = row["status"]
            require(
                bool(row["completed_at"]) == (status == "completed")
                and at <= (row["completed_at"] or at) <= row["updated_at"],
                key,
            )
            require(
                status == "processing"
                or bool(row["failure_code"]) == (status == "failed"),
                key,
            )
            item = items[row["order_item_id"]] if row["order_item_id"] else None
            order = orders[item["order_id"] if item else row["order_id"]]
            replacement = table == "replacements"
            if item:
                snapshot = item[
                    "replacement_policy_snapshot"
                    if replacement
                    else "return_policy_snapshot"
                ]
                delivery = order["delivered_at"]
                days = (
                    at.astimezone(KOLKATA).date() - delivery.astimezone(KOLKATA).date()
                ).days
                require(
                    delivery <= at
                    and 0 <= days <= snapshot["window_days"]
                    and snapshot["allowed"]
                    and row["reason_code"] in snapshot["allowed_reasons"]
                    and row["quantity"] > 0,
                    key + " eligibility",
                )
            if replacement:
                params = replacement_payload(
                    key, row, item, variants, data.history[key]
                )
                bind(
                    row["approval_id"],
                    row["idempotency_key"],
                    order["customer_id"],
                    "initiate_replacement",
                    at,
                    params,
                )
            else:
                require(
                    order["order_id"] == row["order_id"] and row["refund_amount"] > 0,
                    key,
                )
                cod = order["payment_method"] == "cod"
                facts = history[order["order_id"]]
                require(
                    facts["collected_at"] is not None and facts["collected_at"] <= at,
                    key + " collection",
                )
                require(
                    not cod or facts["cod_verified"],
                    key + " verification",
                )
                require(
                    row["refund_destination_type"]
                    == ("verified_cod" if cod else "original_source"),
                    key,
                )
                if item:
                    require(
                        row["refund_amount"] == net(item) * row["quantity"]
                        and row["refund_type"] == "item_return",
                        key + " amount",
                    )
                    groups[row["operation_id"]].append(row)
                else:
                    require(
                        row["operation_id"] == order["cancellation_idempotency_key"]
                        and row["approval_id"] == order["cancellation_approval_id"]
                        and row["reason_code"]
                        == row["refund_type"]
                        == "order_cancellation"
                        and at == order["cancelled_at"]
                        and row["quantity"] is None
                        and row["refund_amount"] == order["amount_paid"],
                        key,
                    )
                if status == "completed":
                    settled[row["order_id"]] += row["refund_amount"]
            events.append((at, key, 1, row))
            if status == "failed":
                events.append((row["updated_at"], key, -1, row))
    check_refund_groups(groups, orders, bind)
    check_payments(data, settled, bind)
    require(used == auths.keys(), "unused approval")
    reconcile(data, events, items, orders)


def reconcile(data: Dataset, events: list, items: dict, orders: dict) -> None:
    """Apply reservations before confirmed releases, including transient stock use."""
    t = data.tables
    stock = data.opening.copy()
    quantities = Counter()
    funds = Counter()
    for _, key, sign, row in sorted(events):
        line = row["order_item_id"]
        if line:
            quantities[line] += sign * row["quantity"]
            require(
                0 <= quantities[line] <= items[line]["quantity"], key + " entitlement"
            )
        if "refund_id" in row:
            oid = row["order_id"]
            funds[oid] += sign * row["refund_amount"]
            require(0 <= funds[oid] <= orders[oid]["amount_paid"], key + " balance")
        else:
            sku = data.history[key]["sku"]
            stock[sku] -= sign * row["quantity"]
            require(stock[sku] >= 0, key + " stock")
    require(
        stock == {k: v["stock_quantity"] for k, v in t["product_variants"].items()},
        "closing stock",
    )


def replacement_payload(
    key: str, row: Row, item: Row, variants: dict, evidence: Row
) -> Row:
    """Check the observed offer before comparing its approval."""
    snapshot = item["replacement_policy_snapshot"]
    source = variants[item["variant_id"]]
    target = variants[row["replacement_variant_id"]]
    kind = row["replacement_type"]
    idx = 2 * int(source["colour"] != target["colour"]) + int(
        source["size"] != target["size"]
    )
    require(
        source["product_id"] == target["product_id"]
        and evidence["active"]
        and uid(evidence["sku"]) == target["variant_id"]
        and kind == TYPES[idx]
        and kind in snapshot["allowed_types"],
        key + " variant",
    )
    reason = row["reason_code"]
    require(
        (reason != "size_issue" or idx in (1, 3))
        and (reason != "colour_preference" or idx in (2, 3)),
        key + " reason",
    )
    params = {
        f: str(row[f])
        for f in (
            "order_item_id",
            "replacement_variant_id",
            "reason_code",
            "replacement_type",
        )
    }
    params.update(quantity=row["quantity"], unit_net_amount=str(net(item)))
    if idx:
        require(evidence["price"] == net(item), key + " exchange price")
        params["target_price"] = str(evidence["price"])
    return params


def check_tickets(
    t: dict, orders: dict, items: dict, operations: set[UUID], bind: Callable
) -> None:
    for key, ticket in t["support_tickets"].items():
        owner = ticket["customer_id"]
        params = {
            f: str(ticket[f])
            for f in ("order_id", "order_item_id", "reason_code", "description")
            if ticket[f] is not None
        }
        if ticket["order_id"]:
            require(orders[ticket["order_id"]]["customer_id"] == owner, key)
        if ticket["order_item_id"]:
            require(
                items[ticket["order_item_id"]]["order_id"] == ticket["order_id"], key
            )
        code = int(ticket["reason_code"][2:])
        at = ticket["created_at"]
        if code in (1, 8):
            delayed = orders[ticket["order_id"]]
            require(
                at - delayed["expected_delivery_at"] > timedelta(hours=48)
                and delayed["order_status"] == "shipped",
                key + " overdue",
            )
        if code in (3, 4, 7):
            cause = {
                3: t["refunds"]["R54"],
                4: t["replacements"]["X25"],
                7: t["replacements"]["X13"],
            }[code]
            require(
                cause["status"] == ("completed" if code == 7 else "failed")
                and cause["updated_at"] <= at,
                key + " incident",
            )
        require(
            ticket["priority"]
            == (
                "urgent"
                if code <= 2
                else "high"
                if code <= 7
                else "medium"
                if code <= 11
                else "low"
            ),
            key + " priority",
        )
        op = ticket["idempotency_key"]
        if ticket["approval_id"]:
            require(ticket["authorization_source"] == "confirmed_approval", key)
            bind(
                ticket["approval_id"],
                op,
                owner,
                "create_support_ticket",
                ticket["created_at"],
                params,
            )
        else:
            require(
                ticket["authorization_source"] == "explicit_request"
                and op not in operations,
                key,
            )
            operations.add(op)


def check_refund_groups(groups: dict, orders: dict, bind: Callable) -> None:
    for op, group in groups.items():
        first = group[0]
        order = orders[first["order_id"]]
        lines = []
        for r in sorted(group, key=lambda r: str(r["order_item_id"])):
            require(
                all(
                    r[k] == first[k]
                    for k in (
                        "order_id",
                        "approval_id",
                        "created_at",
                        "refund_destination_type",
                    )
                ),
                "refund group",
            )
            lines.append(
                {
                    "order_item_id": str(r["order_item_id"]),
                    "quantity": r["quantity"],
                    "reason_code": r["reason_code"],
                    "amount": str(r["refund_amount"]),
                }
            )
        require(
            len({r["order_item_id"] for r in group}) == len(group),
            "duplicate refund line",
        )
        bind(
            first["approval_id"],
            op,
            order["customer_id"],
            "initiate_refund",
            first["created_at"],
            {
                "order_id": str(first["order_id"]),
                "items": lines,
                "total": str(sum(r["refund_amount"] for r in group)),
                "currency": "INR",
                "refund_destination_type": first["refund_destination_type"],
            },
        )


def check_payments(data: Dataset, settled: Counter, bind: Callable) -> None:
    t = data.tables
    for key, o in t["orders"].items():
        oid = o["order_id"]
        paid = o["amount_paid"]
        if paid:
            require(
                o["payment_status"]
                == (
                    "refunded"
                    if settled[oid] == paid
                    else "partially_refunded"
                    if settled[oid]
                    else "paid"
                ),
                key + " payment",
            )
        else:
            require(o["payment_status"] in ("failed", "unpaid"), key)
        if o["cancelled_at"]:
            require(
                data.history[key]["prior_status"] in ("confirmed", "pending")
                and o["ordered_at"] <= o["cancelled_at"] <= o["updated_at"],
                key,
            )
            rows = [r for r in t["refunds"].values() if r["order_id"] == oid]
            require(len(rows) == int(bool(paid)), key + " cancellation refund")
            params = {
                "order_id": str(oid),
                "refund_amount": str(paid),
                "currency": "INR",
            }
            if paid:
                params["refund_destination_type"] = rows[0]["refund_destination_type"]
            bind(
                o["cancellation_approval_id"],
                o["cancellation_idempotency_key"],
                o["customer_id"],
                "cancel_order",
                o["cancelled_at"],
                params,
            )
