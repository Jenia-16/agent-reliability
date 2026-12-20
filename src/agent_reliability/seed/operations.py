"""Historical outcomes only. No live actions or pending authorizations."""

from datetime import datetime, timedelta
from uuid import UUID

from .catalog import TYPES
from .definitions import AS_OF, Dataset, Row, money, net, uid


def approval(
    data: Dataset, key: str, order: Row, action: str, at: datetime, params: Row
) -> Row:
    row = {
        "approval_id": uid("approval/" + key),
        "operation_id": uid("op/" + key),
        "customer_id": order["customer_id"],
        "action_type": action,
        "action_parameters": dict(schema_version=1, **params),
        "status": "consumed",
        "created_at": at - timedelta(minutes=10),
        "approved_at": at - timedelta(minutes=5),
        "expires_at": at + timedelta(minutes=10),
        "consumed_at": at,
    }
    data.tables["action_approvals"]["A/" + key] = row
    return row


def lifecycle(status: str, at: datetime, uncertain: bool = False) -> Row:
    end = at + timedelta(
        hours=4 if status in ("completed", "failed") else int(status == "processing")
    )
    return {
        "status": status,
        "created_at": at,
        "updated_at": end,
        "completed_at": end if status == "completed" else None,
        "failure_code": "REVIEW_UNKNOWN"
        if uncertain
        else "CONFIRMED_NOT_FULFILLED"
        if status == "failed"
        else None,
    }


def refunds(data: Dataset) -> None:
    for i in (6, 7, 11, 15, 16, 17, 18, 19, 20, 21, 52, 53, 54, 55, 56):
        key = f"O{i:02}"
        order = data.tables["orders"][key]
        cancelled = i >= 52
        op = ("cancel/" if cancelled else "return/") + key
        at = order["cancelled_at"] or (
            AS_OF - timedelta(hours=2)
            if i in (19, 20)
            else order["delivered_at"] + timedelta(hours=12)
        )
        destination = (
            "verified_cod" if order["payment_method"] == "cod" else "original_source"
        )
        lines = []
        if not cancelled:
            for j in range(1, 3 if i == 11 else 2):
                item = data.tables["order_items"][f"{key}.{j}"]
                qty = 2 if i == 6 else 1
                reason = {
                    7: "damaged",
                    16: "incorrect_product",
                    17: "size_issue",
                    18: "defective",
                    20: "colour_preference",
                }.get(i, "change_of_mind")
                lines.append(
                    {
                        "order_item_id": str(item["order_item_id"]),
                        "quantity": qty,
                        "reason_code": reason,
                        "amount": str(qty * net(item)),
                    }
                )
            lines.sort(key=lambda x: x["order_item_id"])
        total = (
            order["amount_paid"]
            if cancelled
            else sum(money(line["amount"]) for line in lines)
        )
        params = {"order_id": str(order["order_id"]), "currency": "INR"}
        if total:
            params["refund_destination_type"] = destination
        if cancelled:
            params["refund_amount"] = str(total)
        else:
            params.update(items=lines, total=str(total))
        auth = approval(
            data,
            op,
            order,
            "cancel_order" if cancelled else "initiate_refund",
            at,
            params,
        )
        if cancelled:
            order.update(
                cancellation_approval_id=auth["approval_id"],
                cancellation_idempotency_key=auth["operation_id"],
            )
            if not total:
                continue
            lines = [
                {
                    "quantity": None,
                    "amount": str(total),
                    "reason_code": "order_cancellation",
                }
            ]
        status = (
            "failed"
            if i in (21, 54)
            else "initiated"
            if i in (19, 20)
            else "processing"
            if i in (16, 17, 18)
            else "completed"
        )
        for j, line in enumerate(lines):
            alias = f"R{i:02}" + ("B" if j else "")
            data.tables["refunds"][alias] = dict(
                refund_id=uid(alias),
                order_id=order["order_id"],
                order_item_id=None if cancelled else UUID(line["order_item_id"]),
                approval_id=auth["approval_id"],
                operation_id=auth["operation_id"],
                refund_type="order_cancellation" if cancelled else "item_return",
                quantity=line["quantity"],
                refund_amount=money(line["amount"]),
                refund_destination_type=destination,
                reason_code=line["reason_code"],
                idempotency_key=uid("row/" + alias),
                **lifecycle(status, at, i == 18),
            )
        if status == "completed":
            order.update(
                payment_status="refunded"
                if total == order["amount_paid"]
                else "partially_refunded",
                updated_at=at + timedelta(hours=4),
            )


# Order, line, SKU, type index, quantity, outcome.
REMEDIES = [
    (7, 1, "Mug1", 0, 1, "completed"),
    (12, 1, "Lamp1", 0, 2, "processing"),
    (13, 1, "Novel1", 0, 1, "completed"),
    (16, 2, "Shirt1", 0, 1, "processing"),
    (22, 1, "Shirt3", 1, 1, "completed"),
    (23, 1, "Denim2", 2, 1, "completed"),
    (24, 1, "Denim4", 3, 1, "completed"),
    (25, 1, "Cable1", 0, 1, "failed"),
    (26, 1, "Denim3", 1, 1, "initiated"),
    (27, 1, "Shirt2", 2, 1, "initiated"),
]


