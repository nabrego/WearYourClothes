import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.trips.constants import ActivityType, BagType, DressCode, EventSetting

if TYPE_CHECKING:
    from src.users.models import User


class Trip(Base):
    __tablename__ = "trips"

    __table_args__ = (
        CheckConstraint("departure_date >= arrival_date", name="ck_trips_date_order"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_trips_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_trips_longitude"),
        CheckConstraint(
            "laundry_interval_days IS NULL OR laundry_interval_days > 0",
            name="ck_trips_laundry_interval_positive",
        ),
        CheckConstraint(
            "laundry_interval_days IS NULL OR laundry_available IS TRUE",
            name="ck_trips_laundry_requires_availability",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100))
    destination_name: Mapped[str] = mapped_column(String(255))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    timezone: Mapped[str] = mapped_column(String(64))
    arrival_date: Mapped[date] = mapped_column(Date)
    departure_date: Mapped[date] = mapped_column(Date)
    laundry_available: Mapped[bool | None] = mapped_column(Boolean)
    laundry_interval_days: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="trips")
    bags: Mapped[list["TripBag"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    events: Mapped[list["TripEvent"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    packing_recommendations: Mapped[list["TripPackingRecommendation"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )

    @property
    def duration_days(self) -> int:
        """Count both arrival and departure as clothing days."""
        return (self.departure_date - self.arrival_date).days + 1


class TripBag(Base):
    __tablename__ = "trip_bags"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    bag_type: Mapped[BagType] = mapped_column(SAEnum(BagType))

    trip: Mapped["Trip"] = relationship(back_populates="bags")


class TripEvent(Base):
    __tablename__ = "trip_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    event_date: Mapped[date | None] = mapped_column(Date)
    activity_type: Mapped[ActivityType] = mapped_column(
        SAEnum(ActivityType),
        default=ActivityType.GENERAL,
        server_default="GENERAL",
    )
    dress_code: Mapped[DressCode | None] = mapped_column(
        SAEnum(DressCode, validate_strings=True, create_constraint=True),
    )
    setting: Mapped[EventSetting] = mapped_column(
        SAEnum(EventSetting),
        default=EventSetting.UNKNOWN,
        server_default="UNKNOWN",
    )
    notes: Mapped[str | None] = mapped_column(Text)

    trip: Mapped["Trip"] = relationship(back_populates="events")


class TripPackingRecommendation(Base):
    """One packing run's public outcome, kept so the user can come back to it."""

    __tablename__ = "trip_packing_recommendations"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(20))
    missing_inputs: Mapped[list[str]] = mapped_column(JSON, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    trip: Mapped["Trip"] = relationship(back_populates="packing_recommendations")
