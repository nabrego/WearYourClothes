import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

from pydantic import ValidationError

from src.trips.constants import (
    MAX_EVENT_NOTES_LENGTH,
    MAX_TRIP_BAGS,
    MAX_TRIP_EVENTS,
    MAX_TRIP_NOTES_LENGTH,
)
from src.trips.schemas import (
    TripBagUpdate,
    TripCreate,
    TripEventUpdate,
    TripResponse,
    TripUpdate,
)


class TripSchemaTests(unittest.TestCase):
    def payload(self, **changes):
        return {
            "name": "Weekend",
            "destination_name": "Seattle",
            "latitude": "47.606200",
            "longitude": "-122.332100",
            "timezone": "America/Los_Angeles",
            "arrival_date": "2026-11-06",
            "departure_date": "2026-11-08",
        } | changes

    def test_create_nested_inputs_and_enum_validation(self):
        trip = TripCreate(
            **self.payload(
                bags=[{"bag_type": "carry_on"}, {"bag_type": "carry_on"}],
                events=[{"name": "Dinner", "dress_code": "smart_casual"}],
            )
        )
        self.assertEqual(len(trip.bags), 2)
        self.assertEqual(trip.events[0].dress_code.value, "smart_casual")
        for changes in (
            {"bags": [{"bag_type": "suitcase"}]},
            {"events": [{"name": "Dinner", "dress_code": "fancy"}]},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                TripCreate(**self.payload(**changes))

    def test_trip_length_and_input_sizes_are_capped(self):
        # 90 days inclusive is the maximum.
        TripCreate(**self.payload(departure_date="2027-02-03"))
        for changes in (
            {"departure_date": "2027-02-04"},
            {"arrival_date": "0012-01-01", "departure_date": "2026-01-01"},
            {"notes": "x" * (MAX_TRIP_NOTES_LENGTH + 1)},
            {"bags": [{"bag_type": "carry_on"}] * (MAX_TRIP_BAGS + 1)},
            {"events": [{"name": "Dinner"}] * (MAX_TRIP_EVENTS + 1)},
            {
                "events": [
                    {"name": "Dinner", "notes": "x" * (MAX_EVENT_NOTES_LENGTH + 1)}
                ]
            },
        ):
            with (
                self.subTest(changes=list(changes)),
                self.assertRaises(ValidationError),
            ):
                TripCreate(**self.payload(**changes))
        with self.assertRaises(ValidationError):
            TripUpdate(arrival_date="2026-01-01", departure_date="2026-12-31")
        with self.assertRaises(ValidationError):
            TripUpdate(notes="x" * (MAX_TRIP_NOTES_LENGTH + 1))

    def test_invalid_create_inputs(self):
        for changes in (
            {"departure_date": "2026-11-05"},
            {"latitude": 91},
            {"longitude": -181},
            {"latitude": "47.1234567"},
            {"name": "a" * 101},
            {"timezone": "Not/A_Timezone"},
            {"laundry_available": True, "laundry_interval_days": 0},
            {"laundry_interval_days": 2},
            {"events": [{"name": "Late", "event_date": "2026-11-09"}]},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                TripCreate(**self.payload(**changes))

    def test_patch_omission_and_null(self):
        for schema in (TripUpdate, TripBagUpdate, TripEventUpdate):
            self.assertEqual(schema().model_dump(exclude_unset=True), {})
        self.assertEqual(
            TripUpdate(notes=None).model_dump(exclude_unset=True), {"notes": None}
        )
        self.assertEqual(
            TripEventUpdate(dress_code=None).model_dump(exclude_unset=True),
            {"dress_code": None},
        )
        for schema, field in (
            (TripUpdate, "name"),
            (TripUpdate, "arrival_date"),
            (TripUpdate, "timezone"),
            (TripBagUpdate, "bag_type"),
            (TripEventUpdate, "activity_type"),
            (TripEventUpdate, "setting"),
        ):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                schema(**{field: None})

    def test_partial_updates_validate_supplied_context(self):
        TripUpdate(arrival_date="2026-11-10")
        TripUpdate(laundry_interval_days=2)
        for changes in (
            {"arrival_date": "2026-11-10", "departure_date": "2026-11-08"},
            {"laundry_interval_days": 2, "laundry_available": False},
            {"laundry_interval_days": 2, "laundry_available": None},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                TripUpdate(**changes)

    def test_response_reads_nested_attributes(self):
        values = TripCreate(**self.payload()).model_dump()
        values.update(
            id=1,
            duration_days=3,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            bags=[SimpleNamespace(id=2, trip_id=1, bag_type="carry_on")],
            events=[
                SimpleNamespace(
                    id=3,
                    trip_id=1,
                    name="Dinner",
                    event_date=None,
                    activity_type="general",
                    dress_code="casual",
                    setting="indoor",
                    notes=None,
                )
            ],
        )
        response = TripResponse.model_validate(SimpleNamespace(**values))
        self.assertEqual(response.bags[0].id, 2)
        self.assertEqual(response.events[0].dress_code.value, "casual")
