"""Declarative base for every ORM model.

The naming convention gives constraints and indexes predictable names
(`<table>_<columns>_idx`, `_uq`, `_fk`, `<table>_<name>_ck`; docs/DATABASE.md §1), so Alembic
migrations can refer to them reliably.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "uq": "%(table_name)s_%(column_0_N_name)s_uq",
    "ck": "%(table_name)s_%(constraint_name)s_ck",
    "fk": "%(table_name)s_%(column_0_N_name)s_fk",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
