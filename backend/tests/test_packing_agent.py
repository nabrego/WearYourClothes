"""Offline workflow tests: real graph, injected database services/model and HTTP transport."""

import json
import unittest
import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI
from openai import APIConnectionError

from src.ai.agent import packing_agent, run_packing_agent
from src.ai.policy import POLICY
from src.ai.runtime import PackingContext
from src.ai.utils.nodes.build_requirements_node import build_requirements_node
from src.ai.utils.nodes.validate_draft_node import validate_draft_node
from src.ai.utils.nodes.validate_inputs_node import validate_inputs_node
from src.ai.utils.schemas import (
    DailyWeather,
    ItemPlacement,
    PackedClothingItem,
    PackingDraft,
    UntrackedEssential,
    WeatherContext,
)
from src.ai.utils.snapshots import TripSnapshot, WardrobeItemSnapshot
from src.ai.utils.state import PackingState
from src.ai.validation import check_packing_draft, coverage_count
from src.ai.weather import ARCHIVE_LAG_DAYS, _sample_dates, get_weather
from src.clothing_items.constants import ClothingStatus
from src.trips.exceptions import TripNotFound

NOW = datetime(2026, 11, 6, 12, tzinfo=UTC)


def trip_record(**changes):
    values = {
        "id": 1,
        "name": "Weekend",
        "destination_name": "Seattle",
        "latitude": "47.606200",
        "longitude": "-122.332100",
        "timezone": "America/Los_Angeles",
        "arrival_date": date(2026, 11, 6),
        "departure_date": date(2026, 11, 8),
        "duration_days": 3,
        "laundry_available": None,
        "laundry_interval_days": None,
        "notes": None,
        "bags": [SimpleNamespace(id=2, bag_type="carry_on")],
        "events": [],
    }
    return SimpleNamespace(**(values | changes))


def item(id, category="top", clothing_type="short_sleeve_t_shirt", **changes):
    return WardrobeItemSnapshot(
        **(
            {
                "id": id,
                "name": f"Item {id}",
                "category": category,
                "clothing_type": clothing_type,
                "warmth_level": None,
                "formality": "casual",
            }
            | changes
        )
    )


def wardrobe():
    return [
        item(1),
        item(2),
        item(3),
        item(4, "bottom", "jeans"),
        item(10, "bottom", "trousers"),
        item(5, "footwear", "sneakers"),
    ]


def weather(trip):
    return WeatherContext(
        source="Open-Meteo",
        retrieved_at=NOW,
        timezone=trip.timezone,
        daily=[
            DailyWeather(
                date=trip.arrival_date + timedelta(days=i),
                source_kind="forecast",
                temperature_min_c=18,
                temperature_max_c=22,
                precipitation_probability_percent=0,
                precipitation_mm=0,
                wind_speed_max_kmh=10,
            )
            for i in range(trip.duration_days)
        ],
    )


def planning_state(trip=None, clothes=None):
    trip = trip or TripSnapshot.model_validate(trip_record())
    state = PackingState(
        trip_id=1,
        trip=trip,
        wardrobe=wardrobe() if clothes is None else clothes,
        weather=weather(trip),
    )
    return PackingState.model_validate(
        state.model_dump() | build_requirements_node(state)
    )


TRAVEL_OUTFIT = {1, 4, 5}


def valid_draft():
    return PackingDraft(
        items=[
            PackedClothingItem(
                item_id=id,
                # A complete travel outfit: a top, a bottom and the shoes.
                placement=ItemPlacement(kind="worn")
                if id in TRAVEL_OUTFIT
                else ItemPlacement(kind="bag", bag_id=2),
                requirement_ids=[
                    "everyday_outfits" if id != 5 else "everyday_footwear"
                ],
                explanation="For everyday wear",
            )
            for id in (1, 2, 3, 4, 10, 5)
        ],
        essentials=[
            UntrackedEssential(
                name=category,
                category=category,
                quantity=quantity,
                placement=ItemPlacement(kind="bag", bag_id=2),
                requirement_ids=[category],
                explanation="Untracked essential; confirm ownership",
            )
            for category, quantity in (("underwear", 3), ("socks", 3), ("sleepwear", 1))
        ],
        unmet_requirements=[],
        assumptions=[],
    )


