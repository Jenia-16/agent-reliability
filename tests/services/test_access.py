from datetime import datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from agent_reliability.services import (
    BusinessError,
    CustomerContext,
    ErrorCode,
    OrderService,
)


@pytest.mark.parametrize(
    "reference",
    [
        None,
        True,
        1,
        "",
        " ",
        " leading",
        "trailing ",
        "x" * 41,
        "a\x00b",
        "x\ny",
        "\ud800",
    ],
)
def test_reject_invalid_reference_before_query(reference: object) -> None:
    sessions = Mock()
    with pytest.raises(BusinessError) as caught:
        OrderService(sessions).get_order(CustomerContext(uuid4()), reference)
    assert caught.value.code == ErrorCode.INVALID_REQUEST
    sessions.begin.assert_not_called()


def test_context_requires_uuid_and_cannot_be_a_payload() -> None:
    with pytest.raises(TypeError):
        CustomerContext(str(uuid4()))
    sessions = Mock()
    with pytest.raises(BusinessError) as caught:
        OrderService(sessions).get_customer({"customer_id": uuid4()})
    assert caught.value.code.value == "NOT_FOUND_OR_UNAUTHORIZED"
    sessions.begin.assert_not_called()


def test_database_errors_are_sanitized() -> None:
    sessions = Mock()
    sessions.begin.side_effect = OperationalError(
        "private query", {}, Exception("private details")
    )
    with pytest.raises(BusinessError) as caught:
        OrderService(sessions).get_customer(CustomerContext(uuid4()))
    assert str(caught.value) == "SERVICE_UNAVAILABLE"
    assert caught.value.__suppress_context__


def test_reject_naive_injected_clock() -> None:
    clock = Mock()
    clock.now.return_value = datetime(2026, 1, 1)
    with pytest.raises(ValueError):
        OrderService(Mock(), clock).get_customer(CustomerContext(uuid4()))
