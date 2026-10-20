import unittest
from datetime import UTC, date, datetime
from types import SimpleNamespace

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from src.ai.utils.schemas import (
    DailyWeather,
    ItemPlacement,
    PackingDraft,
    ValidationIssue,
    ValidationReport,
    WeatherContext,
)
from src.ai.utils.snapshots import TripSnapshot, WardrobeItemSnapshot
from src.ai.utils.state import PackingState


class PackingStateTests(unittest.TestCase):
    def trip(self):
        return TripSnapshot.model_validate(
            SimpleNamespace(
                id=1,
                name="Weekend",
                destination_name="Seattle",
                latitude="47.606200",
                longitude="-122.332100",
                timezone="America/Los_Angeles",
                arrival_date=date(2026, 11, 6),
                departure_date=date(2026, 11, 8),
                duration_days=3,
                laundry_available=None,
                laundry_interval_days=None,
                notes=None,
                bags=[SimpleNamespace(id=2, bag_type="carry_on")],
                events=[
                    SimpleNamespace(
                        id=3,
                        name="Dinner",
                        event_date=date(2026, 11, 7),
                        activity_type="general",
                        dress_code="casual",
                        setting="indoor",
                        notes=None,
                    )
                ],
            )
        )

    def test_initial_state_and_independent_defaults(self):
        first = PackingState(trip_id=1)
        second = PackingState(trip_id=2)
        self.assertIsNone(first.wardrobe)
        self.assertEqual(PackingState(trip_id=1, wardrobe=[]).wardrobe, [])
        first.warnings.append("Weather unavailable")
        self.assertEqual(second.warnings, [])
        for changes in ({"trip_id": 0}, {"trip_id": 1, "repair_attempts": -1}):
            with self.assertRaises(ValidationError):
                PackingState(**changes)

    def test_nested_snapshots_and_json_round_trip(self):
        trip = self.trip()
        self.assertEqual(trip.bags[0].bag_type.value, "carry_on")
        wardrobe = [
            WardrobeItemSnapshot(
                id=4,
                name="Tee",
                category="top",
                clothing_type="short_sleeve_t_shirt",
                warmth_level=None,
                formality=None,
                colors=["Black"],
            )
        ]
        state = PackingState(trip_id=1, trip=trip, wardrobe=wardrobe)
        restored = PackingState.model_validate_json(state.model_dump_json())
        self.assertEqual(restored, state)
        self.assertIsInstance(restored.trip, TripSnapshot)

    def test_invalid_snapshot_consistency(self):
        for changes in (
            {"duration_days": 4},
            {"departure_date": date(2026, 11, 5)},
            {"laundry_interval_days": 2},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                TripSnapshot.model_validate(self.trip().model_dump() | changes)

    def test_weather_unknowns_and_coverage(self):
        day = DailyWeather(date=date(2026, 11, 6), source_kind="forecast")
        self.assertIsNone(day.precipitation_probability_percent)
        context = WeatherContext(
            source="open-meteo",
            retrieved_at=datetime.now(UTC),
            timezone="America/Los_Angeles",
            missing_dates=[day.date],
            warnings=["Weather unavailable"],
        )
        self.assertEqual(context.daily, [])
        with self.assertRaises(ValidationError):
            WeatherContext.model_validate(context.model_dump() | {"daily": [day]})
        with self.assertRaises(ValidationError):
            DailyWeather(
                date=day.date,
                source_kind="forecast",
                precipitation_probability_percent=101,
            )

    def test_placement_and_report(self):
        ItemPlacement(kind="bag", bag_id=2)
        ItemPlacement(kind="worn")
        for fields in ({"kind": "bag"}, {"kind": "worn", "bag_id": 2}):
            with self.assertRaises(ValidationError):
                ItemPlacement(**fields)
        report = ValidationReport(
            issues=[
                ValidationIssue(
                    code="missing_weather",
                    message="Forecast is incomplete",
                    severity="warning",
                )
            ]
        )
        self.assertTrue(report.is_valid)
        report.issues.append(
            ValidationIssue(
                code="unknown_item",
                message="Item is not owned",
                severity="error",
                item_id=999,
            )
        )
        self.assertFalse(report.is_valid)

    def test_draft_round_trip_and_schema_generation(self):
        draft = PackingDraft(
            items=[
                {
                    "item_id": 4,
                    "placement": {"kind": "bag", "bag_id": 2},
                    "requirement_ids": ["everyday_tops"],
                    "explanation": "For daytime wear",
                }
            ],
            essentials=[],
            unmet_requirements=[],
            assumptions=[],
        )
        state = PackingState(trip_id=1, draft=draft)
        self.assertEqual(
            PackingState.model_validate_json(state.model_dump_json()), state
        )
        self.assertIn("properties", PackingDraft.model_json_schema())
        self.assertIn("properties", PackingState.model_json_schema())

    def test_langgraph_accepts_state_and_partial_updates(self):
        def load(state: PackingState):
            self.assertEqual(state.trip_id, 1)
            return {"trip": self.trip(), "wardrobe": []}

        builder = StateGraph(PackingState)
        builder.add_node("load", load)
        builder.add_edge(START, "load")
        builder.add_edge("load", END)
        result = PackingState.model_validate(builder.compile().invoke({"trip_id": 1}))
        self.assertEqual(result.trip.id, 1)
        self.assertEqual(result.wardrobe, [])
        self.assertIsNone(result.draft)
