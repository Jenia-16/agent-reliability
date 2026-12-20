from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import BusinessError, CustomerContext, FixedClock
from agent_reliability.services.approvals import ApprovalService, request
from agent_reliability.services.errors import ErrorCode

pytestmark = pytest.mark.integration


def test_backend_decisions(service_sessions):
    def at(minutes):
        return ApprovalService(
            service_sessions, FixedClock(AS_OF + timedelta(minutes=minutes))
        )

    service = at(0)
    owner = CustomerContext(uid("C02"))

    def new():
        op = uuid4()
        with service._work(owner, op) as w:
            return request(
                w,
                op,
                "create_support_ticket",
                {"description": "Please help", "reason_code": "PR13"},
                AS_OF,
            )

    pending = new()
    assert at(30).grant_approval(owner, pending).status == "expired"
    rejected = new()
    assert service.reject_approval(owner, rejected).status == "rejected"
    with pytest.raises(BusinessError):
        service.grant_approval(owner, rejected)
    original = new()
    granted = at(20).grant_approval(owner, original)
    assert granted.expires_at == AS_OF + timedelta(minutes=35)
    assert at(21).grant_approval(owner, original) == granted
    assert at(35).expire_approval(owner, original).status == "expired"
    other = new()
    for altered in [
        replace(other, approval_id=original.approval_id),
        replace(other, parameters="{}"),
        replace(other, action="cancel_order"),
        replace(other, customer_id=uid("C01")),
    ]:
        with pytest.raises(BusinessError, match=ErrorCode.CONFLICT):
            service.grant_approval(owner, altered)
    with pytest.raises(BusinessError, match=ErrorCode.NOT_FOUND_OR_UNAUTHORIZED):
        service.grant_approval(CustomerContext(uid("C01")), other)
    assert service.get_approval(owner, other.operation_id) == other
    with (
        pytest.raises(BusinessError, match=ErrorCode.CONFLICT),
        service._work(owner, other.operation_id) as w,
    ):
        w.approval.operation_id = uuid4()
    with (
        pytest.raises(BusinessError, match=ErrorCode.CONFLICT),
        service._work(owner, other.operation_id) as w,
    ):
        w.approval.action_parameters = {"schema_version": True}
    assert service.get_approval(owner, other.operation_id) == other
