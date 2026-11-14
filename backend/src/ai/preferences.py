"""Deterministic wear-history summaries that steer, but never override, packing rules.

Wears are weighted by how close their day of the year falls to the trip, so outfits
worn in the same season count most. History and trip are assumed to share a
hemisphere: no home location is recorded to correct for crossing the equator.
"""

from collections import Counter
from datetime import date, timedelta

from src.ai.policy import POLICY
from src.ai.utils.snapshots import (
    OutfitHistorySnapshot,
    OutfitPreference,
    TripSnapshot,
    WardrobeItemSnapshot,
)

DAYS_PER_YEAR = 365
HALF_YEAR = DAYS_PER_YEAR // 2


def _day_of_year(day: date) -> int:
    # Map onto a non-leap year (Feb 29 -> Feb 28) so leap years don't shift dates.
    leap_day = day.month == 2 and day.day == 29
    return date(2001, day.month, 28 if leap_day else day.day).timetuple().tm_yday


def seasonal_weight(worn_on: date, trip: TripSnapshot) -> float:
    """1.0 for a wear within the trip's calendar window, down to the off-season floor."""
    trip_days = {
        _day_of_year(trip.arrival_date + timedelta(days=offset))
        for offset in range(trip.duration_days)
    }
    worn = _day_of_year(worn_on)
    distance = min(
        min(abs(worn - day), DAYS_PER_YEAR - abs(worn - day)) for day in trip_days
    )
    if distance <= POLICY.same_season_days:
        return 1.0
    span = HALF_YEAR - POLICY.same_season_days
    fraction = min(distance - POLICY.same_season_days, span) / span
    return round(1 - (1 - POLICY.off_season_weight) * fraction, 3)


def summarize_wear_history(
    history: list[OutfitHistorySnapshot],
    wardrobe: list[WardrobeItemSnapshot],
    trip: TripSnapshot,
) -> tuple[list[WardrobeItemSnapshot], list[OutfitPreference]]:
    """Return the wardrobe with wear statistics and the user's top seasonal outfits.

    Only wears in the lookback window before arrival count, anchoring results to
    the trip rather than the clock. Outfits containing an inactive or unowned
    garment are dropped; their remaining garments still keep their own wears.
    """
    active = {item.id for item in wardrobe}
    window_start = trip.arrival_date - timedelta(days=POLICY.wear_lookback_days)
    item_wears: Counter[int] = Counter()
    item_scores: Counter[int] = Counter()
    outfits: list[OutfitPreference] = []

    for outfit in history:
        wears = [
            day for day in outfit.worn_dates if window_start <= day < trip.arrival_date
        ]
        score = round(sum(seasonal_weight(day, trip) for day in wears), 2)
        for item_id in set(outfit.item_ids) & active:
            item_wears[item_id] += len(wears)
            item_scores[item_id] += score
        if not set(outfit.item_ids) <= active or not (wears or outfit.is_favorite):
            continue
        outfits.append(
            OutfitPreference(
                item_ids=sorted(set(outfit.item_ids)),
                wear_count=len(wears),
                seasonal_wear_score=score,
                is_favorite=bool(outfit.is_favorite),
            )
        )

    outfits.sort(
        key=lambda o: (o.seasonal_wear_score, o.is_favorite, o.wear_count),
        reverse=True,
    )
    wardrobe = [
        item.model_copy(
            update={
                "wear_count": item_wears[item.id],
                "seasonal_wear_score": round(item_scores[item.id], 2),
            }
        )
        for item in wardrobe
    ]
    return wardrobe, outfits[: POLICY.max_preferred_outfits]
