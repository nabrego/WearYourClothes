"""rename calendar entry date

Revision ID: a7c4e2f91b30
Revises: 39adfa479471
Create Date: 2026-10-17

"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c4e2f91b30"
down_revision: str | Sequence[str] | None = "39adfa479471"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "calendar_entries",
        "date",
        new_column_name="calendar_date",
    )


def downgrade() -> None:
    op.alter_column(
        "calendar_entries",
        "calendar_date",
        new_column_name="date",
    )
