"""Add trip packing recommendations

Revision ID: e8b37c1d5f92
Revises: d6ab813f9e75
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e8b37c1d5f92"
down_revision: str | Sequence[str] | None = "d6ab813f9e75"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trip_packing_recommendations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "trip_id",
            sa.Integer(),
            sa.ForeignKey("trips.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("missing_inputs", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_trip_packing_recommendations_trip_id",
        "trip_packing_recommendations",
        ["trip_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trip_packing_recommendations_trip_id",
        table_name="trip_packing_recommendations",
    )
    op.drop_table("trip_packing_recommendations")
