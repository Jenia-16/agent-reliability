from uuid import uuid4

import pytest
from sqlalchemy import select, update

from agent_reliability.models import ProductVariant
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.services import BusinessError, CustomerContext, FixedClock
from agent_reliability.services.processing import ProcessingService
from agent_reliability.services.refunds import RefundService, Selection
from agent_reliability.services.replacements import ReplacementService

pytestmark = pytest.mark.integration


def test_exchange_and_release(service_sessions, db):
    clock = FixedClock(AS_OF)
    service = ReplacementService(service_sessions, clock)
    process = ProcessingService(service_sessions, clock)
    ctx = CustomerContext(uid("C09"))
    line = Selection(uid("O09.1"), 1, "damaged")
    target = uid("Shirt3")
    stock = select(ProductVariant.stock_quantity).where(
        ProductVariant.variant_id == target
    )
    before = db.scalar(stock)
    assert [o.sku for o in service.list_replacement_options(ctx, line)] == [
        "SHIRT1",
        "SHIRT2",
        "SHIRT3",
        "SHIRT4",
    ]
    assert (
        service.check_replacement_eligibility(ctx, line, uid("Shirt6")).code
        == "PRICE_MISMATCH"
    )
    a = service.grant_approval(
        ctx, service.request_replacement(ctx, uuid4(), line, target)
    )
    result = service.initiate_replacement(ctx, a)
    assert db.scalar(stock) == before - 1
    assert service.initiate_replacement(ctx, a) == result
    assert (
        process.advance_replacement(ctx, result.replacement_id, "uncertain").review_code
        == "REVIEW_UNKNOWN"
    )
    assert db.scalar(stock) == before - 1
    assert not service.list_replacement_options(ctx, line)
    for _ in range(2):
        failed = process.advance_replacement(
            ctx, result.replacement_id, "confirmed_failure"
        )
        assert db.scalar(stock) == before and failed.review_code == "PR04"
    assert service.initiate_replacement(ctx, a) == failed
    assert service.list_replacement_options(ctx, line)
    with pytest.raises(BusinessError):
        process.advance_replacement(ctx, result.replacement_id, "complete")


def test_stale_stock_and_shared_units(service_sessions, db):
    clock = FixedClock(AS_OF)
    service = ReplacementService(service_sessions, clock)
    ctx = CustomerContext(uid("C08"))
    line = Selection(uid("O08.1"), 1, "damaged")
    a = service.grant_approval(
        ctx, service.request_replacement(ctx, uuid4(), line, uid("Tee1"))
    )
    db.execute(
        update(ProductVariant)
        .where(ProductVariant.variant_id == uid("Tee1"))
        .values(stock_quantity=0)
    )
    with pytest.raises(BusinessError):
        service.initiate_replacement(ctx, a)
    assert service.get_approval(ctx, a.operation_id).status == "approved"
    ctx = CustomerContext(uid("C07"))
    line = Selection(uid("O07.1"), 1, "damaged")
    refunds = RefundService(service_sessions, clock)
    r = refunds.grant_approval(
        ctx, refunds.request_refund(ctx, uuid4(), "SS-26-10007", (line,))
    )
    a = service.grant_approval(
        ctx, service.request_replacement(ctx, uuid4(), line, uid("Mug1"))
    )
    refunds.initiate_refund(ctx, r)
    with pytest.raises(BusinessError, match="INELIGIBLE"):
        service.initiate_replacement(ctx, a)
    assert service.get_approval(ctx, a.operation_id).status == "approved"
