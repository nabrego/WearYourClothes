from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c3d8e5a7f219"
down_revision: str | Sequence[str] | None = "b7e2c9d4a1f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLOR_FAMILIES = (
    "BLACK",
    "WHITE",
    "GRAY",
    "BEIGE",
    "BROWN",
    "NAVY",
    "BLUE",
    "TEAL",
    "GREEN",
    "OLIVE",
    "YELLOW",
    "ORANGE",
    "RED",
    "PINK",
    "PURPLE",
)


def upgrade() -> None:
    op.add_column(
        "images",
        sa.Column(
            "color_status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "COMPLETED",
                "FAILED",
                name="colorstatus",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="PENDING",
            nullable=False,
        ),
    )
    op.create_table(
        "image_colors",
        sa.Column("image_id", sa.UUID(), nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("hex", sa.String(7), nullable=False),
        sa.Column(
            "family",
            sa.Enum(
                *COLOR_FAMILIES,
                name="colorfamily",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("coverage", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "coverage >= 0 AND coverage <= 10000", name="ck_image_colors_coverage"
        ),
        sa.CheckConstraint("rank >= 0", name="ck_image_colors_rank"),
        sa.ForeignKeyConstraint(["image_id"], ["images.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("image_id", "rank"),
    )
    op.create_index("ix_image_colors_family", "image_colors", ["family"])


def downgrade() -> None:
    op.drop_index("ix_image_colors_family", table_name="image_colors")
    op.drop_table("image_colors")
    op.drop_column("images", "color_status")
