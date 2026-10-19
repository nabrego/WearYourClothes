"""Add trips, individual bags, and planned events.

Revision ID: b8e92d4a610f
Revises: 4f0d2bb5f8cb
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b8e92d4a610f"
down_revision: str | Sequence[str] | None = "4f0d2bb5f8cb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

bag_type = postgresql.ENUM(
    "PERSONAL_ITEM",
    "CARRY_ON",
    "CHECKED",
    "OTHER",
    name="bagtype",
    create_type=False,
)
activity_type = postgresql.ENUM(
    "GENERAL",
    "WALKING",
    "HIKING",
    "SWIMMING",
    "WORKOUT",
    "BUSINESS",
    "FORMAL_EVENT",
    "OTHER",
    name="activitytype",
    create_type=False,
)
event_setting = postgresql.ENUM(
    "INDOOR",
    "OUTDOOR",
    "MIXED",
    "UNKNOWN",
    name="eventsetting",
    create_type=False,
)


def upgrade() -> None:
    for enum_type in (bag_type, activity_type, event_setting):
        enum_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "trips",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("destination_name", sa.String(255), nullable=False),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("arrival_date", sa.Date(), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("laundry_available", sa.Boolean(), nullable=True),
        sa.Column("laundry_interval_days", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "departure_date >= arrival_date", name="ck_trips_date_order"
        ),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_trips_latitude"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_trips_longitude"),
        sa.CheckConstraint(
            "laundry_interval_days IS NULL OR laundry_interval_days > 0",
            name="ck_trips_laundry_interval_positive",
        ),
        sa.CheckConstraint(
            "laundry_interval_days IS NULL OR laundry_available IS TRUE",
            name="ck_trips_laundry_requires_availability",
        ),
    )
    op.create_index("ix_trips_user_id", "trips", ["user_id"])
    op.create_table(
        "trip_bags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trip_id", sa.Integer(), sa.ForeignKey("trips.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("bag_type", bag_type, nullable=False),
        sa.Column("capacity_liters", sa.Numeric(7, 2), nullable=True),
        sa.Column("max_weight_kg", sa.Numeric(7, 2), nullable=True),
        sa.Column("empty_weight_kg", sa.Numeric(7, 2), nullable=True),
        sa.CheckConstraint(
            "capacity_liters > 0", name="ck_trip_bags_capacity_positive"
        ),
        sa.CheckConstraint(
            "max_weight_kg > 0", name="ck_trip_bags_max_weight_positive"
        ),
        sa.CheckConstraint(
            "empty_weight_kg >= 0", name="ck_trip_bags_empty_weight_nonnegative"
        ),
        sa.CheckConstraint(
            "empty_weight_kg <= max_weight_kg",
            name="ck_trip_bags_empty_weight_within_limit",
        ),
    )
    op.create_index("ix_trip_bags_trip_id", "trip_bags", ["trip_id"])
    op.create_table(
        "trip_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trip_id", sa.Integer(), sa.ForeignKey("trips.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column(
            "activity_type", activity_type, server_default="GENERAL", nullable=False
        ),
        sa.Column("dress_code", sa.String(100), nullable=True),
        sa.Column("setting", event_setting, server_default="UNKNOWN", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_trip_events_trip_id", "trip_events", ["trip_id"])


def downgrade() -> None:
    op.drop_table("trip_events")
    op.drop_table("trip_bags")
    op.drop_table("trips")
    for enum_type in (event_setting, activity_type, bag_type):
        enum_type.drop(op.get_bind(), checkfirst=True)
