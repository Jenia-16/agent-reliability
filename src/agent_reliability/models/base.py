"""Shared PostgreSQL column types and explicitly named constraint helpers."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, ClassVar
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {str: Text()}
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )


Key = Annotated[
    UUID, mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
]
Instant = Annotated[datetime, mapped_column(DateTime(timezone=True))]
Now = Annotated[
    datetime,
    mapped_column(DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")),
]
Money = Annotated[Decimal, mapped_column(Numeric(12, 2))]
Document = Annotated[dict[str, Any], mapped_column(JSONB(none_as_null=True))]


def check(name: str, expression: str) -> CheckConstraint:
    return CheckConstraint(expression, name=name)


def choices(column: str, values: str) -> CheckConstraint:
    """Use only static schema literals."""
    options = ", ".join(repr(value) for value in values.split())
    return check(column, f"{column} IN ({options})")


def labels(*columns: str) -> CheckConstraint:
    return check(
        "labels",
        " AND ".join(f"{col} ~ '^[^[:space:]](.*[^[:space:]])?$'" for col in columns),
    )


def amounts(*columns: str) -> CheckConstraint:
    return check(
        "amounts",
        " AND ".join(
            f"({col} >= 0 AND {col} < 'Infinity'::numeric)" for col in columns
        ),
    )


def objects(*columns: str) -> CheckConstraint:
    return check(
        "objects", " AND ".join(f"jsonb_typeof({col}) = 'object'" for col in columns)
    )


def unique(name: str, *columns: str) -> UniqueConstraint:
    return UniqueConstraint(*columns, name="uq_" + name)


def reference(
    name: str, columns: str, target: str, keys: str | None = None
) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        columns.split(),
        [f"{target}.{key}" for key in (keys or columns).split()],
        name="fk_" + name,
        ondelete="RESTRICT",
    )
