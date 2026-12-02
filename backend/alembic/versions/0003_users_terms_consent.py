"""users terms consent: record which terms each user accepted, and when

Consent record for India's DPDP Act 2023 (docs/DATABASE.md §4.1). Both columns are NOT NULL
and there is deliberately no default or backfill: inventing consent for existing accounts
would be wrong. On a database that already has users, this migration fails, and the owner
must decide how to obtain or record their consent first.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("terms_version", sa.String(length=20), nullable=False))
    op.add_column(
        "users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "terms_version")
