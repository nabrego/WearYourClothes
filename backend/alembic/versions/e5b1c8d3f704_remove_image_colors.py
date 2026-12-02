from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e5b1c8d3f704"
down_revision: str | Sequence[str] | None = "d9a4f6b2c831"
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
    op.drop_index("ix_image_colors_family", table_name="image_colors")
    op.drop_table("image_colors")
    with op.batch_alter_table("images") as batch:
        batch.drop_column("colors_edited")
        batch.drop_column("color_status")


def downgrade() -> None:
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
    op.add_column(
        "images",
        sa.Column(
            "colors_edited",
            sa.Boolean(),
            server_default=sa.false(),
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
