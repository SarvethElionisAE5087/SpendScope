"""receipts and UPI payment screenshots

Table from docs/DATABASE.md §4.12 (T-508). Images live in the FileStore; a row is linked to
at most one transaction through a composite same-owner foreign key. The same file uploaded
twice by one user is one receipt (unique `user_id, sha256`). Images only (JPEG, PNG) for now.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "receipts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=True),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=50), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("kind", sa.String(length=15), server_default="receipt", nullable=False),
        sa.Column("status", sa.String(length=12), server_default="pending", nullable=False),
        sa.Column("ocr_provider", sa.String(length=30), nullable=True),
        sa.Column("ocr_raw_text", sa.Text(), nullable=True),
        sa.Column("extracted", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("failure_reason", sa.String(length=200), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("upi_reference", sa.String(length=35), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png')", name=op.f("receipts_content_type_ck")
        ),
        sa.CheckConstraint("kind IN ('receipt', 'upi_screenshot')", name=op.f("receipts_kind_ck")),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'processed', 'failed', 'confirmed')",
            name=op.f("receipts_status_ck"),
        ),
        sa.CheckConstraint("file_size_bytes > 0", name=op.f("receipts_file_size_bytes_ck")),
        # Same-owner reference (docs/DATABASE.md §3).
        sa.ForeignKeyConstraint(
            ["user_id", "transaction_id"],
            ["transactions.user_id", "transactions.id"],
            name=op.f("receipts_user_id_transaction_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("receipts_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("receipts_pkey")),
        sa.UniqueConstraint("transaction_id", name=op.f("receipts_transaction_id_uq")),
        sa.UniqueConstraint("user_id", "sha256", name=op.f("receipts_user_id_sha256_uq")),
    )
    op.create_index("receipts_user_id_created_at_idx", "receipts", ["user_id", "created_at"])
    op.create_index(
        "receipts_user_id_upi_reference_idx",
        "receipts",
        ["user_id", "upi_reference"],
        postgresql_where=sa.text("upi_reference IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("receipts_user_id_upi_reference_idx", table_name="receipts")
    op.drop_index("receipts_user_id_created_at_idx", table_name="receipts")
    op.drop_table("receipts")
