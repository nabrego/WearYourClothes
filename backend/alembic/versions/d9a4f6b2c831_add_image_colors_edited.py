from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d9a4f6b2c831"
down_revision: str | Sequence[str] | None = "c3d8e5a7f219"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "images",
        sa.Column(
            "colors_edited",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("images", "colors_edited")
