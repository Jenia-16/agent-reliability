"""Backend-owned dependencies and immutable customer lookup results."""

from .approvals import Approval, ApprovalService
from .cancellation import CancellationService
from .clock import Clock, FixedClock, SystemClock
from .context import CustomerContext
from .contracts import (
    CustomerSummary,
    OrderDetails,
    OrderLine,
    OrderSummary,
    ReplacementStatus,
)
from .errors import BusinessError, ErrorCode
from .orders import OrderService
from .policies import Remedy, Terms, resolve_policy
from .processing import ProcessingService
from .refunds import RefundService, Selection
from .replacements import ReplacementService
from .tickets import Referral, Report, TicketService


def search_policy(category: str, remedy: Remedy) -> Terms:
    """Look up general category guidance without accessing customer records."""
    try:
        return resolve_policy(category, remedy)
    except (ValueError, TypeError):
        raise BusinessError(ErrorCode.INVALID_REQUEST) from None


__all__ = [
    "Approval",
    "ApprovalService",
    "BusinessError",
    "CancellationService",
    "Clock",
    "CustomerContext",
    "CustomerSummary",
    "ErrorCode",
    "FixedClock",
    "OrderDetails",
    "OrderLine",
    "OrderService",
    "OrderSummary",
    "ProcessingService",
    "Referral",
    "RefundService",
    "ReplacementService",
    "ReplacementStatus",
    "Report",
    "Selection",
    "SystemClock",
    "TicketService",
    "search_policy",
]
