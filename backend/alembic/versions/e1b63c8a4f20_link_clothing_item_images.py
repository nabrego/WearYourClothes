"""Link clothing items to owned image records.

Revision ID: e1b63c8a4f20
Revises: d9f20a7c6e81
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e1b63c8a4f20"
down_revision: str | Sequence[str] | None = "d9f20a7c6e81"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("clothing_items", sa.Column("image_id", sa.UUID(), nullable=True))
    op.execute(
        "UPDATE clothing_items SET image_id = images.id FROM images "
        "WHERE clothing_items.image_key = images.object_key "
        "AND clothing_items.user_id = images.user_id"
    )
    op.create_foreign_key(
        "fk_clothing_items_image_id",
        "clothing_items",
        "images",
        ["image_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_clothing_items_image_id", "clothing_items", ["image_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_clothing_items_image_id", "clothing_items", type_="unique")
    op.drop_constraint(
        "fk_clothing_items_image_id", "clothing_items", type_="foreignkey"
    )
    op.drop_column("clothing_items", "image_id")
