"""Expense and income categories, owned by each user (docs/DATABASE.md §4.6).

Every user has their own copies, including the defaults created at registration (decision
D-04), so there are no shared rows to special-case and users can rename or archive freely.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

CATEGORY_KINDS = ("expense", "income")


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        # Target of same-owner foreign keys from other tables (docs/DATABASE.md §3).
        UniqueConstraint("user_id", "id"),
        # A sub-category's parent must belong to the same user. When parent_id is NULL the
        # check is skipped (MATCH SIMPLE).
        ForeignKeyConstraint(["user_id", "parent_id"], ["categories.user_id", "categories.id"]),
        CheckConstraint(
            "kind IN (" + ", ".join(f"'{kind}'" for kind in CATEGORY_KINDS) + ")", name="kind"
        ),
        # One spelling per colour: the API upper-cases input before storing it.
        CheckConstraint("color ~ '^#[0-9A-F]{6}$'", name="color"),
        CheckConstraint("parent_id <> id", name="not_own_parent"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    parent_id: Mapped[uuid.UUID | None]
    name: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(10))
    # A Material icon name such as "restaurant"; the app maps it to an icon.
    icon: Mapped[str | None] = mapped_column(String(40))
    # "#RRGGBB" in upper case.
    color: Mapped[str | None] = mapped_column(CHAR(7))
    # True for copies of the default set (D-04).
    is_default: Mapped[bool] = mapped_column(server_default=false())
    # Archived categories keep their history but are hidden from pickers.
    is_archived: Mapped[bool] = mapped_column(server_default=false())
    sort_order: Mapped[int] = mapped_column(server_default=text("0"))
    deleted_at: Mapped[datetime | None]


# Names are unique per user and kind, ignoring case, among categories that are not deleted.
Index(
    "categories_user_id_kind_name_uq",
    Category.user_id,
    Category.kind,
    func.lower(Category.name),
    unique=True,
    postgresql_where=Category.deleted_at.is_(None),
)
