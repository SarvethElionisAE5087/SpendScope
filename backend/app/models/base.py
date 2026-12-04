"""Declarative base and shared columns for every ORM model.

The naming convention gives constraints and indexes predictable names
(`<table>_<columns>_idx`, `_uq`, `_fk`, `<table>_<name>_ck`; docs/DATABASE.md §1), so Alembic
migrations can refer to them reliably.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import DateTime, MetaData, Numeric, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "uq": "%(table_name)s_%(column_0_N_name)s_uq",
    "ck": "%(table_name)s_%(constraint_name)s_ck",
    "fk": "%(table_name)s_%(column_0_N_name)s_fk",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # Every datetime column is TIMESTAMPTZ: moments are stored in UTC. Every Decimal column is
    # money, NUMERIC(19,4); never a float type (docs/DATABASE.md §1).
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        datetime: DateTime(timezone=True),
        Decimal: Numeric(19, 4),
    }


class TimestampMixin:
    """`created_at` and `updated_at`, which every table has. Listed last in the table."""

    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), sort_order=1000)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), sort_order=1001
    )
