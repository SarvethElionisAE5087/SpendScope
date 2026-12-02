"""categories: each user's expense and income categories

Table from docs/DATABASE.md §4.6, needed in M1 because registration copies the default set
to each new user (T-107, decision D-04). The defaults are application code
(app/services/category_service.py), not data in this migration, so a database with existing
users gets no categories for them.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("icon", sa.String(length=40), nullable=True),
        sa.Column("color", sa.CHAR(length=7), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint("color ~ '^#[0-9A-F]{6}$'", name=op.f("categories_color_ck")),
        sa.CheckConstraint("kind IN ('expense', 'income')", name=op.f("categories_kind_ck")),
        sa.CheckConstraint("parent_id <> id", name=op.f("categories_not_own_parent_ck")),
        # Same-owner rule (docs/DATABASE.md §3): a parent must belong to the same user.
        sa.ForeignKeyConstraint(
            ["user_id", "parent_id"],
            ["categories.user_id", "categories.id"],
            name=op.f("categories_user_id_parent_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("categories_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("categories_pkey")),
        sa.UniqueConstraint("user_id", "id", name=op.f("categories_user_id_id_uq")),
    )
    # Case-insensitive unique names per user and kind, ignoring deleted categories.
    op.create_index(
        "categories_user_id_kind_name_uq",
        "categories",
        ["user_id", "kind", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("categories_user_id_kind_name_uq", table_name="categories")
    op.drop_table("categories")
