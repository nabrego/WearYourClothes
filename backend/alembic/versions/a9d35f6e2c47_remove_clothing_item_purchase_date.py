"""Remove the unused clothing item purchase date.

Revision ID: a9d35f6e2c47
Revises: f4a91c2e7b18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9d35f6e2c47"
down_revision: str | Sequence[str] | None = "f4a91c2e7b18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("clothing_items", "purchase_date")


def downgrade() -> None:
    # Recreate the column; removed purchase dates cannot be recovered.
    op.add_column("clothing_items", sa.Column("purchase_date", sa.Date(), nullable=True))
