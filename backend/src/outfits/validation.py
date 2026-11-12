from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, overload

from src.clothing_items.constants import ClothingCategory
from src.clothing_items.models import ClothingItem
from src.outfits.exceptions import InvalidOutfitComposition


@dataclass(frozen=True)
class CategoryLimit:
    minimum: int = 0
    maximum: int | None = None


class CategorizedItem(Protocol):
    @property
    def category(self) -> ClothingCategory: ...


OUTFIT_CATEGORY_LIMITS: dict[ClothingCategory, CategoryLimit] = {
    ClothingCategory.TOP: CategoryLimit(maximum=2),
    ClothingCategory.BOTTOM: CategoryLimit(maximum=1),
    ClothingCategory.OUTERWEAR: CategoryLimit(maximum=3),
    ClothingCategory.DRESSES: CategoryLimit(maximum=2),
    ClothingCategory.FOOTWEAR: CategoryLimit(minimum=1, maximum=1),
    ClothingCategory.ACCESSORY: CategoryLimit(maximum=10),
}


@overload
def validate_outfit_composition(clothing_items: Sequence[ClothingItem]) -> None: ...


@overload
def validate_outfit_composition(clothing_items: Sequence[CategorizedItem]) -> None: ...


def validate_outfit_composition(
    clothing_items: Sequence[ClothingItem] | Sequence[CategorizedItem],
) -> None:
    counts = Counter(item.category for item in clothing_items)
    violations: list[str] = []

    for category, limit in OUTFIT_CATEGORY_LIMITS.items():
        count = counts[category]

        if count < limit.minimum:
            violations.append(
                f"Outfit requires at least {limit.minimum} {category.value} item(s)."
            )

        if limit.maximum is not None and count > limit.maximum:
            violations.append(
                f"Outfit allows at most {limit.maximum} {category.value} item(s)."
            )

    has_dress = counts[ClothingCategory.DRESSES] >= 1
    has_top_and_bottom = (
        counts[ClothingCategory.TOP] >= 1 and counts[ClothingCategory.BOTTOM] >= 1
    )

    if not (has_dress or has_top_and_bottom):
        violations.append(
            "Outfit requires either a dress or at least one top and one bottom."
        )

    if violations:
        raise InvalidOutfitComposition(violations)