def replacements(data: Dataset) -> None:
    for i, j, sku, index, qty, status in REMEDIES:
        key = f"O{i:02}"
        alias = f"X{i:02}"
        order = data.tables["orders"][key]
        item = data.tables["order_items"][f"{key}.{j}"]
        target = data.tables["product_variants"][sku]
        at = (
            AS_OF - timedelta(minutes=45 + i)
            if status == "initiated"
            else order["delivered_at"] + timedelta(hours=25)
        )
        reason = ("damaged", "size_issue", "colour_preference", "size_issue")[index]
        params = {
            "order_item_id": str(item["order_item_id"]),
            "replacement_variant_id": str(target["variant_id"]),
            "quantity": qty,
            "replacement_type": TYPES[index],
            "reason_code": reason,
            "unit_net_amount": str(net(item)),
        }
        # Target offers observed at initiation, independent of later catalogue edits.
        offer = money(
            {
                "Mug1": 199,
                "Lamp1": 1000,
                "Novel1": 399,
                "Shirt1": 1200,
                "Shirt2": 800,
                "Shirt3": 800,
                "Denim2": 1499,
                "Denim3": 1499,
                "Denim4": 1499,
                "Cable1": 399,
            }[sku]
        )
        if index:
            params["target_price"] = str(offer)
        auth = approval(data, alias, order, "initiate_replacement", at, params)
        data.history[alias] = {"active": True, "price": offer, "sku": sku}
        row = dict(
            replacement_id=uid(alias),
            order_item_id=item["order_item_id"],
            replacement_variant_id=target["variant_id"],
            approval_id=auth["approval_id"],
            quantity=qty,
            replacement_type=TYPES[index],
            reason_code=reason,
            idempotency_key=auth["operation_id"],
            **lifecycle(status, at, i == 12),
        )
        data.tables["replacements"][alias] = row
        if status != "failed":
            target["stock_quantity"] -= qty
        target["updated_at"] = max(
            target["updated_at"], row["updated_at"] if status == "failed" else at
        )


# Primary reason, optional order and item, verified fictional request.
TICKETS = {
    1: (33, None, "I do not recognise this card payment and the parcel is late."),
    2: (None, None, "My account email changed without my consent."),
    3: (54, None, "The cancellation reimbursement failed. Please investigate."),
    4: (25, 1, "The replacement shipment failed. Please review fulfilment."),
    5: (3, 1, "The bath bar arrived damaged. Please review the exclusion."),
    7: (13, 1, "My replacement book also arrived with torn pages."),
    8: (32, None, "The parcel is more than two days overdue."),
    9: (28, 1, "No replacement kettle is available for my defective unit."),
    10: (1, 1, "Please review my replacement request after the ten-day window."),
    11: (31, None, "My packaging complaint is still unresolved."),
    12: (None, None, "Please explain the clothing exchange terms in more detail."),
    13: (None, None, "Please connect me to a human adviser."),
}


def tickets(data: Dataset) -> None:
    for n, (i, j, text) in TICKETS.items():
        key = f"T{n:02}"
        order = (
            data.tables["orders"][f"O{i:02}"] if i else {"customer_id": uid(f"C{n:02}")}
        )
        item_id = uid(f"O{i:02}.{j}") if j else None
        at = AS_OF - timedelta(hours=12 + n)
        params = {"reason_code": f"PR{n:02}", "description": text}
        if i:
            params["order_id"] = str(order["order_id"])
        if j:
            params["order_item_id"] = str(item_id)
        auth = (
            approval(data, key, order, "create_support_ticket", at, params)
            if n in (3, 4, 5, 8, 9)
            else None
        )
        status = (
            "open"
            if n in (1, 2, 7, 9)
            else "in_progress"
            if n in (3, 4, 8)
            else "resolved"
            if n in (5, 10, 11)
            else "closed"
        )
        end = at + timedelta(hours=6)
        data.tables["support_tickets"][key] = {
            "ticket_id": uid(key),
            "customer_id": order["customer_id"],
            "order_id": order.get("order_id"),
            "order_item_id": item_id,
            "approval_id": auth["approval_id"] if auth else None,
            "authorization_source": "confirmed_approval"
            if auth
            else "explicit_request",
            "reason_code": params["reason_code"],
            "description": text,
            "priority": "urgent"
            if n <= 2
            else "high"
            if n <= 7
            else "medium"
            if n <= 11
            else "low",
            "status": status,
            "idempotency_key": uid("op/" + key),
            "created_at": at,
            "updated_at": end,
            "resolved_at": end if status in ("closed", "resolved") else None,
        }
