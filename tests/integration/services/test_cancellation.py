from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event

from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import BusinessError, CustomerContext, FixedClock
from agent_reliability.services.cancellation import CancellationService

pytestmark = pytest.mark.integration


def test_cancellation(service_sessions, db):
    service = CancellationService(service_sessions, FixedClock(AS_OF))
    owner = CustomerContext(uid("C11"))
    op = uuid4()
    ref = "SS-26-10041"
    pending = service.request_cancellation(owner, op, ref)
    with pytest.raises(BusinessError, match="APPROVAL_REQUIRED"):
        service.cancel_order(owner, pending)
    a = service.grant_approval(owner, pending)
    with pytest.raises(BusinessError, match="APPROVAL_EXPIRED"):
        CancellationService(
            service_sessions, FixedClock(AS_OF + timedelta(minutes=15))
        ).cancel_order(owner, a)

    def interrupt(conn, cursor, statement, parameters, context, many):
        if context.isinsert and context.compiled.statement.table.name == "refunds":
            raise OSError("injected")

    event.listen(db, "before_cursor_execute", interrupt)
    try:
        with pytest.raises(BusinessError, match="SERVICE_UNAVAILABLE"):
            service.cancel_order(owner, a)
    finally:
        event.remove(db, "before_cursor_execute", interrupt)
    assert service.get_approval(owner, op).status == "approved"
    order = service.get_order(owner, ref)
    assert order.summary.order_status == "confirmed"
    result = service.cancel_order(owner, a)
    assert result.refund.amount == order.summary.total_amount
    assert result.refund.quantity is None
    assert service.cancel_order(owner, a) == result
    assert service.request_cancellation(owner, op, ref).status == "consumed"
    with pytest.raises(BusinessError):
        service.cancel_order(owner, replace(a, parameters="{}"))
    with pytest.raises(BusinessError):
        service.request_cancellation(owner, uuid4(), ref)
    with pytest.raises(BusinessError):
        service.cancel_order(CustomerContext(uid("C02")), a)
    with pytest.raises(BusinessError, match="INELIGIBLE"):
        service.request_cancellation(
            CustomerContext(uid("C02")), uuid4(), "SS-26-10032"
        )
    other = CustomerContext(uid("C03"))
    unpaid = service.grant_approval(
        other, service.request_cancellation(other, uuid4(), "SS-26-10047")
    )
    assert service.cancel_order(other, unpaid).refund is None
    assert service.cancel_order(other, unpaid).refund is None
