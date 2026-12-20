"""Catalogue and inventory identities."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base,
    Document,
    Key,
    Money,
    Now,
    amounts,
    check,
    labels,
    objects,
    reference,
    unique,
)


class Product(Base):
    __tablename__ = "products"
    product_id: Mapped[Key]
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None]
    return_policy_override: Mapped[Document | None]
    replacement_policy_override: Mapped[Document | None]
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    variants: Mapped[list[ProductVariant]] = relationship(
        back_populates="product", passive_deletes="all"
    )
    __table_args__ = (
        labels("name", "description"),
        objects("return_policy_override", "replacement_policy_override"),
        check(
            "category",
            "category IN ('Electronics','Clothing','Home and Kitchen','Books','Personal Care')",
        ),
        check("updated", "updated_at >= created_at"),
    )


class ProductVariant(Base):
    __tablename__ = "product_variants"
    variant_id: Mapped[Key]
    product_id: Mapped[UUID]
    sku: Mapped[str] = mapped_column(String(100))
    size: Mapped[str | None] = mapped_column(String(30))
    colour: Mapped[str | None] = mapped_column(String(50))
    current_price: Mapped[Money]
    stock_quantity: Mapped[int]
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[Now]
    updated_at: Mapped[Now]
    product: Mapped[Product] = relationship(back_populates="variants")
    __table_args__ = (
        reference("variants_product", "product_id", "products"),
        unique("variants_sku", "sku"),
        UniqueConstraint(
            "product_id",
            "size",
            "colour",
            name="uq_variants_attributes",
            postgresql_nulls_not_distinct=True,
        ),
        labels("sku", "size", "colour"),
        amounts("current_price"),
        check("stock", "stock_quantity >= 0"),
        check("updated", "updated_at >= created_at"),
    )
