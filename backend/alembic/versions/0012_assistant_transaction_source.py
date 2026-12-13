"""Transactions saved from an AI assistant draft: source 'assistant'

A draft from the assistant's `propose_transaction` tool (F-47, T-522; M5B step 4) becomes a
transaction only when the user reviews and saves it; the transaction then has
`source = 'assistant'` (docs/DATABASE.md §4.8). The draft itself lives in the tool message
(§4.18), so no table changes.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-09

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_SOURCES = "source IN ('manual', 'receipt', 'recurring', 'import')"
_NEW_SOURCES = "source IN ('manual', 'receipt', 'recurring', 'import', 'assistant')"


def upgrade() -> None:
    op.drop_constraint(op.f("transactions_source_ck"), "transactions", type_="check")
    op.create_check_constraint(op.f("transactions_source_ck"), "transactions", _NEW_SOURCES)


def downgrade() -> None:
    # The transactions stay; they only lose the mark that they came from the assistant.
    op.execute("UPDATE transactions SET source = 'manual' WHERE source = 'assistant'")
    op.drop_constraint(op.f("transactions_source_ck"), "transactions", type_="check")
    op.create_check_constraint(op.f("transactions_source_ck"), "transactions", _OLD_SOURCES)
