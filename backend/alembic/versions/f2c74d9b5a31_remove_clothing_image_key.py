"""Use image_id as the sole clothing image reference.

Revision ID: f2c74d9b5a31
Revises: e1b63c8a4f20
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2c74d9b5a31"
down_revision: str | Sequence[str] | None = "e1b63c8a4f20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "clothing_items", "image_id", existing_type=sa.UUID(), nullable=False
    )
    op.drop_column("clothing_items", "image_key")


def downgrade() -> None:
    op.add_column(
        "clothing_items", sa.Column("image_key", sa.String(512), nullable=True)
    )
    op.execute(
        "UPDATE clothing_items SET image_key = images.object_key FROM images "
        "WHERE clothing_items.image_id = images.id"
    )
    op.alter_column(
        "clothing_items", "image_key", existing_type=sa.String(512), nullable=False
    )
    op.create_unique_constraint(
        "clothing_items_image_key_key", "clothing_items", ["image_key"]
    )
    op.alter_column(
        "clothing_items", "image_id", existing_type=sa.UUID(), nullable=True
    )
