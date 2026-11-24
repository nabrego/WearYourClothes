import enum


class ClothingCategory(str, enum.Enum):
    TOP = "top"
    BOTTOM = "bottom"
    OUTERWEAR = "outerwear"
    DRESSES = "dresses"
    FOOTWEAR = "footwear"
    ACCESSORY = "accessory"


class ClothingType(str, enum.Enum):
    # Tops
    SHORT_SLEEVE_T_SHIRT = "short_sleeve_t_shirt"
    LONG_SLEEVE_T_SHIRT = "long_sleeve_t_shirt"
    BUTTON_UP_SHIRT = "button_up_shirt"
    POLO_SHIRT = "polo_shirt"
    TANK_TOP = "tank_top"
    SWEATER = "sweater"
    CARDIGAN = "cardigan"
    BLOUSE = "blouse"

    # Bottoms
    JEANS = "jeans"
    TROUSERS = "trousers"
    CARGO_PANTS = "cargo_pants"
    SHORTS = "shorts"
    SWEATPANTS = "sweatpants"
    SKIRT = "skirt"

    # Outerwear
    JACKET = "jacket"
    PUFFER_JACKET = "puffer_jacket"
    RAIN_JACKET = "rain_jacket"
    COAT = "coat"
    BLAZER = "blazer"
    HOODIE = "hoodie"
    VEST = "vest"

    # Dresses
    DRESS = "dress"
    COCKTAIL_DRESS = "cocktail_dress"
    SUNDRESS = "sundress"
    SWEATER_DRESS = "sweater_dress"

    # Footwear
    SANDALS = "sandals"
    SNEAKERS = "sneakers"
    HEELS = "heels"
    CASUAL_BOOTS = "casual_boots"
    HIKING_BOOTS = "hiking_boots"
    WINTER_BOOTS = "winter_boots"
    RAIN_BOOTS = "rain_boots"
    LOAFERS = "loafers"
    OXFORD_SHOES = "oxford_shoes"
    HIKING_SHOES = "hiking_shoes"

    # Accessories
    BELT = "belt"
    HAT = "hat"
    BASEBALL_CAP = "baseball_cap"
    SUNHAT = "sunhat"
    BEANIE = "beanie"
    SCARF = "scarf"
    GLOVES = "gloves"
    TIE = "tie"
    BOW_TIE = "bow_tie"
    SUNGLASSES = "sunglasses"
    GLASSES = "glasses"
    WATCH = "watch"
    BRACELET = "bracelet"
    NECKLACE = "necklace"
    EARRINGS = "earrings"
    RING = "ring"


TYPE_CATEGORY: dict[ClothingType, ClothingCategory] = {
    ClothingType.SHORT_SLEEVE_T_SHIRT: ClothingCategory.TOP,
    ClothingType.LONG_SLEEVE_T_SHIRT: ClothingCategory.TOP,
    ClothingType.BUTTON_UP_SHIRT: ClothingCategory.TOP,
    ClothingType.POLO_SHIRT: ClothingCategory.TOP,
    ClothingType.TANK_TOP: ClothingCategory.TOP,
    ClothingType.SWEATER: ClothingCategory.TOP,
    ClothingType.CARDIGAN: ClothingCategory.TOP,
    ClothingType.BLOUSE: ClothingCategory.TOP,
    ClothingType.JEANS: ClothingCategory.BOTTOM,
    ClothingType.TROUSERS: ClothingCategory.BOTTOM,
    ClothingType.CARGO_PANTS: ClothingCategory.BOTTOM,
    ClothingType.SHORTS: ClothingCategory.BOTTOM,
    ClothingType.SWEATPANTS: ClothingCategory.BOTTOM,
    ClothingType.SKIRT: ClothingCategory.BOTTOM,
    ClothingType.JACKET: ClothingCategory.OUTERWEAR,
    ClothingType.PUFFER_JACKET: ClothingCategory.OUTERWEAR,
    ClothingType.RAIN_JACKET: ClothingCategory.OUTERWEAR,
    ClothingType.COAT: ClothingCategory.OUTERWEAR,
    ClothingType.BLAZER: ClothingCategory.OUTERWEAR,
    ClothingType.HOODIE: ClothingCategory.OUTERWEAR,
    ClothingType.VEST: ClothingCategory.OUTERWEAR,
    ClothingType.DRESS: ClothingCategory.DRESSES,
    ClothingType.COCKTAIL_DRESS: ClothingCategory.DRESSES,
    ClothingType.SUNDRESS: ClothingCategory.DRESSES,
    ClothingType.SWEATER_DRESS: ClothingCategory.DRESSES,
    ClothingType.SANDALS: ClothingCategory.FOOTWEAR,
    ClothingType.SNEAKERS: ClothingCategory.FOOTWEAR,
    ClothingType.HEELS: ClothingCategory.FOOTWEAR,
    ClothingType.CASUAL_BOOTS: ClothingCategory.FOOTWEAR,
    ClothingType.HIKING_BOOTS: ClothingCategory.FOOTWEAR,
    ClothingType.WINTER_BOOTS: ClothingCategory.FOOTWEAR,
    ClothingType.RAIN_BOOTS: ClothingCategory.FOOTWEAR,
    ClothingType.LOAFERS: ClothingCategory.FOOTWEAR,
    ClothingType.OXFORD_SHOES: ClothingCategory.FOOTWEAR,
    ClothingType.HIKING_SHOES: ClothingCategory.FOOTWEAR,
    ClothingType.BELT: ClothingCategory.ACCESSORY,
    ClothingType.HAT: ClothingCategory.ACCESSORY,
    ClothingType.BASEBALL_CAP: ClothingCategory.ACCESSORY,
    ClothingType.SUNHAT: ClothingCategory.ACCESSORY,
    ClothingType.BEANIE: ClothingCategory.ACCESSORY,
    ClothingType.SCARF: ClothingCategory.ACCESSORY,
    ClothingType.GLOVES: ClothingCategory.ACCESSORY,
    ClothingType.TIE: ClothingCategory.ACCESSORY,
    ClothingType.BOW_TIE: ClothingCategory.ACCESSORY,
    ClothingType.SUNGLASSES: ClothingCategory.ACCESSORY,
    ClothingType.GLASSES: ClothingCategory.ACCESSORY,
    ClothingType.WATCH: ClothingCategory.ACCESSORY,
    ClothingType.BRACELET: ClothingCategory.ACCESSORY,
    ClothingType.NECKLACE: ClothingCategory.ACCESSORY,
    ClothingType.EARRINGS: ClothingCategory.ACCESSORY,
    ClothingType.RING: ClothingCategory.ACCESSORY,
}


class WarmthLevel(str, enum.Enum):
    LIGHT = "light"
    MEDIUM = "medium"
    HEAVY = "heavy"


class Formality(str, enum.Enum):
    CASUAL = "casual"
    ATHLETIC = "athletic"
    BUSINESS = "business"
    FORMAL = "formal"


class ClothingStatus(str, enum.Enum):
    ACTIVE = "active"
    SOLD = "sold"
    DONATED = "donated"
    DISCARDED = "discarded"
