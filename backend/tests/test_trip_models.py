"""Exercise persisted trip constraints and relationship lifecycle behavior."""

import unittest
import uuid
from datetime import date

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.auth import models as auth_models  # noqa: F401
from src.calendar_entries import models as calendar_models  # noqa: F401
from src.clothing_items import models as clothing_models  # noqa: F401
from src.database import Base
from src.outfits import models as outfit_models  # noqa: F401
from src.trips.constants import ActivityType, BagType, DressCode, EventSetting
from src.trips.models import Trip, TripBag, TripEvent
from src.users.models import User


class TripModelTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(
            id=uuid.uuid4(),
            google_sub="trip-test",
            display_name="Traveler",
            email="trip@example.com",
        )
        self.db.add(self.user)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def trip(self, **changes):
        fields = {
            "user_id": self.user.id,
            "name": "Weekend",
            "destination_name": "Seattle",
            "latitude": 47.6062,
            "longitude": -122.3321,
            "timezone": "America/Los_Angeles",
            "arrival_date": date(2026, 11, 6),
            "departure_date": date(2026, 11, 8),
        }
        return Trip(**(fields | changes))

    def test_invalid_trip_values_are_rejected(self):
        for changes in (
            {"departure_date": date(2026, 11, 5)},
            {"latitude": 91},
            {"longitude": -181},
            {"laundry_available": True, "laundry_interval_days": 0},
            {"laundry_available": False, "laundry_interval_days": 2},
            {"laundry_available": None, "laundry_interval_days": 2},
        ):
            with self.subTest(changes=changes):
                self.db.add(self.trip(**changes))
                with self.assertRaises(IntegrityError):
                    self.db.commit()
                self.db.rollback()

    def test_multiple_bags_need_only_a_type(self):
        trip = self.trip()
        trip.bags = [
            TripBag(bag_type=kind)
            for kind in (
                BagType.PERSONAL_ITEM,
                BagType.CARRY_ON,
                BagType.CARRY_ON,
            )
        ]
        self.db.add(trip)
        self.db.commit()
        self.db.expire_all()
        self.assertEqual(len(trip.bags), 3)
        self.assertEqual(sum(b.bag_type == BagType.CARRY_ON for b in trip.bags), 2)

    def test_dress_codes_round_trip(self):
        trip = self.trip()
        trip.events = [
            TripEvent(name=code.value, dress_code=code) for code in DressCode
        ]
        trip.events.append(TripEvent(name="Undecided"))
        self.db.add(trip)
        self.db.commit()
        self.db.expire_all()
        self.assertEqual({e.dress_code for e in trip.events}, {*DressCode, None})

    def test_defaults_duration_and_child_cleanup(self):
        trip = self.trip()
        trip.bags.append(TripBag(bag_type=BagType.CARRY_ON))
        trip.events.append(TripEvent(name="Explore"))
        self.db.add(trip)
        self.db.commit()
        self.assertEqual(trip.duration_days, 3)
        self.assertIsNone(trip.laundry_available)
        self.assertEqual(trip.events[0].activity_type, ActivityType.GENERAL)
        self.assertEqual(trip.events[0].setting, EventSetting.UNKNOWN)
        trip.bags.clear()
        self.db.commit()
        self.assertIsNone(self.db.scalar(select(TripBag)))
        self.db.delete(self.user)
        self.db.commit()
        self.assertIsNone(self.db.scalar(select(Trip)))
        self.assertIsNone(self.db.scalar(select(TripEvent)))

    def test_same_day_trip_has_one_clothing_day(self):
        self.assertEqual(self.trip(departure_date=date(2026, 11, 6)).duration_days, 1)
