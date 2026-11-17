"""Explicit MVP packing rules. These are product heuristics, not measured capacities."""

from dataclasses import dataclass

from src.clothing_items.constants import ClothingType as T
from src.clothing_items.constants import Formality as F
from src.trips.constants import ActivityType, DressCode


@dataclass(frozen=True)
class PackingPolicy:
    top_wears: int = 1
    # One bottom per 2.5 clothing days: bottoms needed = days / 2.5, rounded up.
    bottom_wears: float = 2.5
    dress_wears: int = 1
    # Trips up to this many nights need one pair of everyday shoes; longer, two.
    short_trip_max_nights: int = 3
    long_trip_shoe_pairs: int = 2
    layer_below_c: float = 15
    heavy_layer_below_c: float = 5
    rain_probability_percent: float = 40
    rain_amount_mm: float = 1
    wind_layer_kmh: float = 30
    sun_protection_above_c: float = 25
    # Wear history: two years gives every season at least two samples.
    wear_lookback_days: int = 730
    # Wears within this many calendar days of a trip day count fully; weight then
    # falls linearly to off_season_weight at the opposite point of the year.
    same_season_days: int = 30
    off_season_weight: float = 0.2
    max_preferred_outfits: int = 12


POLICY = PackingPolicy()
EVERYDAY_TOPS = {
    T.SHORT_SLEEVE_T_SHIRT,
    T.LONG_SLEEVE_T_SHIRT,
    T.BUTTON_UP_SHIRT,
    T.POLO_SHIRT,
    T.TANK_TOP,
    T.BLOUSE,
}
EVERYDAY_DRESSES = {T.DRESS, T.SUNDRESS, T.SWEATER_DRESS}
WALKING_SHOES = {
    T.SNEAKERS,
    T.HIKING_SHOES,
    T.HIKING_BOOTS,
    T.CASUAL_BOOTS,
    T.WINTER_BOOTS,
    T.RAIN_BOOTS,
    T.LOAFERS,
    T.SANDALS,
}
# Only footwear made for trails counts for a hike; casual or winter boots do not.
HIKING_FOOTWEAR = {T.HIKING_SHOES, T.HIKING_BOOTS}
# Activity clothing: any athletic top or bottom counts, and so do casual or
# unlabeled garments of these types. The activity, not the dress code, decides.
ACTIVITY_CASUAL_TYPES = {
    ActivityType.HIKING: {
        T.SHORT_SLEEVE_T_SHIRT,
        T.LONG_SLEEVE_T_SHIRT,
        T.TANK_TOP,
        T.SHORTS,
        T.CARGO_PANTS,
        T.SWEATPANTS,
    },
    ActivityType.WORKOUT: {
        T.SHORT_SLEEVE_T_SHIRT,
        T.TANK_TOP,
        T.SHORTS,
        T.SWEATPANTS,
    },
}
FORMALITY_BY_DRESS_CODE = {
    DressCode.CASUAL: {F.CASUAL},
    DressCode.SMART_CASUAL: {F.CASUAL, F.BUSINESS},
    DressCode.BUSINESS_CASUAL: {F.BUSINESS},
    DressCode.BUSINESS_FORMAL: {F.BUSINESS, F.FORMAL},
    DressCode.COCKTAIL: {F.FORMAL},
    DressCode.FORMAL: {F.FORMAL},
    DressCode.BLACK_TIE: {F.FORMAL},
    DressCode.WHITE_TIE: {F.FORMAL},
}
ESSENTIAL_NAMES = {
    "underwear": "Underwear",
    "socks": "Pairs of socks",
    "sleepwear": "Sleepwear set",
    "swimwear": "Swimwear",
    "hiking_gear": "Day-hike essentials (water, snacks, navigation)",
}
