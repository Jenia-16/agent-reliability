"""Only trusted application code may translate a verified session into context."""

from dataclasses import dataclass, field
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CustomerContext:
    """Authenticated subject supplied by the backend, never a tool argument."""

    customer_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.customer_id, UUID):
            raise TypeError("Expected a customer UUID")