def weather_payload(start=date(2026, 11, 6), count=3):
    return {
        "daily": {
            "time": [(start + timedelta(days=i)).isoformat() for i in range(count)],
            "temperature_2m_min": [18] * count,
            "temperature_2m_max": [22] * count,
            "precipitation_probability_max": [0] * count,
            "precipitation_sum": [0] * count,
            "wind_speed_10m_max": [10] * count,
        }
    }


def archive_payload(
    start, end, low=2, high=8, wet=lambda day: day.toordinal() % 2 == 0
):
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return {
        "daily": {
            "time": [day.isoformat() for day in days],
            "temperature_2m_min": [low] * len(days),
            "temperature_2m_max": [high] * len(days),
            "precipitation_sum": [3.0 if wet(day) else 0.0 for day in days],
            "wind_speed_10m_max": [12] * len(days),
        }
    }


def archive_response(request, **changes):
    params = request.url.params
    return httpx.Response(
        200,
        json=archive_payload(
            date.fromisoformat(params["start_date"]),
            date.fromisoformat(params["end_date"]),
            **changes,
        ),
    )


def is_archive(request):
    return request.url.host == "archive-api.open-meteo.com"


class PackingRulesTests(unittest.TestCase):
    def test_daily_tops_and_laundry(self):
        state = planning_state()
        self.assertEqual(state.requirements.requirements[0].quantity, 3)
        self.assertEqual(POLICY.top_wears, 1)
        trip = TripSnapshot.model_validate(
            trip_record(laundry_available=True, laundry_interval_days=2)
        )
        reduced = planning_state(trip=trip)
        by_id = {r.id: r for r in reduced.requirements.requirements}
        self.assertEqual(by_id["everyday_outfits"].quantity, 2)
        self.assertEqual(by_id["underwear"].quantity, 2)
        self.assertEqual(by_id["socks"].quantity, 2)
        self.assertEqual(by_id["sleepwear"].quantity, 1)

    def test_one_bottom_per_two_and_a_half_days(self):
        requirement = planning_state().requirements.requirements[0]
        tops = [item(i) for i in range(1, 11)]
        for days, bottoms_needed in ((3, 2), (5, 2), (7, 3), (10, 4)):
            requirement.quantity = days
            for bottoms in (bottoms_needed - 1, bottoms_needed):
                clothes = tops + [
                    item(20 + i, "bottom", "jeans") for i in range(bottoms)
                ]
                with self.subTest(days=days, bottoms=bottoms):
                    self.assertEqual(
                        coverage_count(requirement, clothes) >= days,
                        bottoms == bottoms_needed,
                    )

    def test_two_pairs_of_shoes_after_three_nights(self):
        for last_day, nights, pairs in ((9, 3, 1), (10, 4, 2), (6, 0, 1)):
            trip = TripSnapshot.model_validate(
                trip_record(
                    departure_date=date(2026, 11, last_day),
                    duration_days=nights + 1,
                )
            )
            by_id = {
                r.id: r for r in planning_state(trip=trip).requirements.requirements
            }
            with self.subTest(nights=nights):
                self.assertEqual(by_id["everyday_footwear"].quantity, pairs)

    def worn_as(self, worn_ids, state=None):
        draft = valid_draft()
        for selection in draft.items:
            selection.placement = (
                ItemPlacement(kind="worn")
                if selection.item_id in worn_ids
                else ItemPlacement(kind="bag", bag_id=2)
            )
        report = check_packing_draft(state or planning_state(), draft)
        return report, {
            i.severity for i in report.issues if i.code == "incomplete_travel_outfit"
        }

    def test_travel_outfit_must_be_a_complete_outfit(self):
        for worn_ids, complete in (
            ({1, 4, 5}, True),
            ({1, 2, 4, 5}, True),  # two tops is still one outfit
            ({5}, False),  # shoes alone
            ({1, 4}, False),  # no shoes
            ({1, 5}, False),  # top without a bottom
            ({1, 2, 3, 4, 5}, False),  # three tops
            ({1, 4, 10, 5}, False),  # two bottoms
            (set(), False),
        ):
            report, severities = self.worn_as(worn_ids)
            with self.subTest(worn=sorted(worn_ids)):
                self.assertEqual(report.is_valid, complete)
                self.assertEqual(severities, set() if complete else {"error"})

    def test_a_dress_and_shoes_are_a_complete_outfit(self):
        clothes = [item(i, "dresses", "sundress") for i in range(1, 4)] + [
            item(5, "footwear", "sneakers")
        ]
        draft = valid_draft()
        draft.items = [s for s in draft.items if s.item_id not in (4, 10)]
        for selection in draft.items:
            selection.placement = (
                ItemPlacement(kind="worn")
                if selection.item_id in (1, 5)
                else ItemPlacement(kind="bag", bag_id=2)
            )
        self.assertTrue(
            check_packing_draft(planning_state(clothes=clothes), draft).is_valid
        )

    def test_unformable_travel_outfit_is_only_a_warning(self):
        # No shoes in the wardrobe at all: the shortage is real, not a draft mistake.
        clothes = [i for i in wardrobe() if i.id != 5]
        state = planning_state(clothes=clothes)
        draft = valid_draft()
        draft.items = [s for s in draft.items if s.item_id != 5]
        report = check_packing_draft(state, draft)
        severities = {
            i.severity for i in report.issues if i.code == "incomplete_travel_outfit"
        }
        self.assertEqual(severities, {"warning"})

    def test_unknown_or_unscheduled_laundry_does_not_reduce(self):
        for available in (None, False, True):
            state = planning_state(
                trip=TripSnapshot.model_validate(
                    trip_record(laundry_available=available)
                )
            )
            self.assertEqual(state.requirements.requirements[0].quantity, 3)

    def test_dresses_provide_equivalent_coverage(self):
        clothes = [item(i, "dresses", "sundress") for i in range(1, 4)] + [
            item(5, "footwear", "sneakers")
        ]
        state = planning_state(clothes=clothes)
        draft = valid_draft()
        draft.items = [
            selection for selection in draft.items if selection.item_id not in (4, 10)
        ]
        self.assertTrue(check_packing_draft(state, draft).is_valid)

    def test_tops_without_bottoms_do_not_count_as_outfits(self):
        state = planning_state()
        draft = valid_draft()
        draft.items = [
            selection for selection in draft.items if selection.item_id not in (4, 10)
        ]
        report = check_packing_draft(state, draft)
        self.assertIn("missing_coverage", {issue.code for issue in report.issues})
        self.assertFalse(report.is_valid)

    def test_actual_shortage_is_warning_but_avoidable_shortage_is_error(self):
        draft = valid_draft()
        draft.items = [
            selection for selection in draft.items if selection.item_id not in (2, 3)
        ]
        full = planning_state()
        self.assertFalse(check_packing_draft(full, draft).is_valid)
        limited = planning_state(clothes=[i for i in wardrobe() if i.id not in (2, 3)])
        report = check_packing_draft(limited, draft)
        self.assertTrue(report.is_valid)
        self.assertIn("wardrobe_shortage", {issue.code for issue in report.issues})

    def test_excess_essential_quantity_is_rejected(self):
        draft = valid_draft()
        draft.essentials[0].quantity = 100
        report = check_packing_draft(planning_state(), draft)
        self.assertIn(
            "excess_essential_quantity", {issue.code for issue in report.issues}
        )
        self.assertFalse(report.is_valid)

    def test_invalid_ids_duplicates_bags_and_false_coverage(self):
        for change, code in (
            (lambda d: setattr(d.items[0], "item_id", 999), "unknown_item"),
            (lambda d: d.items.append(d.items[0]), "duplicate_item"),
            # Item 2 is packed in a bag; item 1 is part of the travel outfit.
            (lambda d: setattr(d.items[1].placement, "bag_id", 999), "unknown_bag"),
            (
                lambda d: setattr(d.items[0], "requirement_ids", ["everyday_footwear"]),
                "ineligible_item",
            ),
            (
                lambda d: setattr(d.items[0], "requirement_ids", ["invented"]),
                "unknown_requirement",
            ),
        ):
            with self.subTest(code=code):
                draft = valid_draft()
                change(draft)
                report = check_packing_draft(planning_state(), draft)
                self.assertFalse(report.is_valid)
                self.assertIn(code, {issue.code for issue in report.issues})

    def test_untracked_items_cannot_impersonate_owned_clothes(self):
        draft = valid_draft()
        draft.essentials[0].requirement_ids = ["everyday_outfits"]
        report = check_packing_draft(planning_state(), draft)
        self.assertIn(
            "invalid_essential_coverage", {issue.code for issue in report.issues}
        )

    def test_weather_and_events_build_verifiable_requirements(self):
        event = SimpleNamespace(
            id=7,
            name="Wedding",
            event_date=None,
            activity_type="formal_event",
            dress_code="black_tie",
            setting="indoor",
            notes=None,
        )
        state = planning_state(
            trip=TripSnapshot.model_validate(trip_record(events=[event]))
        )
        state.weather.daily[0].temperature_min_c = 0
        state.weather.daily[0].precipitation_probability_percent = 80
        result = build_requirements_node(state)
        requirements = {r.id: r for r in result["requirements"].requirements}
        self.assertIn("cold_layer", requirements)
        self.assertIn("rain_protection", requirements)
        self.assertEqual(requirements["event_7_outfit"].eligible_item_ids, [])
        self.assertTrue(result["warnings"])

    def hiking_requirements(
        self,
        low,
        clothes=None,
        event_date=date(2026, 11, 7),
        dress_code=None,
        activity_type="hiking",
        warnings=None,
    ):
        hike = SimpleNamespace(
            id=9,
            name="Ridge hike",
            event_date=event_date,
            activity_type=activity_type,
            dress_code=dress_code,
            setting="outdoor",
            notes=None,
        )
        trip = TripSnapshot.model_validate(trip_record(events=[hike]))
        state = PackingState(
            trip_id=1,
            trip=trip,
            wardrobe=clothes
            or [
                *wardrobe(),
                item(6, "footwear", "hiking_shoes", warmth_level="light"),
                item(7, "footwear", "casual_boots", warmth_level="medium"),
            ],
            weather=weather(trip),
        )
        lows = low if isinstance(low, list) else [low] * len(state.weather.daily)
        for day, day_low in zip(state.weather.daily, lows, strict=True):
            day.temperature_min_c = day_low
        result = build_requirements_node(state)
        if warnings is not None:
            warnings.extend(result["warnings"])
        return {r.id: r for r in result["requirements"].requirements}

    def activity_wardrobe(self):
        return [
            item(20, "top", "short_sleeve_t_shirt"),
            item(21, "top", "sweater", formality="athletic"),
            item(22, "top", "sweater"),
            item(23, "bottom", "cargo_pants"),
            item(24, "bottom", "jeans"),
            item(25, "bottom", "trousers", formality="athletic"),
            item(26, "bottom", "cargo_pants", formality="formal"),
            item(6, "footwear", "hiking_shoes", formality="athletic"),
            item(7, "footwear", "casual_boots"),
            item(27, "footwear", "sneakers", formality="athletic"),
        ]

    def test_casual_dress_code_hike_keeps_athletic_and_trail_ready_clothes(self):
        for dress_code in (None, "casual"):
            with self.subTest(dress_code=dress_code):
                requirements = self.hiking_requirements(
                    low=12, clothes=self.activity_wardrobe(), dress_code=dress_code
                )
                outfit = requirements["event_9_outfit"]
                # Athletic garments of any type, plus casual trail-friendly types.
                self.assertEqual(sorted(outfit.eligible_item_ids), [20, 21, 23, 25])
                self.assertEqual(
                    requirements["event_9_footwear"].eligible_item_ids, [6]
                )

    def test_non_casual_dress_code_on_a_hike_is_ignored_with_a_warning(self):
        warnings = []
        requirements = self.hiking_requirements(
            low=12,
            clothes=self.activity_wardrobe(),
            dress_code="business_formal",
            warnings=warnings,
        )
        self.assertEqual(
            sorted(requirements["event_9_outfit"].eligible_item_ids), [20, 21, 23, 25]
        )
        self.assertTrue(any("was not applied" in w for w in warnings))

    def test_workout_uses_its_own_casual_types_and_athletic_sneakers(self):
        requirements = self.hiking_requirements(
            low=12,
            clothes=self.activity_wardrobe(),
            dress_code="casual",
            activity_type="workout",
        )
        # Casual cargo pants suit a hike, not a workout.
        self.assertEqual(
            sorted(requirements["event_9_outfit"].eligible_item_ids), [20, 21, 25]
        )
        self.assertEqual(requirements["event_9_footwear"].eligible_item_ids, [27])

    def test_casual_boots_do_not_count_for_a_hike(self):
        requirements = self.hiking_requirements(low=12)
        self.assertEqual(requirements["event_9_footwear"].eligible_item_ids, [6])
        self.assertIn(7, requirements["everyday_footwear"].eligible_item_ids)
        self.assertNotIn("event_9_warm_footwear", requirements)

    def test_cold_hike_asks_for_insulated_hiking_footwear(self):
        requirements = self.hiking_requirements(low=-3)
        # Light trail shoes still cover the hike, but warmth is a separate shortage.
        self.assertEqual(requirements["event_9_footwear"].eligible_item_ids, [6])
        warm = requirements["event_9_warm_footwear"]
        self.assertEqual(warm.eligible_item_ids, [])
        self.assertIn("-3°C", warm.description)

        owned = [
            *wardrobe(),
            item(6, "footwear", "hiking_shoes", warmth_level="light"),
            item(8, "footwear", "hiking_boots", warmth_level="heavy"),
            item(9, "footwear", "winter_boots", warmth_level="heavy"),
        ]
        requirements = self.hiking_requirements(low=-3, clothes=owned)
        self.assertEqual(requirements["event_9_warm_footwear"].eligible_item_ids, [8])

    def test_hike_warmth_uses_the_hike_day_when_dated(self):
        # Cold on 6 November only; the hike is on the mild 7th.
        lows = [-3, 12, 12]
        self.assertNotIn("event_9_warm_footwear", self.hiking_requirements(low=lows))
        undated = self.hiking_requirements(low=lows, event_date=None)
        self.assertIn("event_9_warm_footwear", undated)

    def test_typical_weather_drives_requirements_and_is_disclosed(self):
        state = planning_state()
        for day in state.weather.daily:
            day.source_kind = "seasonal_estimate"
            day.temperature_min_c = -4
        result = build_requirements_node(state)
        requirements = {r.id for r in result["requirements"].requirements}
        self.assertIn("cold_layer", requirements)
        self.assertTrue(
            any("typical conditions" in note for note in result["assumptions"])
        )

    def test_no_dialogue_for_missing_inputs(self):
        state = planning_state(trip=TripSnapshot.model_validate(trip_record(bags=[])))
        result = validate_inputs_node(state)
        self.assertEqual(result["status"], "needs_input")
        self.assertEqual(result["missing_inputs"], ["bags"])
        self.assertNotIn("questions", result)

    def test_invalid_timezone_is_missing_input(self):
        state = planning_state(
            trip=TripSnapshot.model_validate(trip_record(timezone="No/SuchTimezone"))
        )
        self.assertIn("timezone", validate_inputs_node(state)["missing_inputs"])

    def test_missing_draft_is_blocking(self):
        self.assertFalse(validate_draft_node(planning_state())["validation"].is_valid)


