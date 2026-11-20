from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import selectinload

from src.trips.constants import MAX_TRIP_DAYS
from src.trips.exceptions import (
    InvalidTripDates,
    InvalidTripEventDates,
    InvalidTripLaundrySettings,
    PackingRecommendationNotFound,
    PackingRecommendationSaveError,
    TripConflict,
    TripCreateError,
    TripDeleteError,
    TripNotFound,
    TripTooLong,
    TripUpdateError,
)
from src.trips.models import Trip, TripBag, TripEvent, TripPackingRecommendation
from src.trips.schemas import PackingRecommendationResponse, TripCreate, TripUpdate


class TripsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_trip(
        self,
        *,
        trip_id: int,
        user_id: UUID,
    ) -> Trip:
        statement = (
            select(Trip)
            .where(
                Trip.id == trip_id,
                Trip.user_id == user_id,
            )
            .options(
                selectinload(Trip.bags),
                selectinload(Trip.events),
            )
        )

        trip = await self.session.scalar(statement)
        if trip is None:
            raise TripNotFound()

        return trip

    async def get_trips(self, *, user_id: UUID) -> list[Trip]:
        statement = (
            select(Trip)
            .where(Trip.user_id == user_id)
            .options(selectinload(Trip.bags), selectinload(Trip.events))
            .order_by(Trip.created_at.desc(), Trip.id.desc())
        )
        trips = await self.session.scalars(statement)
        return list(trips.all())

    async def create_trip(self, *, data: TripCreate, user_id: UUID) -> Trip:
        try:
            trip = Trip(
                user_id=user_id,
                **data.model_dump(exclude={"bags", "events"}),
            )
            trip.bags = [TripBag(**bag.model_dump()) for bag in data.bags]
            trip.events = [TripEvent(**event.model_dump()) for event in data.events]
            self.session.add(trip)
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise TripConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise TripCreateError() from exc

        return await self.get_trip(trip_id=trip.id, user_id=user_id)

    async def update_trip(
        self,
        *,
        trip_id: int,
        user_id: UUID,
        data: TripUpdate,
    ) -> Trip:
        trip = await self.get_trip(trip_id=trip_id, user_id=user_id)
        changes = data.model_dump(exclude_unset=True)

        arrival_date = changes.get("arrival_date", trip.arrival_date)
        departure_date = changes.get("departure_date", trip.departure_date)
        if departure_date < arrival_date:
            raise InvalidTripDates()
        if (departure_date - arrival_date).days + 1 > MAX_TRIP_DAYS:
            raise TripTooLong()
        if any(
            event.event_date is not None
            and not arrival_date <= event.event_date <= departure_date
            for event in trip.events
        ):
            raise InvalidTripEventDates()

        laundry_available = changes.get("laundry_available", trip.laundry_available)
        laundry_interval = changes.get(
            "laundry_interval_days", trip.laundry_interval_days
        )
        if laundry_interval is not None and laundry_available is not True:
            raise InvalidTripLaundrySettings()

        try:
            for field, value in changes.items():
                setattr(trip, field, value)
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise TripConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise TripUpdateError() from exc

        return await self.get_trip(trip_id=trip.id, user_id=user_id)

    async def delete_trip(self, *, trip_id: int, user_id: UUID) -> None:
        trip = await self.get_trip(trip_id=trip_id, user_id=user_id)
        try:
            await self.session.delete(trip)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise TripDeleteError() from exc

    async def save_packing_recommendation(
        self,
        *,
        trip_id: int,
        user_id: UUID,
        data: PackingRecommendationResponse,
    ) -> TripPackingRecommendation:
        await self.get_trip(trip_id=trip_id, user_id=user_id)
        record = TripPackingRecommendation(
            trip_id=trip_id,
            **data.model_dump(mode="json", exclude={"created_at"}),
        )
        try:
            self.session.add(record)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise PackingRecommendationSaveError() from exc
        return record

    async def get_latest_packing_recommendation(
        self, *, trip_id: int, user_id: UUID
    ) -> TripPackingRecommendation:
        await self.get_trip(trip_id=trip_id, user_id=user_id)
        record = await self.session.scalar(
            select(TripPackingRecommendation)
            .where(TripPackingRecommendation.trip_id == trip_id)
            .order_by(
                TripPackingRecommendation.created_at.desc(),
                TripPackingRecommendation.id.desc(),
            )
            .limit(1)
        )
        if record is None:
            raise PackingRecommendationNotFound()
        return record
