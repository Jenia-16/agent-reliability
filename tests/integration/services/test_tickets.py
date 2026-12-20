from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update

from agent_reliability.models import OrderItem, SupportTicket
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import BusinessError, CustomerContext, FixedClock
from agent_reliability.services.tickets import Referral, Report, TicketService, priority

pytestmark = pytest.mark.integration


def test_priority_evidence(service_sessions, db):
    service = TicketService(service_sessions, FixedClock(AS_OF))

    def reason(customer, order=None, item=None, **kwargs):
        ctx = CustomerContext(uid(f"C{customer:02}"))
        ref = Referral(
            "Please investigate",
            f"SS-26-{10000 + order}" if order else None,
            uid(f"O{order:02}.{item}") if item else None,
            **kwargs,
        )
        return service.recommend(ctx, ref)

    assert reason(3, 33, reports=(Report.ACCOUNT, Report.PAYMENT)) == "PR01"
    assert reason(2, reports=(Report.ACCOUNT,)) == "PR02"
    assert reason(10, 54) == "PR03"
    assert reason(25, 25, 1) == "PR04"
    assert reason(3, 3, 1, reports=(Report.DAMAGE,)) == "PR05"
    assert reason(13, 13, 1, reports=(Report.REPLACED_GOODS,)) == "PR07"
    assert reason(2, 32) == "PR08"
    assert reason(4, 34) == "PR13"
    assert reason(11, 55) == "PR13"
    assert reason(28, 28, 1, remedy="replacement", reason="defective") == "PR09"
    assert reason(1, 1, 1, remedy="replacement", reason="damaged") == "PR10"
    assert reason(1, reports=(Report.UNRESOLVED,)) == "PR11"
    assert reason(1, reports=(Report.POLICY,)) == "PR12"
    assert reason(1) == "PR13"
    db.execute(
        update(OrderItem)
        .where(OrderItem.order_item_id == uid("O04.1"))
        .values(return_policy_snapshot=None)
    )
    assert reason(4, 4, 1, remedy="return", reason="damaged") == "PR06"
    assert db.scalar(select(func.count()).select_from(SupportTicket)) == 12
    assert [priority(f"PR{i:02}") for i in range(1, 14)] == ["urgent"] * 2 + [
        "high"
    ] * 5 + ["medium"] * 4 + ["low"] * 2


def test_ticket_paths(service_sessions):
    service = TicketService(service_sessions, FixedClock(AS_OF))
    ctx = CustomerContext(uid("C02"))
    ref = Referral("Please help", "SS-26-10032")
    op = uuid4()
    with pytest.raises(BusinessError):
        service.create_support_ticket(ctx, ref, True)
    direct = service.explicit_help(ctx, op, ref)
    t = service.create_support_ticket(ctx, ref, direct)
    assert service.get_support_ticket(ctx, t.ticket_id) == t
    assert t.priority == "medium"
    assert service.create_support_ticket(ctx, ref, direct) == t
    with pytest.raises(BusinessError):
        service.create_support_ticket(ctx, replace(ref, description="Changed"), direct)
    with pytest.raises(BusinessError):
        service.get_support_ticket(CustomerContext(uid("C01")), t.ticket_id)
    with pytest.raises(BusinessError):
        service.request_ticket(ctx, op, ref)
    confirmed = service.request_ticket(ctx, uuid4(), ref)
    with pytest.raises(BusinessError):
        service.explicit_help(ctx, confirmed.operation_id, ref)
    with pytest.raises(BusinessError):
        service.create_support_ticket(ctx, ref, confirmed)
    granted = service.grant_approval(ctx, confirmed)
    another = service.create_support_ticket(ctx, ref, granted)
    assert service.create_support_ticket(ctx, ref, granted) == another
    with pytest.raises(BusinessError):
        service.recommend(ctx, replace(ref, item_id=uid("O02.1")))
