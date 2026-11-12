"""Split boots into casual, hiking, winter and rain boots

Existing BOOTS items become CASUAL_BOOTS by renaming the enum value in place.

Revision ID: f4a91c2e7b18
Revises: e8b37c1d5f92
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f4a91c2e7b18"
down_revision: str | Sequence[str] | None = "e8b37c1d5f92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_VALUES = ("HIKING_BOOTS", "WINTER_BOOTS", "RAIN_BOOTS")


def upgrade() -> None:
    op.execute("ALTER TYPE clothingtype RENAME VALUE 'BOOTS' TO 'CASUAL_BOOTS'")
    with op.get_context().autocommit_block():
        for value in NEW_VALUES:
            op.execute(f"ALTER TYPE clothingtype ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # Postgres cannot drop enum values, so the new labels remain but go unused.
    values = ", ".join(f"'{value}'" for value in NEW_VALUES)
    op.execute(
        "UPDATE clothing_items SET clothing_type = 'CASUAL_BOOTS' "
        f"WHERE clothing_type IN ({values})"
    )
    op.execute("ALTER TYPE clothingtype RENAME VALUE 'CASUAL_BOOTS' TO 'BOOTS'")
