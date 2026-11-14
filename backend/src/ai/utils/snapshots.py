"""Serializable inputs captured when a packing recommendation starts."""

from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.clothing_items.constants import (
    ClothingCategory,
    ClothingType,
    Formality,
    WarmthLevel,
)
from src.trips.constants import ActivityType, BagType, DressCode, EventSetting


class BagSnapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(gt=0)
    bag_type: BagType


class EventSnapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(gt=0)
    name: str = Field(max_length=100)
    event_date: date | None
    activity_type: ActivityType
    dress_code: DressCode | None
    setting: EventSetting
    notes: str | None


class TripSnapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(gt=0)
    name: str = Field(max_length=100)
    destination_name: str = Field(max_length=255)
    latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    timezone: str = Field(max_length=64)
    arrival_date: date
    departure_date: date
    duration_days: int = Field(gt=0)
    laundry_available: bool | None
    laundry_interval_days: int | None = Field(gt=0)
    notes: str | None
    bags: list[BagSnapshot]
    events: list[EventSnapshot]

    @model_validator(mode="after")
    def validate_trip(self) -> Self:
        if self.departure_date < self.arrival_date:
            raise ValueError("Departure date must be on or after arrival date")
        if self.duration_days != (self.departure_date - self.arrival_date).days + 1:
            raise ValueError("Duration must include both arrival and departure days")
        if (
            self.laundry_interval_days is not None
            and self.laundry_available is not True
        ):
            raise ValueError("Laundry interval requires laundry availability")
        if any(
            event.event_date is not None
            and not self.arrival_date <= event.event_date <= self.departure_date
            for event in self.events
        ):
            raise ValueError("Event dates must fall within the trip dates")
        return self


class WardrobeItemSnapshot(BaseModel):
    """One eligible garment.

    The loader must enforce ownership and exclude retired or donated items.
    """

    id: int = Field(gt=0)
    name: str = Field(max_length=100)
    category: ClothingCategory
    clothing_type: ClothingType
    warmth_level: WarmthLevel | None
    formality: Formality | None
    # Filled from wear history before drafting; zero means no recorded wears.
    wear_count: int = Field(default=0, ge=0)
    seasonal_wear_score: float = Field(default=0, ge=0)


class OutfitHistorySnapshot(BaseModel):
    """A saved outfit and the dates it was worn, as loaded for the owner."""

    id: int = Field(gt=0)
    item_ids: list[int] = Field(min_length=1)
    is_favorite: bool | None = None
    worn_dates: list[date] = Field(default_factory=list)


class OutfitPreference(BaseModel):
    """A frequently worn outfit summarized for the model; a preference, not a rule."""

    item_ids: list[int]
    wear_count: int = Field(ge=0)
    # Wears weighted by closeness to the trip's time of year.
    seasonal_wear_score: float = Field(ge=0)
    is_favorite: bool
