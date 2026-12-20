"""Failures, stored bindings, replay compatibility and actual advisory lock contention."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event, select, text, update
from sqlalchemy.exc import OperationalError

from agent_reliability.migration_target import isolated_connection
from agent_reliability.models import (
    Customer,
    ProductVariant,
    Refund,
    Replacement,
    SupportTicket,
)
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import (
    BusinessError,
    CancellationService,
    CustomerContext,
    FixedClock,
    ProcessingService,
    Referral,
    RefundService,
    ReplacementService,
    Selection,
    TicketService,
)

pytestmark = pytest.mark.integration
CLOCK = FixedClock(AS_OF)


def test_existing_operations_and_recovery(service_sessions, db):
    refunds = RefundService(service_sessions, CLOCK)
    ctx = CustomerContext(uid("C11"))
    group = refunds.get_approval(ctx, uid("op/return/O11"))
    assert len(refunds.initiate_refund(ctx, group)) == 2
    with pytest.raises(BusinessError):
        refunds.initiate_refund(ctx, replace(group, operation_id=uuid4()))
    for num in (52, 54, 55):
        customer = CustomerContext(uid(f"C{(num - 31) % 14 + 1:02}"))
        service = CancellationService(service_sessions, CLOCK)
        a = service.get_approval(customer, uid(f"op/cancel/O{num}"))
        assert (
            service.cancel_order(customer, a).order_reference == f"SS-26-{10000 + num}"
        )
    replacements = ReplacementService(service_sessions, CLOCK)
    owner = CustomerContext(uid("C25"))
    a = replacements.get_approval(owner, uid("op/X25"))
    assert replacements.initiate_replacement(owner, a).status == "failed"
    db.execute(
        update(Customer)
        .where(Customer.customer_id == owner.customer_id)
        .values(is_active=False)
    )
    with pytest.raises(BusinessError, match="NOT_FOUND_OR_UNAUTHORIZED"):
        replacements.initiate_replacement(owner, a)


def test_binding_reassignment(service_sessions):
    service = CancellationService(service_sessions, CLOCK)
    ctx = CustomerContext(uid("C11"))
    other = service.request_cancellation(ctx, uuid4(), "SS-26-10041")
    for pair in [(None, None), (other.approval_id, other.operation_id)]:
        with (
            pytest.raises(BusinessError, match="CONFLICT"),
            service._work(ctx, uid("op/cancel/O55")) as w,
        ):
            order = w.purchase("SS-26-10055").order
            order.cancellation_approval_id, order.cancellation_idempotency_key = pair
    for model, key, column in [
        (Refund, "R11", "idempotency_key"),
        (Refund, "R11", "operation_id"),
        (Replacement, "X12", "approval_id"),
        (SupportTicket, "T01", "description"),
    ]:
        with pytest.raises(BusinessError, match="CONFLICT"), service._work(ctx) as w:
            obj = w.session.get(model, uid(key))
            setattr(obj, column, "new" if column == "description" else uuid4())
    with pytest.raises(BusinessError, match="CONFLICT"), service._work(ctx) as w:
        refund = w.session.get(Refund, uid("R11"))
        refund.approval_id = other.approval_id
        refund.operation_id = other.operation_id


def test_abort_after_flush_and_no_replay_writes(service_sessions, db):
    service = RefundService(service_sessions, CLOCK)
    ctx = CustomerContext(uid("C09"))
    lines = tuple(Selection(uid(f"O09.{i}"), 1, "damaged") for i in (1, 2))
    a = service.grant_approval(
        ctx, service.request_refund(ctx, uuid4(), "SS-26-10009", lines)
    )

    def fail(session, flush_context):
        raise OSError("after flush")

    event.listen(service_sessions, "after_flush", fail)
    try:
        with pytest.raises(BusinessError, match="SERVICE_UNAVAILABLE"):
            service.initiate_refund(ctx, a)
    finally:
        event.remove(service_sessions, "after_flush", fail)
    assert (
        db.scalar(select(Refund).where(Refund.operation_id == a.operation_id)) is None
    )
    assert service.get_approval(ctx, a.operation_id) == a
    group = service.initiate_refund(ctx, a)
    event.listen(service_sessions, "after_flush", fail)
    try:
        assert (
            RefundService(
                service_sessions, FixedClock(AS_OF + timedelta(days=60))
            ).initiate_refund(ctx, a)
            == group
        )
    finally:
        event.remove(service_sessions, "after_flush", fail)


def test_failed_stock_flush_and_completion(service_sessions, db):
    service = ReplacementService(service_sessions, CLOCK)
    owner = CustomerContext(uid("C08"))
    a = service.grant_approval(
        owner,
        service.request_replacement(
            owner, uuid4(), Selection(uid("O08.1"), 1, "damaged"), uid("Tee1")
        ),
    )

    def fail(session, flush_context):
        raise OSError("injected")

    stock = select(ProductVariant.stock_quantity).where(
        ProductVariant.variant_id == uid("Tee1")
    )
    event.listen(service_sessions, "after_flush", fail)
    try:
        with pytest.raises(BusinessError):
            service.initiate_replacement(owner, a)
    finally:
        event.remove(service_sessions, "after_flush", fail)
    assert db.scalar(stock) == 1 and service.get_approval(owner, a.operation_id) == a
    result = service.initiate_replacement(owner, a)
    process = ProcessingService(service_sessions, CLOCK)
    for state in ("start", "complete", "complete"):
        process.advance_replacement(owner, result.replacement_id, state)
    assert db.scalar(stock) == 0
    with pytest.raises(BusinessError):
        process.advance_replacement(owner, result.replacement_id, "confirmed_failure")


def test_operation_contention(service_sessions):
    ctx = CustomerContext(uid("C02"))
    op = uuid4()
    service = TicketService(service_sessions, CLOCK)
    service.request_ticket(ctx, op, Referral("Human assistance"))
    with isolated_connection() as contender:
        with pytest.raises(OperationalError) as failure, contender.begin():
            contender.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            contender.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": int.from_bytes(op.bytes[:8], signed=True)},
            )
        assert failure.value.orig.sqlstate == "55P03"
