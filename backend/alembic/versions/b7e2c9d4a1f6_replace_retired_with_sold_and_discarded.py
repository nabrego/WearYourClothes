"""Replace the retired clothing status with sold and discarded

Existing RETIRED items become DISCARDED by renaming the enum value in place.

Revision ID: b7e2c9d4a1f6
Revises: a9d35f6e2c47
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7e2c9d4a1f6"
down_revision: str | Sequence[str] | None = "a9d35f6e2c47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE clothingstatus RENAME VALUE 'RETIRED' TO 'DISCARDED'")
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE clothingstatus ADD VALUE IF NOT EXISTS 'SOLD'")


def downgrade() -> None:
    # Postgres cannot drop enum values, so SOLD remains but goes unused.
    op.execute("UPDATE clothing_items SET status = 'DISCARDED' WHERE status = 'SOLD'")
    op.execute("ALTER TYPE clothingstatus RENAME VALUE 'DISCARDED' TO 'RETIRED'")
