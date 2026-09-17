from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.clothing_items.constants import (
    ClothingCategory,
    ClothingStatus,
    ClothingType,
    Formality,
    WarmthLevel,
)


class ClothingItemCreate(BaseModel):
    name: str = Field(max_length=100)
    image_key: str = Field(max_length=512)
    category: ClothingCategory
    clothing_type: ClothingType
    purchase_price: Decimal = Field(ge=0, max_digits=7, decimal_places=2)
    purchase_date: date

class ClothingItemUpdate(BaseModel):
    name: str | None = Field(max_length=100)
    image_key: str | None = Field(max_length=512)
    category: ClothingCategory | None = None
    subcategory: str | None = None
    purchase_price: Decimal | None = Field(ge=0, max_digits=7, decimal_places=2)
    purchase_date: date | None = None
    warmth_level: WarmthLevel | None = None
    formality: Formality | None = None
    status: ClothingStatus | None = None

class ClothingItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(max_length=100)
    image_key: str = Field(max_length=512)
    category: ClothingCategory
    clothing_type: ClothingType
    purchase_price: Decimal | None = Field(ge=0, max_digits=7, decimal_places=2)
    purchase_date: date | None = None
    warmth_level: WarmthLevel | None = None
    formality: Formality | None = None
    status: ClothingStatus
    created_at: datetime
    updated_at: datetime
