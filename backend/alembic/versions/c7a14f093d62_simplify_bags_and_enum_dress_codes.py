"""Simplify bags and use structured event dress codes.

Revision ID: c7a14f093d62
Revises: b8e92d4a610f
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c7a14f093d62"
down_revision: str | Sequence[str] | None = "b8e92d4a610f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DRESS_CODES = (
    "CASUAL",
    "SMART_CASUAL",
    "BUSINESS_CASUAL",
    "BUSINESS_FORMAL",
    "COCKTAIL",
    "FORMAL",
    "BLACK_TIE",
    "WHITE_TIE",
    "OTHER",
)
dress_code = postgresql.ENUM(*DRESS_CODES, name="dresscode", create_type=False)


def upgrade() -> None:
    for constraint in (
        "ck_trip_bags_capacity_positive",
        "ck_trip_bags_max_weight_positive",
        "ck_trip_bags_empty_weight_nonnegative",
        "ck_trip_bags_empty_weight_within_limit",
    ):
        op.drop_constraint(constraint, "trip_bags", type_="check")
    for column in ("name", "capacity_liters", "max_weight_kg", "empty_weight_kg"):
        op.drop_column("trip_bags", column)

    dress_code.create(op.get_bind(), checkfirst=True)
    # Preserve original wording, including unsupported dress codes, before conversion.
    op.execute(
        "UPDATE trip_events SET notes = concat_ws(E'\\n', NULLIF(notes, ''), "
        "'Original dress code: ' || dress_code) WHERE dress_code IS NOT NULL"
    )
    normalized = "upper(replace(replace(trim(dress_code), '-', '_'), ' ', '_'))"
    allowed = ", ".join(f"'{value}'" for value in DRESS_CODES)
    op.alter_column(
        "trip_events",
        "dress_code",
        existing_type=sa.String(100),
        type_=dress_code,
        existing_nullable=True,
        postgresql_using=(
            f"(CASE WHEN dress_code IS NULL THEN NULL "
            f"WHEN {normalized} IN ({allowed}) THEN {normalized} "
            "ELSE 'OTHER' END)::dresscode"
        ),
    )


def downgrade() -> None:
    op.alter_column(
        "trip_events",
        "dress_code",
        existing_type=dress_code,
        type_=sa.String(100),
        existing_nullable=True,
        postgresql_using="lower(dress_code::text)",
    )
    dress_code.drop(op.get_bind(), checkfirst=True)
    # Removed measurements and names cannot be recovered by a schema downgrade.
    op.add_column(
        "trip_bags",
        sa.Column("name", sa.String(100), nullable=False, server_default="Bag"),
    )
    op.alter_column("trip_bags", "name", server_default=None)
    for column in ("capacity_liters", "max_weight_kg", "empty_weight_kg"):
        op.add_column("trip_bags", sa.Column(column, sa.Numeric(7, 2), nullable=True))
    for name, expression in (
        ("ck_trip_bags_capacity_positive", "capacity_liters > 0"),
        ("ck_trip_bags_max_weight_positive", "max_weight_kg > 0"),
        ("ck_trip_bags_empty_weight_nonnegative", "empty_weight_kg >= 0"),
        ("ck_trip_bags_empty_weight_within_limit", "empty_weight_kg <= max_weight_kg"),
    ):
        op.create_check_constraint(name, "trip_bags", expression)
