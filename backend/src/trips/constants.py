import enum


class BagType(str, enum.Enum):
    PERSONAL_ITEM = "personal_item"
    CARRY_ON = "carry_on"
    CHECKED = "checked"
    OTHER = "other"


class ActivityType(str, enum.Enum):
    GENERAL = "general"
    WALKING = "walking"
    HIKING = "hiking"
    SWIMMING = "swimming"
    WORKOUT = "workout"
    BUSINESS = "business"
    FORMAL_EVENT = "formal_event"
    OTHER = "other"


class EventSetting(str, enum.Enum):
    INDOOR = "indoor"
    OUTDOOR = "outdoor"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class DressCode(str, enum.Enum):
    CASUAL = "casual"
    SMART_CASUAL = "smart_casual"
    BUSINESS_CASUAL = "business_casual"
    BUSINESS_FORMAL = "business_formal"
    COCKTAIL = "cocktail"
    FORMAL = "formal"
    BLACK_TIE = "black_tie"
    WHITE_TIE = "white_tie"
    OTHER = "other"
