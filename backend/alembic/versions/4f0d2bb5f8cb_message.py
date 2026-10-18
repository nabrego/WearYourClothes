"""sync current models

Revision ID: 4f0d2bb5f8cb
Revises: a7c4e2f91b30
Create Date: 2026-10-17 21:48:55.066397

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4f0d2bb5f8cb"
down_revision: str | Sequence[str] | None = "a7c4e2f91b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


clothing_type = postgresql.ENUM(
    "SHORT_SLEEVE_T_SHIRT",
    "LONG_SLEEVE_T_SHIRT",
    "BUTTON_UP_SHIRT",
    "POLO_SHIRT",
    "TANK_TOP",
    "SWEATER",
    "CARDIGAN",
    "BLOUSE",
    "JEANS",
    "TROUSERS",
    "CARGO_PANTS",
    "SHORTS",
    "SWEATPANTS",
    "SKIRT",
    "JACKET",
    "PUFFER_JACKET",
    "RAIN_JACKET",
    "COAT",
    "BLAZER",
    "HOODIE",
    "VEST",
    "DRESS",
    "COCKTAIL_DRESS",
    "SUNDRESS",
    "SWEATER_DRESS",
    "SANDALS",
    "SNEAKERS",
    "HEELS",
    "BOOTS",
    "LOAFERS",
    "OXFORD_SHOES",
    "HIKING_SHOES",
    "BELT",
    "HAT",
    "BASEBALL_CAP",
    "SUNHAT",
    "BEANIE",
    "SCARF",
    "GLOVES",
    "TIE",
    "BOW_TIE",
    "SUNGLASSES",
    "GLASSES",
    "WATCH",
    "BRACELET",
    "NECKLACE",
    "EARRINGS",
    "RING",
    name="clothingtype",
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    clothing_type.create(bind, checkfirst=True)
    op.execute("ALTER TYPE clothingcategory ADD VALUE IF NOT EXISTS 'DRESSES'")

    op.create_table(
        "login_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("csrf_token", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.add_column(
        "clothing_items",
        sa.Column("clothing_type", clothing_type, nullable=False),
    )
    op.alter_column(
        "clothing_items",
        "name",
        existing_type=sa.VARCHAR(length=100),
        nullable=False,
    )
    op.drop_column("clothing_items", "subcategory")
    op.add_column(
        "users",
        sa.Column("google_sub", sa.String(length=255), nullable=False),
    )
    op.add_column(
        "users",
        sa.Column("display_name", sa.String(length=255), nullable=False),
    )
    op.add_column(
        "users",
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False),
    )
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])
    op.drop_column("users", "username")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "users",
        sa.Column(
            "username",
            sa.VARCHAR(length=255),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    op.drop_column("users", "onboarding_completed")
    op.drop_column("users", "display_name")
    op.drop_column("users", "google_sub")
    op.add_column(
        "clothing_items",
        sa.Column(
            "subcategory",
            sa.VARCHAR(length=50),
            autoincrement=False,
            nullable=True,
        ),
    )
    op.alter_column(
        "clothing_items",
        "name",
        existing_type=sa.VARCHAR(length=100),
        nullable=True,
    )
    op.drop_column("clothing_items", "clothing_type")
    clothing_type.drop(op.get_bind(), checkfirst=True)
    op.drop_table("login_sessions")
