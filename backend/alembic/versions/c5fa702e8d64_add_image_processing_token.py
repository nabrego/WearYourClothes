"""Track ownership of an image processing attempt.

Revision ID: c5fa702e8d64
Revises: b4e96f1d7c53
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c5fa702e8d64"
down_revision: str | Sequence[str] | None = "b4e96f1d7c53"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("images", sa.Column("processing_token", sa.UUID(), nullable=True))


def downgrade() -> None:
    op.drop_column("images", "processing_token")
