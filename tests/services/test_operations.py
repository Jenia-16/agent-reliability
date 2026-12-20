"""Pure authorization, canonicalization and workflow boundaries."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from agent_reliability.models import ActionApproval, Refund
from agent_reliability.services import BusinessError, Selection, search_policy
from agent_reliability.services.approvals import canonical, consume
from agent_reliability.services.processing import transition
from agent_reliability.services.tickets import priority

NOW = datetime(2026, 12, 9, tzinfo=UTC)


def test_canonical_json():
    assert canonical({"x": 1, "b": 2}) == canonical({"b": 2, "x": 1})
    assert canonical({"quantity": 1}) != canonical({"quantity": True})
    assert canonical({"items": [1, 2]}) != canonical({"items": [2, 1]})


@pytest.mark.parametrize("quantity", [True, 0, -1, 1.1, "2"])
def test_invalid_quantity(quantity):
    with pytest.raises(BusinessError):
        Selection(uuid4(), quantity, "damaged")


@pytest.mark.parametrize("status", ["pending", "expired", "consumed", "rejected"])
def test_cannot_consume(status):
    row = ActionApproval(status=status, expires_at=NOW + timedelta(minutes=1))
    with pytest.raises(BusinessError):
        consume(row, NOW)
    assert row.status == status


def test_deadline_and_single_use():
    row = ActionApproval(
        status="approved", approved_at=NOW, expires_at=NOW + timedelta(minutes=15)
    )
    with pytest.raises(BusinessError, match="APPROVAL_EXPIRED"):
        consume(row, row.expires_at)
    consume(row, NOW)
    with pytest.raises(BusinessError):
        consume(row, NOW)


def test_terminal_and_uncertain():
    row = Refund(status="initiated", updated_at=NOW)
    with pytest.raises(BusinessError):
        transition(row, "complete", NOW)
    assert transition(row, "uncertain", NOW)
    assert not transition(row, "start", NOW)
    assert row.failure_code == "REVIEW_UNKNOWN"
    assert transition(row, "confirmed_failure", NOW)
    assert not transition(row, "confirmed_failure", NOW)
    with pytest.raises(BusinessError):
        transition(row, "complete", NOW)


def test_general_guidance_and_priority():
    assert not search_policy("Books", "return").allowed
    assert search_policy("Books", "replacement").allowed
    with pytest.raises(BusinessError):
        search_policy("unknown", "return")
    with pytest.raises(BusinessError):
        priority("urgent")
