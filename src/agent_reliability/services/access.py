"""Common active-owner predicates and reference validation."""

from sqlalchemy import ColumnElement

from ..models import Customer
from .context import CustomerContext
from .errors import BusinessError, ErrorCode


def active_owner(context: CustomerContext) -> ColumnElement[bool]:
    """Require the backend context and verify active status in each query."""
    if not isinstance(context, CustomerContext):
        raise BusinessError(ErrorCode.NOT_FOUND_OR_UNAUTHORIZED)
    return (Customer.customer_id == context.customer_id) & Customer.is_active.is_(True)


def validate_reference(reference: str) -> None:
    """Reject malformed references without assuming a particular shop prefix."""
    if (
        not isinstance(reference, str)
        or not 1 <= len(reference) <= 40
        or reference.strip() != reference
        or not reference.isprintable()
    ):
        raise BusinessError(ErrorCode.INVALID_REQUEST)
