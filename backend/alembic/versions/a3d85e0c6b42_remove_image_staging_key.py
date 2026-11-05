"""Use one object key for image uploads and processing.

Revision ID: a3d85e0c6b42
Revises: f2c74d9b5a31
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a3d85e0c6b42"
down_revision: str | Sequence[str] | None = "f2c74d9b5a31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Retain the existing R2 location; changing a key here would not move its file.
    op.execute("UPDATE images SET object_key = staging_key WHERE object_key IS NULL")
    op.alter_column(
        "images", "object_key", existing_type=sa.String(512), nullable=False
    )
    op.drop_column("images", "staging_key")


def downgrade() -> None:
    op.add_column("images", sa.Column("staging_key", sa.String(512), nullable=True))
    op.execute("UPDATE images SET staging_key = object_key")
    op.alter_column(
        "images", "staging_key", existing_type=sa.String(512), nullable=False
    )
    op.create_unique_constraint("images_staging_key_key", "images", ["staging_key"])
    op.alter_column("images", "object_key", existing_type=sa.String(512), nullable=True)