class WeatherTests(unittest.IsolatedAsyncioTestCase):
    async def test_forecast_normalizes_units_and_dates(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, json=weather_payload())

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await get_weather(
                TripSnapshot.model_validate(trip_record()), NOW, client
            )
        self.assertEqual(len(result.daily), 3)
        self.assertEqual(result.missing_dates, [])
        self.assertEqual(requests[0].url.params["temperature_unit"], "celsius")
        self.assertEqual(requests[0].url.params["timezone"], "America/Los_Angeles")

    async def test_far_future_uses_typical_weather_from_the_archive(self):
        requests = []

        def handler(request):
            requests.append(request)
            self.assertTrue(is_archive(request), "No forecast exists for these dates")
            return archive_response(request)

        trip = TripSnapshot.model_validate(
            trip_record(arrival_date=date(2027, 1, 1), departure_date=date(2027, 1, 3))
        )
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await get_weather(trip, NOW, client)

        self.assertEqual(len(requests), 1)
        params = requests[0].url.params
        self.assertNotIn("precipitation_probability_max", params["daily"])
        self.assertEqual(params["start_date"], "2016-12-29")
        self.assertEqual(params["end_date"], "2026-01-06")
        self.assertEqual(result.missing_dates, [])
        self.assertEqual(result.warnings, [])
        self.assertEqual(len(result.daily), 3)
        for day in result.daily:
            self.assertEqual(day.source_kind, "seasonal_estimate")
            self.assertEqual((day.temperature_min_c, day.temperature_max_c), (2, 8))
            self.assertEqual(
                day.precipitation_mm,
                round(3.0 * day.precipitation_probability_percent / 100, 1),
            )
            self.assertTrue(40 <= day.precipitation_probability_percent <= 60)

    async def test_wet_history_raises_rain_probability(self):
        trip = TripSnapshot.model_validate(
            trip_record(
                arrival_date=date(2027, 1, 1),
                departure_date=date(2027, 1, 1),
                duration_days=1,
            )
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: archive_response(request, wet=lambda day: True)
            )
        ) as client:
            result = await get_weather(trip, NOW, client)
        self.assertEqual(result.daily[0].precipitation_probability_percent, 100)

    async def test_typical_weather_failure_leaves_dates_missing(self):
        trip = TripSnapshot.model_validate(
            trip_record(arrival_date=date(2027, 1, 1), departure_date=date(2027, 1, 3))
        )
        for response in (
            httpx.Response(400, json={"reason": "bad request"}),
            httpx.Response(200, json={"error": True, "reason": "overloaded"}),
            httpx.Response(
                200, json=archive_payload(date(2026, 1, 1), date(2026, 1, 5))
            ),
        ):
            with self.subTest(status=response.status_code):
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(lambda request, r=response: r)
                ) as client:
                    result = await get_weather(trip, NOW, client)
                self.assertEqual(len(result.missing_dates), 3)
                self.assertEqual(result.daily, [])
                self.assertTrue(result.warnings)

    def test_samples_skip_unpublished_dates_and_leap_days(self):
        latest = NOW.date() - timedelta(days=ARCHIVE_LAG_DAYS)
        samples = _sample_dates(date(2028, 2, 29), latest)
        self.assertTrue(samples)
        self.assertTrue(all(sample <= latest for sample in samples))
        self.assertIn(date(2026, 2, 28), samples)

    async def test_partial_forecast_does_not_invent_missing_dates(self):
        trip = TripSnapshot.model_validate(
            trip_record(departure_date=date(2026, 11, 25), duration_days=20)
        )

        def handler(request):
            if is_archive(request):
                return archive_response(request)
            self.assertEqual(request.url.params["end_date"], "2026-11-21")
            return httpx.Response(200, json=weather_payload(count=16))

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await get_weather(trip, NOW, client)
        kinds = [day.source_kind for day in result.daily]
        self.assertEqual(kinds.count("forecast"), 16)
        self.assertEqual(kinds.count("seasonal_estimate"), 4)
        self.assertEqual(result.missing_dates, [])
        self.assertEqual(
            [day.date for day in result.daily], sorted(day.date for day in result.daily)
        )

    async def test_transient_error_retries_and_bad_payload_degrades(self):
        for status, payload in (
            (503, {}),
            (200, {"daily": None}),
            (200, {"daily": {"time": ["bad-date"]}}),
        ):
            calls = []

            def handler(request, calls=calls, status=status, payload=payload):
                if is_archive(request):
                    return httpx.Response(400, json={"reason": "unavailable"})
                calls.append(request)
                return httpx.Response(status, json=payload)

            with (
                self.subTest(status=status, payload=payload),
                patch("src.ai.weather.asyncio.sleep", new_callable=AsyncMock),
            ):
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(handler)
                ) as client:
                    result = await get_weather(
                        TripSnapshot.model_validate(trip_record()), NOW, client
                    )
                self.assertEqual(len(result.missing_dates), 3)
                self.assertEqual(len(calls), 3 if status == 503 else 1)

    async def test_missing_values_are_not_zero(self):
        payload = weather_payload()
        payload["daily"]["precipitation_probability_max"] = [None] * 3
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=payload)
            )
        ) as client:
            result = await get_weather(
                TripSnapshot.model_validate(trip_record()), NOW, client
            )
        self.assertIsNone(result.daily[0].precipitation_probability_percent)
        self.assertTrue(result.warnings)


class GraphTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.user_id = uuid.uuid4()
        self.get_trip = AsyncMock(return_value=trip_record())
        self.get_items = AsyncMock(
            return_value=[
                SimpleNamespace(
                    **(
                        i.model_dump()
                        | {
                            "status": ClothingStatus.ACTIVE,
                        }
                    )
                )
                for i in wardrobe()
            ]
        )
        self.get_outfits = AsyncMock(return_value=[])
        self.patches = [
            patch(
                "src.ai.utils.nodes.load_context_node.TripsService.get_trip",
                self.get_trip,
            ),
            patch(
                "src.ai.utils.nodes.load_context_node.ClothingItemService.get_items",
                self.get_items,
            ),
            patch(
                "src.ai.utils.nodes.load_context_node.OutfitsService.get_outfits",
                self.get_outfits,
            ),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.model_calls = []
        self.http_calls = []

        self.archive_available = False

        def handler(request):
            self.http_calls.append(request)
            if is_archive(request):
                if not self.archive_available:
                    return httpx.Response(400, json={"reason": "unavailable"})
                return archive_response(request, low=18, high=22, wet=lambda day: False)
            return httpx.Response(200, json=weather_payload())

        self.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.context = PackingContext(
            user_id=self.user_id,
            session=SimpleNamespace(commit=AsyncMock()),
            weather_client=self.client,
            now=lambda: NOW,
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    def set_model(self, outputs):
        async def invoke(messages):
            self.model_calls.append(messages)
            output = outputs[min(len(self.model_calls) - 1, len(outputs) - 1)]
            if isinstance(output, Exception):
                raise output
            return output

        self.context.draft_model = RunnableLambda(invoke)

    async def run_graph(self):
        return await run_packing_agent(1, context=self.context)

    async def test_success_authorizes_and_serializes(self):
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "complete")
        self.assertEqual(state.result.capacity_assessment, "unknown")
        self.assertEqual(len(state.result.weather), 3)
        self.assertFalse(any("wnership" in w for w in state.result.warnings))
        self.assertEqual(len(self.model_calls), 1)
        self.get_trip.assert_awaited_once_with(trip_id=1, user_id=self.user_id)
        self.get_items.assert_awaited_once_with(user_id=self.user_id)
        self.assertEqual(
            PackingState.model_validate_json(state.model_dump_json()), state
        )

    async def test_missing_bags_stops_before_weather_and_model(self):
        self.get_trip.return_value = trip_record(bags=[])
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "needs_input")
        self.assertEqual(state.missing_inputs, ["bags"])
        self.assertEqual(self.http_calls, [])
        self.assertEqual(self.model_calls, [])
        self.assertIsNone(state.result)

    async def test_invalid_stored_data_returns_missing_inputs(self):
        self.get_trip.return_value = trip_record(latitude=None)
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "needs_input")
        self.assertIn("latitude", state.missing_inputs)
        self.assertEqual(self.model_calls, [])
        self.get_items.assert_not_awaited()

    async def test_ownership_failure_does_not_load_wardrobe(self):
        self.get_trip.side_effect = TripNotFound()
        self.set_model([valid_draft()])
        with self.assertRaises(TripNotFound):
            await self.run_graph()
        self.get_items.assert_not_awaited()
        self.assertEqual(self.model_calls, [])

    async def test_caller_cannot_inject_wardrobe_or_result(self):
        self.set_model([valid_draft()])
        output = await packing_agent.ainvoke(
            {
                "trip_id": 1,
                "status": "complete",
                "wardrobe": [],
                "repair_attempts": 999,
            },
            context=self.context,
        )
        self.assertEqual(output["repair_attempts"], 0)
        self.assertEqual(len(output["wardrobe"]), len(wardrobe()))

    async def test_wear_history_reaches_state_and_prompt(self):
        self.get_outfits.return_value = [
            SimpleNamespace(
                id=1,
                is_favorite=True,
                clothing_items=[SimpleNamespace(id=i) for i in (1, 4, 5)],
                calendar_entries=[SimpleNamespace(calendar_date=date(2025, 11, 7))],
            )
        ]
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.get_outfits.assert_awaited_once_with(user_id=self.user_id)
        self.assertEqual(state.preferred_outfits[0].item_ids, [1, 4, 5])
        self.assertEqual(state.preferred_outfits[0].seasonal_wear_score, 1.0)
        payload = json.loads(self.model_calls[0][1].content)
        self.assertEqual(payload["preferred_outfits"][0]["wear_count"], 1)

    async def test_inactive_clothes_are_filtered_and_shortage_is_partial(self):
        self.get_items.return_value[1].status = ClothingStatus.RETIRED
        self.get_items.return_value[2].status = ClothingStatus.DONATED
        draft = valid_draft()
        draft.items = [i for i in draft.items if i.item_id not in (2, 3)]
        self.set_model([draft])
        state = await self.run_graph()
        self.assertEqual(state.status, "partial")
        self.assertEqual(len(self.model_calls), 1)
        unmet = state.result.unmet_requirements[0]
        self.assertEqual(unmet.requirement_id, "everyday_outfits")
        # User-facing text: the need and a tip, not the validator's coverage count.
        self.assertNotIn("covers", unmet.explanation)
        self.assertIn("tops and bottoms", unmet.suggestion)
        self.assertEqual(len(state.wardrobe), len(wardrobe()) - 2)

    async def test_repair_receives_findings_and_replaces_draft(self):
        invalid = valid_draft()
        invalid.items[0].item_id = 999
        self.set_model([invalid, valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "complete")
        self.assertEqual(state.repair_attempts, 1)
        self.assertEqual(len(state.draft.items), len(valid_draft().items))
        repair_payload = json.loads(self.model_calls[1][-1].content)
        self.assertIn(
            "unknown_item",
            {issue["code"] for issue in repair_payload["validation"]["issues"]},
        )

    async def test_exhausted_repairs_end_without_public_result(self):
        invalid = valid_draft()
        invalid.items[0].item_id = 999
        self.set_model([invalid])
        state = await self.run_graph()
        self.assertEqual(state.status, "failed")
        self.assertEqual(state.repair_attempts, 2)
        self.assertEqual(len(self.model_calls), 3)
        self.assertIsNone(state.result)

    async def test_malformed_output_can_be_repaired(self):
        self.set_model([{"items": "bad"}, valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "complete")
        self.assertEqual(state.repair_attempts, 1)

    async def test_parser_value_error_enters_repair_loop(self):
        self.set_model(
            [ValueError("Response contains no parsed output"), valid_draft()]
        )
        state = await self.run_graph()
        self.assertEqual(state.status, "complete")
        self.assertEqual(state.repair_attempts, 1)

    async def test_api_failure_skips_repair_loop(self):
        self.set_model(
            [APIConnectionError(request=httpx.Request("POST", "https://example.test"))]
        )
        state = await self.run_graph()
        self.assertEqual(state.status, "failed")
        self.assertEqual(len(self.model_calls), 1)
        self.assertIsNone(state.result)

    async def test_missing_weather_is_partial(self):
        self.get_trip.return_value = trip_record(
            arrival_date=date(2027, 1, 1), departure_date=date(2027, 1, 3)
        )
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "partial")
        self.assertEqual(len(state.result.weather_missing_dates), 3)
        self.assertTrue(all(is_archive(request) for request in self.http_calls))

    async def test_far_future_trip_completes_with_typical_weather(self):
        self.archive_available = True
        self.get_trip.return_value = trip_record(
            arrival_date=date(2027, 1, 1), departure_date=date(2027, 1, 3)
        )
        self.set_model([valid_draft()])
        state = await self.run_graph()
        self.assertEqual(state.status, "complete")
        self.assertEqual(state.result.weather_missing_dates, [])
        self.assertTrue(
            any("typical conditions" in note for note in state.result.assumptions)
        )


class StructuredOutputTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_adapter_builds_responses_request_and_parses_draft(self):
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(
                200,
                json={
                    "id": "resp_test",
                    "object": "response",
                    "created_at": 1,
                    "model": "gpt-6-luna",
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "id": "msg_test",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": valid_draft().model_dump_json(),
                                    "annotations": [],
                                }
                            ],
                        }
                    ],
                    "parallel_tool_calls": True,
                    "tool_choice": "auto",
                    "tools": [],
                    "usage": {
                        "input_tokens": 100,
                        "output_tokens": 200,
                        "total_tokens": 300,
                        "input_tokens_details": {"cached_tokens": 0},
                        "output_tokens_details": {"reasoning_tokens": 0},
                    },
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            model = ChatOpenAI(
                model="gpt-6-luna",
                api_key="test-placeholder",
                http_async_client=client,
                use_responses_api=True,
                reasoning={"effort": "low"},
                max_completion_tokens=4096,
            ).with_structured_output(PackingDraft, method="json_schema")
            result = await model.ainvoke("Produce the fixture packing draft")
        self.assertIsInstance(result, PackingDraft)
        self.assertEqual(result, valid_draft())
        payload = requests[0]
        self.assertEqual(payload["max_output_tokens"], 4096)
        self.assertEqual(payload["reasoning"]["effort"], "low")
        self.assertEqual(payload["text"]["format"]["type"], "json_schema")
        self.assertIn(
            "category",
            payload["text"]["format"]["schema"]["$defs"]["UntrackedEssential"][
                "required"
            ],
        )
