from dataclasses import replace
from uuid import uuid4

import pytest

from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import BusinessError, CustomerContext, FixedClock
from agent_reliability.services.cancellation import CancellationService
from agent_reliability.services.processing import ProcessingService
from agent_reliability.services.refunds import RefundService, Selection

pytestmark = pytest.mark.integration


def test_group_and_settlement(service_sessions):
    service = RefundService(service_sessions, FixedClock(AS_OF))
    process = ProcessingService(service_sessions, FixedClock(AS_OF))
    ctx = CustomerContext(uid("C09"))
    ref = "SS-26-10009"
    op = uuid4()
    lines = tuple(Selection(uid("O09." + i), 1, "damaged") for i in ("2", "1"))
    assert all(
        i.decision.eligible
        for i in service.check_refund_eligibility(ctx, ref, "damaged")
    )
    with pytest.raises(BusinessError):
        service.request_refund(ctx, op, ref, (lines[0], lines[0]))
    a = service.grant_approval(ctx, service.request_refund(ctx, op, ref, lines))
    assert service.request_refund(ctx, op, ref, lines[::-1]) == a
    with pytest.raises(BusinessError, match="CONFLICT"):
        service.request_refund(ctx, op, ref, lines[:1])
    group = service.initiate_refund(ctx, a)
    assert len(group) == 2 and group == service.initiate_refund(ctx, a)
    with pytest.raises(BusinessError):
        service.initiate_refund(
            ctx, replace(a, parameters=a.parameters.replace("damaged", "defective"))
        )
    first, second = group
    assert service.get_refund_status(ctx, first.refund_id) == first
    with pytest.raises(BusinessError):
        service.get_refund_status(CustomerContext(uid("C08")), first.refund_id)
    assert (
        process.advance_refund(ctx, first.refund_id, "uncertain").review_code
        == "REVIEW_UNKNOWN"
    )
    assert not any(
        i.decision.eligible for i in service.check_refund_eligibility(ctx, ref, lines)
    )
    assert service.get_order(ctx, ref).payment_status == "paid"
    process.advance_refund(ctx, first.refund_id, "complete")
    assert service.get_order(ctx, ref).payment_status == "partially_refunded"
    process.advance_refund(ctx, second.refund_id, "confirmed_failure")
    assert [r.status for r in service.initiate_refund(ctx, a)] == [
        "completed",
        "failed",
    ]
    assert (
        sum(
            i.decision.eligible
            for i in service.check_refund_eligibility(ctx, ref, lines)
        )
        == 1
    )


def test_destination_and_cancellation_failure(service_sessions):
    clock = FixedClock(AS_OF)
    service = RefundService(service_sessions, clock)
    owner = CustomerContext(uid("C14"))
    assert (
        service.check_refund_eligibility(owner, "SS-26-10014", "damaged")[
            0
        ].decision.code
        == "DESTINATION_UNVERIFIED"
    )
    cancel = CancellationService(service_sessions, clock)
    owner = CustomerContext(uid("C11"))
    ref = "SS-26-10041"
    a = cancel.grant_approval(owner, cancel.request_cancellation(owner, uuid4(), ref))
    refund = cancel.cancel_order(owner, a).refund
    result = ProcessingService(service_sessions, clock).advance_refund(
        owner, refund.refund_id, "confirmed_failure"
    )
    assert result.review_code == "PR03"
    assert cancel.cancel_order(owner, a).refund == result
    assert cancel.get_order(owner, ref).summary.order_status == "cancelled"
    assert cancel.get_order(owner, ref).payment_status == "paid"
