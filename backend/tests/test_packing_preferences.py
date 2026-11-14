import json
import unittest
from datetime import date, timedelta

from test_packing_agent import item, planning_state, trip_record

from src.ai.policy import POLICY
from src.ai.preferences import seasonal_weight, summarize_wear_history
from src.ai.prompts import draft_messages
from src.ai.utils.snapshots import OutfitHistorySnapshot, TripSnapshot
from src.evals.packing import evaluators as e


def july_trip(**changes):
    dates = {"arrival_date": date(2026, 7, 10), "departure_date": date(2026, 7, 12)}
    return TripSnapshot.model_validate(trip_record(**(dates | changes)))


def history(id, item_ids, worn_dates, is_favorite=False):
    return OutfitHistorySnapshot(
        id=id, item_ids=item_ids, worn_dates=worn_dates, is_favorite=is_favorite
    )


class SeasonalWeightTests(unittest.TestCase):
    def test_same_season_counts_fully_and_opposite_season_least(self):
        trip = july_trip()
        self.assertEqual(seasonal_weight(date(2025, 7, 11), trip), 1.0)
        self.assertEqual(seasonal_weight(date(2025, 8, 9), trip), 1.0)
        self.assertAlmostEqual(
            seasonal_weight(date(2026, 1, 10), trip),
            POLICY.off_season_weight,
            delta=0.01,
        )
        spring = seasonal_weight(date(2026, 4, 10), trip)
        self.assertGreater(spring, POLICY.off_season_weight)
        self.assertLess(spring, 1.0)

    def test_distance_wraps_around_new_year(self):
        trip = july_trip(
            arrival_date=date(2026, 12, 30),
            departure_date=date(2026, 12, 31),
            duration_days=2,
        )
        self.assertEqual(seasonal_weight(date(2025, 1, 15), trip), 1.0)

    def test_leap_day_is_treated_as_february_28(self):
        trip = july_trip(
            arrival_date=date(2027, 2, 28),
            departure_date=date(2027, 2, 28),
            duration_days=1,
        )
        self.assertEqual(seasonal_weight(date(2024, 2, 29), trip), 1.0)


class SummarizeWearHistoryTests(unittest.TestCase):
    def setUp(self):
        self.trip = july_trip()
        self.wardrobe = [
            item(1),
            item(2),
            item(4, "bottom", "jeans"),
            item(10, "bottom", "trousers"),
            item(5, "footwear", "sneakers"),
        ]

    def test_in_season_outfit_outranks_more_worn_off_season_outfit(self):
        summer = [date(2025, 7, 1) + timedelta(days=i) for i in range(4)]
        winter = [date(2026, 1, 1) + timedelta(days=i) for i in range(10)]
        wardrobe, outfits = summarize_wear_history(
            [history(1, [2, 10, 5], winter), history(2, [1, 4, 5], summer)],
            self.wardrobe,
            self.trip,
        )
        self.assertEqual([o.item_ids for o in outfits], [[1, 4, 5], [2, 5, 10]])
        self.assertEqual(outfits[1].wear_count, 10)
        self.assertLess(outfits[1].seasonal_wear_score, outfits[0].seasonal_wear_score)
        stats = {i.id: (i.wear_count, i.seasonal_wear_score) for i in wardrobe}
        self.assertEqual(stats[1], (4, 4.0))
        self.assertEqual(stats[5][0], 14)

    def test_wears_outside_window_or_after_arrival_are_ignored(self):
        too_old = self.trip.arrival_date - timedelta(days=POLICY.wear_lookback_days + 1)
        wardrobe, outfits = summarize_wear_history(
            [history(1, [1, 4, 5], [too_old, self.trip.arrival_date])],
            self.wardrobe,
            self.trip,
        )
        self.assertEqual(outfits, [])
        self.assertTrue(all(i.wear_count == 0 for i in wardrobe))

    def test_unworn_favorite_is_kept_but_inactive_items_drop_the_outfit(self):
        worn = [date(2025, 7, 5)]
        wardrobe, outfits = summarize_wear_history(
            [history(1, [1, 4, 5], [], is_favorite=True), history(2, [2, 99], worn)],
            self.wardrobe,
            self.trip,
        )
        self.assertEqual([o.item_ids for o in outfits], [[1, 4, 5]])
        self.assertTrue(outfits[0].is_favorite)
        # The active garment from the dropped outfit keeps its own wear.
        self.assertEqual({i.id: i.wear_count for i in wardrobe}[2], 1)

    def test_outfit_list_is_capped(self):
        worn = [date(2025, 7, 5)]
        many = [history(i, [1, 4, 5], worn) for i in range(1, 30)]
        _, outfits = summarize_wear_history(many, self.wardrobe, self.trip)
        self.assertEqual(len(outfits), POLICY.max_preferred_outfits)

    def test_no_history_leaves_wardrobe_unchanged(self):
        wardrobe, outfits = summarize_wear_history([], self.wardrobe, self.trip)
        self.assertEqual(wardrobe, self.wardrobe)
        self.assertEqual(outfits, [])


class PromptTests(unittest.TestCase):
    def test_payload_includes_wear_statistics_and_outfits(self):
        state = planning_state()
        wardrobe, outfits = summarize_wear_history(
            [history(1, [1, 4, 5], [date(2025, 11, 7)])], state.wardrobe, state.trip
        )
        state = state.model_copy(
            update={"wardrobe": wardrobe, "preferred_outfits": outfits}
        )
        payload = json.loads(draft_messages(state)[1].content)
        self.assertEqual(payload["preferred_outfits"][0]["item_ids"], [1, 4, 5])
        top = next(i for i in payload["wardrobe"] if i["id"] == 1)
        self.assertEqual(top["wear_count"], 1)
        self.assertIn("seasonal_wear_score", top)


class SeasonalPreferenceEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.ref = {
            "expected_status": "complete",
            "preferred_item_ids": [1, 2],
            "off_season_item_ids": [3],
        }

    def outputs(self, ids):
        return {"result": {"items": [{"item_id": i} for i in ids]}}

    def test_scores_packed_preferences_and_avoided_off_season(self):
        self.assertEqual(
            e.seasonal_preference(self.outputs([1, 2]), self.ref)["score"], 1
        )
        self.assertAlmostEqual(
            e.seasonal_preference(self.outputs([1, 3]), self.ref)["score"], 1 / 3
        )

    def test_not_applicable_without_reference(self):
        ref = {"expected_status": "complete"}
        self.assertIsNone(e.seasonal_preference(self.outputs([1]), ref)["score"])


if __name__ == "__main__":
    unittest.main()
