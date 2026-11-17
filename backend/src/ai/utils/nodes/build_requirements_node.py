from collections import Counter
from collections.abc import Callable
from typing import Literal

from src.ai.policy import (
    ACTIVITY_CASUAL_TYPES,
    ESSENTIAL_NAMES,
    EVERYDAY_DRESSES,
    EVERYDAY_TOPS,
    FORMALITY_BY_DRESS_CODE,
    HIKING_FOOTWEAR,
    POLICY,
    WALKING_SHOES,
)
from src.ai.utils.schemas import PackingRequirement, PackingRequirements
from src.ai.utils.snapshots import WardrobeItemSnapshot
from src.ai.utils.state import PackingState
from src.clothing_items.constants import ClothingCategory as C
from src.clothing_items.constants import ClothingType as T
from src.clothing_items.constants import Formality as F
from src.clothing_items.constants import WarmthLevel as W
from src.trips.constants import ActivityType as A
from src.trips.constants import DressCode


def build_requirements_node(state: PackingState):
    if state.trip is None or state.wardrobe is None or state.weather is None:
        raise ValueError(
            "Trip, wardrobe and weather must be loaded before requirements"
        )
    trip, wardrobe = state.trip, state.wardrobe
    interval = trip.duration_days
    assumptions = [
        "Arrival and departure both count as clothing days; the travel outfit is included once.",
        f"Prefer one fresh everyday top or dress per day; plan one bottom per {POLICY.bottom_wears:g} clothing days.",
        "Socks and underwear are changed daily, and one sleepwear set is planned.",
        "Event clothing can also cover everyday needs when its metadata is suitable.",
    ]
    if trip.laundry_available and trip.laundry_interval_days:
        interval = min(interval, trip.laundry_interval_days)
        assumptions.append(
            f"Laundry is completed every {trip.laundry_interval_days} days, with clothes clean and dry before the next day; selected clothes are assumed washable."
        )
    else:
        assumptions.append(
            "No laundry reduction is applied because no usable laundry schedule was supplied."
        )

    requirements: list[PackingRequirement] = []
    warnings = list(state.warnings)

    def add(
        id: str,
        description: str,
        category: str,
        quantity: int = 1,
        *,
        predicate: Callable[[WardrobeItemSnapshot], bool] | None = None,
        coverage: Literal["items", "everyday_outfits", "event_outfit"] = "items",
        event_ids: list[int] | None = None,
        untracked: bool = False,
    ) -> None:
        requirements.append(
            PackingRequirement(
                id=id,
                description=description,
                category=category,
                quantity=quantity,
                eligible_item_ids=[
                    item.id for item in wardrobe if predicate and predicate(item)
                ],
                coverage=coverage,
                event_ids=event_ids or [],
                allow_untracked=untracked,
            )
        )

    add(
        "everyday_outfits",
        f"Cover {interval} clothing days between washes, preferring a fresh top each day.",
        "everyday_outfit",
        interval,
        coverage="everyday_outfits",
        predicate=lambda item: (
            (
                item.clothing_type in EVERYDAY_TOPS
                or item.clothing_type in EVERYDAY_DRESSES
                or item.category == C.BOTTOM
            )
            and item.formality in (None, F.CASUAL, F.BUSINESS)
        ),
    )
    for category in ("underwear", "socks", "sleepwear"):
        add(
            category,
            ESSENTIAL_NAMES[category],
            category,
            quantity=1 if category == "sleepwear" else interval,
            untracked=True,
        )
    nights = trip.duration_days - 1
    shoe_pairs = (
        1 if nights <= POLICY.short_trip_max_nights else POLICY.long_trip_shoe_pairs
    )
    assumptions.append(
        f"{shoe_pairs} pair{'s' if shoe_pairs > 1 else ''} of everyday shoes for "
        f"{nights} night{'s' if nights != 1 else ''}"
        + (
            ", so pairs can rest and one can dry; one pair is worn while traveling."
            if shoe_pairs > 1
            else "; the pair is worn while traveling."
        )
    )
    add(
        "everyday_footwear",
        "Everyday shoes" if shoe_pairs > 1 else "One pair of everyday shoes",
        "footwear",
        shoe_pairs,
        predicate=lambda item: item.clothing_type in WALKING_SHOES,
    )

    days = state.weather.daily
    lows_by_date = {
        day.date: day.temperature_min_c
        for day in days
        if day.temperature_min_c is not None
    }
    estimated = [day.date for day in days if day.source_kind == "seasonal_estimate"]
    if estimated:
        assumptions.append(
            f"Weather for {len(estimated)} of {trip.duration_days} trip days is beyond the forecast "
            "window, so it uses typical conditions observed at the destination on those dates "
            "in recent years. Check the forecast again closer to the trip."
        )
    lows = [day.temperature_min_c for day in days if day.temperature_min_c is not None]
    highs = [day.temperature_max_c for day in days if day.temperature_max_c is not None]
    windy = any(
        day.wind_speed_max_kmh is not None
        and day.wind_speed_max_kmh >= POLICY.wind_layer_kmh
        for day in days
    )
    if lows and min(lows) < POLICY.heavy_layer_below_c:
        add(
            "cold_layer",
            "Heavy outer layer for forecast cold conditions",
            "outerwear",
            predicate=lambda item: (
                item.category == C.OUTERWEAR and item.warmth_level == W.HEAVY
            ),
        )
    elif (lows and min(lows) < POLICY.layer_below_c) or windy:
        add(
            "warm_layer",
            "A layer for cool or windy forecast conditions",
            "layer",
            predicate=lambda item: (
                (
                    item.category == C.OUTERWEAR
                    or item.clothing_type in {T.SWEATER, T.CARDIGAN}
                )
                and item.warmth_level in {W.MEDIUM, W.HEAVY}
            ),
        )
    if any(
        (
            day.precipitation_probability_percent is not None
            and day.precipitation_probability_percent >= POLICY.rain_probability_percent
        )
        or (
            day.precipitation_mm is not None
            and day.precipitation_mm >= POLICY.rain_amount_mm
        )
        for day in days
    ):
        add(
            "rain_protection",
            "Rain protection for forecast precipitation",
            "rain_protection",
            predicate=lambda item: item.clothing_type == T.RAIN_JACKET,
        )
    if highs and max(highs) >= POLICY.sun_protection_above_c:
        add(
            "sun_hat",
            "A sun hat for forecast hot conditions",
            "sun_protection",
            predicate=lambda item: (
                item.clothing_type in {T.SUNHAT, T.BASEBALL_CAP, T.HAT}
            ),
        )

    for event in trip.events:
        activity_types = ACTIVITY_CASUAL_TYPES.get(event.activity_type)
        formalities = (
            FORMALITY_BY_DRESS_CODE.get(event.dress_code)
            if event.dress_code is not None and activity_types is None
            else None
        )
        if activity_types is not None and event.dress_code not in {
            None,
            DressCode.CASUAL,
        }:
            warnings.append(
                f"The dress code for '{event.name}' was not applied; clothing for "
                f"{event.activity_type.value} is chosen by the activity."
            )
        if formalities is None and activity_types is None:
            if event.activity_type == A.FORMAL_EVENT:
                formalities = {F.FORMAL}
            elif event.activity_type == A.BUSINESS:
                formalities = {F.BUSINESS, F.FORMAL}
        if event.dress_code in {
            DressCode.BLACK_TIE,
            DressCode.WHITE_TIE,
            DressCode.OTHER,
        }:
            warnings.append(
                f"Exact dress-code compliance for '{event.name}' cannot be verified from current garment metadata."
            )
        if event.activity_type == A.SWIMMING:
            add(
                f"event_{event.id}_swimwear",
                "Swimwear for the swimming event",
                "swimwear",
                event_ids=[event.id],
                untracked=True,
            )
            continue
        candidates = [
            item for item in wardrobe if item.category in {C.TOP, C.BOTTOM, C.DRESSES}
        ]
        if formalities:
            candidates = [item for item in candidates if item.formality in formalities]
        if activity_types is not None:
            candidates = [
                item
                for item in candidates
                if item.category in {C.TOP, C.BOTTOM}
                and (
                    item.formality == F.ATHLETIC
                    or (
                        item.formality in {None, F.CASUAL}
                        and item.clothing_type in activity_types
                    )
                )
            ]
        candidate_ids = {item.id for item in candidates}
        add(
            f"event_{event.id}_outfit",
            f"An outfit for {event.name}"
            + (
                "; prefer athletic garments, then warmth suited to the day"
                if activity_types is not None
                else ""
            ),
            "event_outfit",
            coverage="event_outfit",
            event_ids=[event.id],
            predicate=lambda item, ids=candidate_ids: item.id in ids,
        )
        if event.activity_type == A.HIKING:
            shoe_types = HIKING_FOOTWEAR
            add(
                f"event_{event.id}_gear",
                "Basic day-hike essentials; verify activity-specific equipment",
                "hiking_gear",
                event_ids=[event.id],
                untracked=True,
            )
            # On a dated hike, use that day's low; otherwise the coldest trip day.
            event_low = (
                lows_by_date.get(event.event_date)
                if event.event_date is not None
                else min(lows_by_date.values(), default=None)
            )
            if event_low is not None and event_low < POLICY.heavy_layer_below_c:
                # Separate from the hiking-footwear requirement, so light trail shoes
                # still get packed while the missing warmth is reported as a shortage.
                add(
                    f"event_{event.id}_warm_footwear",
                    f"Insulated hiking footwear for {event.name}, with an expected "
                    f"low of {event_low:.0f}°C; consider getting a warm pair if none is owned",
                    "footwear",
                    event_ids=[event.id],
                    predicate=lambda item: (
                        item.clothing_type in HIKING_FOOTWEAR
                        and item.warmth_level in {W.MEDIUM, W.HEAVY}
                    ),
                )
        elif event.activity_type == A.WORKOUT:
            shoe_types = {T.SNEAKERS}
        elif formalities and F.CASUAL not in formalities:
            shoe_types = {T.HEELS, T.OXFORD_SHOES, T.LOAFERS}
        else:
            shoe_types = WALKING_SHOES
        add(
            f"event_{event.id}_footwear",
            f"Footwear for {event.name}",
            "footwear",
            event_ids=[event.id],
            predicate=lambda item, types=shoe_types, forms=formalities: (
                item.clothing_type in types and (not forms or item.formality in forms)
            ),
        )

    bag_counts = Counter(bag.bag_type.value for bag in trip.bags)
    luggage = ", ".join(f"{count} {kind}" for kind, count in sorted(bag_counts.items()))
    requirements_model = PackingRequirements(
        requirements=requirements,
        assumptions=assumptions,
        luggage_guidance=(
            f"Available bags: {luggage}. Favor versatile items and avoid duplicates. "
            "Bag types do not establish weight or volume limits; do not claim the list fits."
        ),
    )
    return {
        "requirements": requirements_model,
        "assumptions": assumptions,
        "warnings": warnings,
    }
