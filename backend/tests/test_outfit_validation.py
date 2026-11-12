import unittest
from dataclasses import dataclass

from src.clothing_items.constants import ClothingCategory
from src.outfits.exceptions import InvalidOutfitComposition
from src.outfits.validation import validate_outfit_composition


@dataclass
class Item:
    category: ClothingCategory


def item(category: ClothingCategory) -> Item:
    return Item(category=category)


class OutfitValidationTests(unittest.TestCase):
    def test_top_bottom_and_footwear_is_valid(self):
        validate_outfit_composition(
            [
                item(ClothingCategory.TOP),
                item(ClothingCategory.BOTTOM),
                item(ClothingCategory.FOOTWEAR),
            ]
        )

    def test_dress_and_footwear_is_valid(self):
        validate_outfit_composition(
            [
                item(ClothingCategory.DRESSES),
                item(ClothingCategory.FOOTWEAR),
            ]
        )

    def test_dress_top_and_bottom_together_are_valid(self):
        validate_outfit_composition(
            [
                item(ClothingCategory.DRESSES),
                item(ClothingCategory.TOP),
                item(ClothingCategory.BOTTOM),
                item(ClothingCategory.FOOTWEAR),
            ]
        )

    def test_missing_base_outfit_is_invalid(self):
        with self.assertRaises(InvalidOutfitComposition) as raised:
            validate_outfit_composition([item(ClothingCategory.FOOTWEAR)])

        self.assertIn("top and one bottom", str(raised.exception.detail))

    def test_category_limits_are_enforced(self):
        cases = {
            "tops": [ClothingCategory.TOP] * 3
            + [ClothingCategory.BOTTOM, ClothingCategory.FOOTWEAR],
            "outerwear": [ClothingCategory.OUTERWEAR] * 4
            + [ClothingCategory.DRESSES, ClothingCategory.FOOTWEAR],
            "dresses": [ClothingCategory.DRESSES] * 3 + [ClothingCategory.FOOTWEAR],
            "bottoms": [ClothingCategory.TOP]
            + [ClothingCategory.BOTTOM] * 2
            + [ClothingCategory.FOOTWEAR],
            "footwear": [
                ClothingCategory.DRESSES,
                ClothingCategory.FOOTWEAR,
                ClothingCategory.FOOTWEAR,
            ],
            "accessories": [ClothingCategory.ACCESSORY] * 11
            + [ClothingCategory.DRESSES, ClothingCategory.FOOTWEAR],
        }

        for name, categories in cases.items():
            with self.subTest(name=name), self.assertRaises(InvalidOutfitComposition):
                validate_outfit_composition([item(category) for category in categories])

    def test_footwear_is_required(self):
        with self.assertRaises(InvalidOutfitComposition) as raised:
            validate_outfit_composition([item(ClothingCategory.DRESSES)])

        self.assertIn("footwear", str(raised.exception.detail))


if __name__ == "__main__":
    unittest.main()
