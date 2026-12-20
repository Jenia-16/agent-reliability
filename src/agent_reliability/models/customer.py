"""Customer identity and simulated verification state."""

from sqlalchemy import String, false, true
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Key, Now, check, choices, labels, unique


class Customer(Base):
    __tablename__ = "customers"
    customer_id: Mapped[Key]
    name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(255))
    membership_tier: Mapped[str] = mapped_column(String(20))
    refund_destination_verified: Mapped[bool] = mapped_column(server_default=false())
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    __table_args__ = (
        unique("customers_email", "email"),
        labels("name", "email"),
        check(
            "email",
            "email = lower(email) AND email ~ '^[^@[:space:]]+@[^@[:space:]]+$'",
        ),
        choices("membership_tier", "standard silver gold"),
        check("updated", "updated_at >= created_at"),
    )
