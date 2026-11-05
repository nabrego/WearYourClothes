"""Remove clothing item colors and the unused color palette.

Revision ID: b4e96f1d7c53
Revises: a3d85e0c6b42
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b4e96f1d7c53"
down_revision: str | Sequence[str] | None = "a3d85e0c6b42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("clothing_item_colors")
    op.drop_table("colors")


def downgrade() -> None:
    # Recreate the schema; removed color data cannot be recovered.
    op.create_table(
        "colors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("hex", sa.String(7), nullable=False, unique=True),
    )
    op.create_table(
        "clothing_item_colors",
        sa.Column("clothing_item_id", sa.Integer(), nullable=False),
        sa.Column("color_id", sa.Integer(), nullable=False),
        sa.Column("percent_coverage", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["clothing_item_id"], ["clothing_items.id"]),
        sa.ForeignKeyConstraint(["color_id"], ["colors.id"]),
        sa.PrimaryKeyConstraint("clothing_item_id", "color_id"),
    )
