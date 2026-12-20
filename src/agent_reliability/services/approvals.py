"""Trusted backend only. Authorization is never a customer tool parameter."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from ..models import ActionApproval
from .clock import as_utc
from .context import CustomerContext
from .errors import ErrorCode
from .operations import Operations, Work, identifier, owned, require


@dataclass(frozen=True, slots=True)
class Approval:
    approval_id: UUID
    operation_id: UUID
    customer_id: UUID
    action: str
    parameters: str
    status: str
    expires_at: datetime


def canonical(data: dict) -> str:
    """Only service-built documents. JSON distinguishes booleans from numbers."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def view(row: ActionApproval) -> Approval:
    return Approval(
        row.approval_id,
        row.operation_id,
        row.customer_id,
        row.action_type,
        canonical(row.action_parameters),
        row.status,
        as_utc(row.expires_at),
    )


def request(
    work: Work, operation: UUID, action: str, data: dict, now: datetime
) -> Approval:
    """Internal only. Each action builds its own validated exact parameters."""
    identifier(operation)
    params = {"schema_version": 1, **data}
    if work.approval:
        row = work.approval
        require(
            row.operation_id == operation
            and row.action_type == action
            and canonical(row.action_parameters) == canonical(params),
            ErrorCode.CONFLICT,
        )
        return view(row)
    require(work.ticket is None, ErrorCode.CONFLICT)
    row = ActionApproval(
        approval_id=uuid4(),
        operation_id=operation,
        customer_id=work.customer.customer_id,
        action_type=action,
        action_parameters=params,
        status="pending",
        created_at=now,
        expires_at=now + timedelta(minutes=30),
    )
    work.session.add(row)
    return view(row)


def match(work: Work, approval: Approval, action: str) -> ActionApproval:
    require(isinstance(approval, Approval))
    row = owned(work.approval)
    require(
        row.customer_id == approval.customer_id
        and row.approval_id == approval.approval_id
        and row.operation_id == approval.operation_id
        and row.action_type == approval.action == action
        and canonical(row.action_parameters) == approval.parameters,
        ErrorCode.CONFLICT,
    )
    return row


def consume(row: ActionApproval, now: datetime) -> None:
    """Call only within the transaction creating the authorized effect."""
    require(now < row.expires_at, ErrorCode.APPROVAL_EXPIRED)
    require(
        row.status == "approved"
        and row.approved_at is not None
        and row.approved_at <= now,
        ErrorCode.APPROVAL_REQUIRED,
    )
    row.status = "consumed"
    row.consumed_at = now


class ApprovalService(Operations):
    def get_approval(self, context: CustomerContext, operation: UUID) -> Approval:
        """Recover the immutable request after an acknowledgement failure."""
        with self._work(context, identifier(operation)) as w:
            row = owned(w.approval)
            self._target(w, row)
            return view(row)

    @staticmethod
    def _target(w: Work, row: ActionApproval) -> None:
        data = row.action_parameters
        if "order_id" in data:
            purchase = w.purchase(UUID(data["order_id"]))
            if "order_item_id" in data:
                owned(purchase.items.get(UUID(data["order_item_id"])))
            for line in data.get("items", []):
                owned(purchase.items.get(UUID(line["order_item_id"])))
        elif "order_item_id" in data:
            w.purchase(UUID(data["order_item_id"]), item=True)
        else:
            require(row.action_type == "create_support_ticket", ErrorCode.INCONSISTENT)

    def _decision(
        self, context: CustomerContext, approval: Approval, decision: str
    ) -> Approval:
        require(isinstance(approval, Approval))
        with self._work(context, identifier(approval.operation_id)) as w:
            row = match(w, approval, approval.action)
            self._target(w, row)
            now = as_utc(self._clock.now())
            require(now >= row.created_at, ErrorCode.INCONSISTENT)
            if row.status in ("approved", "pending") and now >= row.expires_at:
                row.status = "expired"
            elif row.status != decision:
                require(
                    row.status == "pending" and decision in ("approved", "rejected"),
                    ErrorCode.APPROVAL_REQUIRED,
                )
                row.status = decision
                if decision == "approved":
                    row.approved_at = now
                    row.expires_at = now + timedelta(minutes=15)
            return view(row)

    def grant_approval(self, context: CustomerContext, approval: Approval) -> Approval:
        """Trusted confirmation of the exact proposal shown to this customer."""
        return self._decision(context, approval, "approved")

    def reject_approval(self, context: CustomerContext, approval: Approval) -> Approval:
        return self._decision(context, approval, "rejected")

    def expire_approval(self, context: CustomerContext, approval: Approval) -> Approval:
        return self._decision(context, approval, "expired")
