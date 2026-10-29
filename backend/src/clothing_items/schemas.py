from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.clothing_items.constants import (
    ClothingCategory,
    ClothingStatus,
    ClothingType,
    Formality,
    WarmthLevel,
)


class ColorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(max_length=50)
    hex: str = Field(max_length=7)


class ClothingItemColorCreate(BaseModel):
    color_id: int = Field(gt=0)
    percent_coverage: int = Field(gt=0, le=100)


class ClothingItemColorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    color: ColorResponse
    percent_coverage: int = Field(ge=0, le=100)


class ClothingItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=100)
    image_id: UUID
    category: ClothingCategory
    clothing_type: ClothingType
    purchase_price: Decimal = Field(ge=0, max_digits=7, decimal_places=2)
    purchase_date: date
    warmth_level: WarmthLevel | None = None
    formality: Formality | None = None
    status: ClothingStatus | None = None
    colors: list[ClothingItemColorCreate] = Field(default_factory=list)


class ClothingItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=100)
    image_id: UUID | None = None
    category: ClothingCategory | None = None
    clothing_type: ClothingType | None = None
    purchase_price: Decimal | None = Field(
        default=None, ge=0, max_digits=7, decimal_places=2
    )
    purchase_date: date | None = None
    warmth_level: WarmthLevel | None = None
    formality: Formality | None = None
    status: ClothingStatus | None = None

    @field_validator("name", "image_id", "category", "clothing_type", "status")
    @classmethod
    def required_fields_cannot_be_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class ClothingItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(max_length=100)
    image_id: UUID
    category: ClothingCategory
    clothing_type: ClothingType
    purchase_price: Decimal | None = Field(
        default=None, ge=0, max_digits=7, decimal_places=2
    )
    purchase_date: date | None = None
    warmth_level: WarmthLevel | None = None
    formality: Formality | None = None
    status: ClothingStatus
    created_at: datetime
    updated_at: datetime
    colors: list[ClothingItemColorResponse] = Field(default_factory=list)
