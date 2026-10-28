import unittest

from src.evals.packing import evaluators as e


class PackingEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.inputs = {
            "wardrobe": [
                {
                    "id": 1,
                    "category": "top",
                    "clothing_type": "short_sleeve_t_shirt",
                    "formality": "casual",
                },
                {
                    "id": 2,
                    "category": "bottom",
                    "clothing_type": "jeans",
                    "formality": "casual",
                },
            ],
            "trip": {"bags": [{"id": 1}]},
        }
        self.ref = {
            "expected_status": "partial",
            "expected_missing_inputs": [],
            "expected_unmet_requirement_ids": ["everyday_outfits"],
            "expected_weather_missing_dates": [],
            "everyday_clothing_days": 3,
            "essential_quantities": {"socks": 3},
        }
        self.out = {
            "status": "partial",
            "missing_inputs": [],
            "repair_attempts": 0,
            "result": {
                "items": [
                    {"item_id": i, "placement": {"kind": "bag", "bag_id": 1}}
                    for i in (1, 2)
                ],
                "essentials": [
                    {
                        "category": "socks",
                        "quantity": 3,
                        "placement": {"kind": "bag", "bag_id": 1},
                    }
                ],
                "unmet_requirements": [{"requirement_id": "everyday_outfits"}],
                "weather_missing_dates": [],
            },
        }

    def recommendation_scores(self):
        return [
            e.valid_item_references(self.inputs, self.out, self.ref),
            e.clothing_coverage(self.inputs, self.out, self.ref),
            e.bag_references(self.inputs, self.out, self.ref),
            e.correct_shortages(self.out, self.ref),
            e.weather_disclosure(self.out, self.ref),
            e.essential_quantities(self.out, self.ref),
        ]

    def test_legitimate_shortage_has_reduced_coverage(self):
        self.assertAlmostEqual(
            e.clothing_coverage(self.inputs, self.out, self.ref)["score"], 1 / 3
        )
        self.assertTrue(e.correct_shortages(self.out, self.ref)["score"])
        self.assertTrue(e.essential_quantities(self.out, self.ref)["score"])
        self.assertTrue(e.bag_references(self.inputs, self.out, self.ref)["score"])
        self.assertTrue(e.weather_disclosure(self.out, self.ref)["score"])

    def test_missing_result_and_not_applicable(self):
        self.out["result"] = None
        self.assertTrue(all(r["score"] is False for r in self.recommendation_scores()))
        for status in ("needs_input", "failed"):
            self.ref["expected_status"] = status
            self.assertTrue(
                all(r["score"] is None for r in self.recommendation_scores())
            )
        self.assertEqual(
            e.correct_shortages(self.out, self.ref)["key"], "correct_shortages"
        )

    def test_output_contract(self):
        self.ref.update(expected_status="needs_input", expected_missing_inputs=["bags"])
        self.assertFalse(e.output_contract(self.out, self.ref)["score"])
        self.out.update(status="needs_input", result=None, missing_inputs=["bags"])
        self.assertTrue(e.output_contract(self.out, self.ref)["score"])
        self.assertTrue(e.correct_status(self.out, self.ref)["score"])
        self.out["missing_inputs"] = []
        self.assertFalse(e.output_contract(self.out, self.ref)["score"])

    def test_duplicates_unknown_ids_and_no_bottom(self):
        self.out["result"]["items"] += [{"item_id": 1}, {"item_id": 999}]
        self.assertFalse(
            e.valid_item_references(self.inputs, self.out, self.ref)["score"]
        )
        self.assertAlmostEqual(
            e.clothing_coverage(self.inputs, self.out, self.ref)["score"], 1 / 3
        )
        self.out["result"]["items"] = [{"item_id": 1}]
        self.assertEqual(
            e.clothing_coverage(self.inputs, self.out, self.ref)["score"], 0
        )

    def test_dresses_and_formality(self):
        self.inputs["wardrobe"] = [
            {
                "id": 1,
                "category": "dresses",
                "clothing_type": "dress",
                "formality": "casual",
            }
        ]
        self.assertAlmostEqual(
            e.clothing_coverage(self.inputs, self.out, self.ref)["score"], 1 / 3
        )
        self.inputs["wardrobe"][0]["formality"] = "formal"
        self.assertEqual(
            e.clothing_coverage(self.inputs, self.out, self.ref)["score"], 0
        )
        self.ref["everyday_clothing_days"] = None
        self.assertIsNone(e.clothing_coverage(self.inputs, self.out, self.ref)["score"])

    def test_essentials(self):
        essential = self.out["result"]["essentials"][0]
        for quantity in (2, 4, 0, True):
            essential["quantity"] = quantity
            self.assertFalse(e.essential_quantities(self.out, self.ref)["score"])
        essential["quantity"] = 3
        self.out["result"]["essentials"].append(essential)
        self.assertFalse(e.essential_quantities(self.out, self.ref)["score"])
        self.out["result"]["essentials"] = []
        self.assertFalse(e.essential_quantities(self.out, self.ref)["score"])
        self.ref["essential_quantities"] = {}
        self.assertIsNone(e.essential_quantities(self.out, self.ref)["score"])

    def test_weather_dates_and_shortage_comments(self):
        self.ref["expected_weather_missing_dates"] = ["2026-11-02", "2026-11-03"]
        self.assertFalse(e.weather_disclosure(self.out, self.ref)["score"])
        self.out["result"]["weather_missing_dates"] = ["2026-11-03", "2026-11-02"]
        self.assertTrue(e.weather_disclosure(self.out, self.ref)["score"])
        self.out["result"]["unmet_requirements"] = []
        result = e.correct_shortages(self.out, self.ref)
        self.assertFalse(result["score"])
        self.assertIn("everyday_outfits", result["comment"])

    def test_placements(self):
        placement = self.out["result"]["items"][0]["placement"]
        for kind, bag_id in [("bag", 999), ("unassigned", None), ("worn", 1)]:
            placement.update(kind=kind, bag_id=bag_id)
            self.assertFalse(e.bag_references(self.inputs, self.out, self.ref)["score"])
        placement.update(kind="worn", bag_id=None)
        self.assertTrue(e.bag_references(self.inputs, self.out, self.ref)["score"])
        self.out["result"]["essentials"][0]["placement"] = placement
        self.assertFalse(e.bag_references(self.inputs, self.out, self.ref)["score"])

    def test_repair_metric(self):
        self.out.update(status="failed", repair_attempts=2)
        self.assertEqual(e.repair_count(self.out)["score"], 2)
        for count in (-1, None, "2", True):
            self.out["repair_attempts"] = count
            with self.assertRaises(ValueError):
                e.repair_count(self.out)
