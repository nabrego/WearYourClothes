"""Trip ownership, nested persistence, partial updates, and transaction failures."""

import unittest
import uuid
from datetime import date
from unittest.mock import AsyncMock, Mock

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.ai.utils.schemas import PackingRecommendation
from src.auth import models as auth_models  # noqa: F401
from src.calendar_entries import models as calendar_models  # noqa: F401
from src.clothing_items import models as clothing_models  # noqa: F401
from src.database import Base
from src.outfits import models as outfit_models  # noqa: F401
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
from src.trips.schemas import (
    PackingRecommendationResponse,
    TripCreate,
    TripResponse,
    TripUpdate,
)
from src.trips.service import TripsService
from src.users.models import User


class TripServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.db = Session(self.engine, expire_on_commit=False)
        Base.metadata.create_all(self.engine)
        self.user_id = uuid.uuid4()
        self.other_id = uuid.uuid4()
        for user_id in (self.user_id, self.other_id):
            self.db.add(
                User(
                    id=user_id,
                    google_sub=str(user_id),
                    display_name="Test",
                    email=f"{user_id}@example.com",
                )
            )
        self.db.commit()
        self.session = Mock()
        self.session.scalar = AsyncMock(side_effect=self.db.scalar)
        self.session.scalars = AsyncMock(side_effect=self.db.scalars)
        self.session.add = self.db.add
        self.session.delete = AsyncMock(side_effect=self.db.delete)
        self.session.commit = AsyncMock(side_effect=self.db.commit)
        self.session.rollback = AsyncMock(side_effect=self.db.rollback)
        self.service = TripsService(self.session)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def data(self, **changes):
        return TripCreate(
            **(
                {
                    "name": "Weekend",
                    "destination_name": "Seattle",
                    "latitude": "47.606200",
                    "longitude": "-122.332100",
                    "timezone": "America/Los_Angeles",
                    "arrival_date": "2026-11-06",
                    "departure_date": "2026-11-08",
                    "notes": "Original",
                    "bags": [{"bag_type": "carry_on"}, {"bag_type": "carry_on"}],
                    "events": [{"name": "Dinner", "event_date": "2026-11-08"}],
                }
                | changes
            )
        )

    async def create(self, **changes):
        return await self.service.create_trip(
            data=self.data(**changes), user_id=self.user_id
        )

    async def test_create_and_get_load_nested_response(self):
        trip = await self.create()
        self.assertEqual(trip.user_id, self.user_id)
        trip_id = trip.id
        self.db.expunge_all()
        loaded = await self.service.get_trip(trip_id=trip_id, user_id=self.user_id)
        self.db.expunge_all()
        response = TripResponse.model_validate(loaded)
        self.assertEqual(len(response.bags), 2)
        self.assertEqual(response.events[0].trip_id, trip_id)

    async def test_list_is_owned_ordered_and_eager_loaded(self):
        first = await self.create()
        second = await self.create(name="Second")
        await self.service.create_trip(data=self.data(), user_id=self.other_id)
        trips = await self.service.get_trips(user_id=self.user_id)
        self.assertEqual([trip.id for trip in trips], [second.id, first.id])
        self.db.expunge_all()
        for trip in trips:
            TripResponse.model_validate(trip)
        self.assertEqual(await self.service.get_trips(user_id=uuid.uuid4()), [])

    async def test_missing_and_unowned_trips_are_not_found(self):
        trip = await self.create()
        for trip_id, user_id in ((999, self.user_id), (trip.id, self.other_id)):
            for method, extra in (
                (self.service.get_trip, {}),
                (self.service.update_trip, {"data": TripUpdate(name="Changed")}),
                (self.service.delete_trip, {}),
            ):
                with (
                    self.subTest(method=method.__name__),
                    self.assertRaises(TripNotFound),
                ):
                    await method(trip_id=trip_id, user_id=user_id, **extra)
        self.assertIsNotNone(self.db.get(Trip, trip.id))
        self.assertEqual(trip.name, "Weekend")

    async def test_partial_update_and_explicit_null(self):
        trip = await self.create(laundry_available=True, laundry_interval_days=2)
        updated = await self.service.update_trip(
            trip_id=trip.id,
            user_id=self.user_id,
            data=TripUpdate(
                notes=None, laundry_available=False, laundry_interval_days=None
            ),
        )
        self.assertIsNone(updated.notes)
        self.assertIsNone(updated.laundry_interval_days)
        self.assertEqual(updated.name, "Weekend")
        self.assertEqual(len(updated.bags), 2)

    async def test_update_validates_merged_values_before_mutation(self):
        trip = await self.create(laundry_available=True, laundry_interval_days=2)
        for data, exception in (
            (TripUpdate(arrival_date="2026-11-09"), InvalidTripDates),
            (TripUpdate(departure_date="2026-11-07"), InvalidTripEventDates),
            (TripUpdate(laundry_available=False), InvalidTripLaundrySettings),
            (TripUpdate(laundry_available=None), InvalidTripLaundrySettings),
            # Widening only the departure must still respect the length cap.
            (TripUpdate(departure_date="2027-03-01"), TripTooLong),
        ):
            self.session.commit.reset_mock()
            with self.subTest(data=data), self.assertRaises(exception):
                await self.service.update_trip(
                    trip_id=trip.id, user_id=self.user_id, data=data
                )
            self.session.commit.assert_not_awaited()
        self.assertEqual(trip.arrival_date, date(2026, 11, 6))
        self.assertTrue(trip.laundry_available)

    async def test_delete_removes_children(self):
        trip = await self.create()
        await self.service.delete_trip(trip_id=trip.id, user_id=self.user_id)
        for model in (Trip, TripBag, TripEvent):
            self.assertIsNone(self.db.scalar(select(model)))

    async def test_create_errors_rollback(self):
        for error, expected in (
            (IntegrityError("insert", {}, Exception("constraint")), TripConflict),
            (SQLAlchemyError("database failure"), TripCreateError),
        ):
            self.session.commit.side_effect = error
            self.session.rollback.reset_mock()
            with self.subTest(error=error), self.assertRaises(expected) as raised:
                await self.create()
            self.assertIs(raised.exception.__cause__, error)
            self.session.rollback.assert_awaited_once()
            self.assertIsNone(self.db.scalar(select(Trip)))

    async def test_update_errors_rollback(self):
        trip = await self.create()
        trip_id = trip.id
        for error, expected in (
            (IntegrityError("update", {}, Exception("constraint")), TripConflict),
            (SQLAlchemyError("database failure"), TripUpdateError),
        ):
            self.session.commit.side_effect = error
            self.session.rollback.reset_mock()
            with self.subTest(error=error), self.assertRaises(expected) as raised:
                await self.service.update_trip(
                    trip_id=trip_id,
                    user_id=self.user_id,
                    data=TripUpdate(name="Changed"),
                )
            self.assertIs(raised.exception.__cause__, error)
            self.session.rollback.assert_awaited_once()
            self.assertEqual(self.db.get(Trip, trip_id).name, "Weekend")

    async def test_delete_error_rolls_back(self):
        trip = await self.create()
        trip_id = trip.id
        self.session.commit.side_effect = SQLAlchemyError("database failure")
        with self.assertRaises(TripDeleteError):
            await self.service.delete_trip(trip_id=trip_id, user_id=self.user_id)
        self.session.rollback.assert_awaited_once()
        self.assertIsNotNone(self.db.get(Trip, trip_id))

    def packing_outcome(
        self, trip_id: int, warning: str
    ) -> PackingRecommendationResponse:
        return PackingRecommendationResponse(
            status="partial",
            warnings=[warning],
            result=PackingRecommendation(
                trip_id=trip_id,
                items=[],
                essentials=[],
                unmet_requirements=[],
                assumptions=["No laundry."],
                warnings=[warning],
            ),
        )

    async def test_packing_recommendations_are_saved_and_latest_is_returned(self):
        trip = await self.create()
        with self.assertRaises(PackingRecommendationNotFound):
            await self.service.get_latest_packing_recommendation(
                trip_id=trip.id, user_id=self.user_id
            )
        for warning in ("First run.", "Second run."):
            await self.service.save_packing_recommendation(
                trip_id=trip.id,
                user_id=self.user_id,
                data=self.packing_outcome(trip.id, warning),
            )
        latest = await self.service.get_latest_packing_recommendation(
            trip_id=trip.id, user_id=self.user_id
        )
        self.assertEqual(latest.warnings, ["Second run."])
        response = PackingRecommendationResponse.model_validate(latest)
        self.assertEqual(response.status, "partial")
        self.assertIsNotNone(response.result)
        self.assertEqual(response.result.assumptions, ["No laundry."])

    async def test_packing_recommendations_are_owned(self):
        trip = await self.create()
        await self.service.save_packing_recommendation(
            trip_id=trip.id,
            user_id=self.user_id,
            data=self.packing_outcome(trip.id, "Mine."),
        )
        with self.assertRaises(TripNotFound):
            await self.service.get_latest_packing_recommendation(
                trip_id=trip.id, user_id=self.other_id
            )
        with self.assertRaises(TripNotFound):
            await self.service.save_packing_recommendation(
                trip_id=trip.id,
                user_id=self.other_id,
                data=self.packing_outcome(trip.id, "Not mine."),
            )
        self.assertEqual(
            len(self.db.scalars(select(TripPackingRecommendation)).all()), 1
        )

    async def test_deleting_a_trip_removes_its_packing_recommendations(self):
        trip = await self.create()
        await self.service.save_packing_recommendation(
            trip_id=trip.id,
            user_id=self.user_id,
            data=self.packing_outcome(trip.id, "Gone soon."),
        )
        await self.service.delete_trip(trip_id=trip.id, user_id=self.user_id)
        self.assertIsNone(self.db.scalar(select(TripPackingRecommendation)))

    async def test_packing_recommendation_save_error_rolls_back(self):
        trip = await self.create()
        self.session.commit.side_effect = SQLAlchemyError("database failure")
        with self.assertRaises(PackingRecommendationSaveError):
            await self.service.save_packing_recommendation(
                trip_id=trip.id,
                user_id=self.user_id,
                data=self.packing_outcome(trip.id, "Lost."),
            )
        self.session.rollback.assert_awaited_once()
