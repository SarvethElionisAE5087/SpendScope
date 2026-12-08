"""users.adult_confirmed_at

When the user confirmed being 18 or older (T-407, DPDP Act 2023 §9). Existing accounts start
without it and confirm it together with the current terms.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-05

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("adult_confirmed_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("users", "adult_confirmed_at")
