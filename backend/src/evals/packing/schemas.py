from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from src.ai.utils.schemas import PackingRecommendation, WeatherContext
from src.ai.utils.snapshots import (
    OutfitHistorySnapshot,
    TripSnapshot,
    WardrobeItemSnapshot,
)


class PackingEvalInput(BaseModel):
    trip: TripSnapshot
    wardrobe: list[WardrobeItemSnapshot]
    weather: WeatherContext
    # Saved outfits with wear dates; summarized by the production preference code.
    outfit_history: list[OutfitHistorySnapshot] = Field(default_factory=list)


class PackingReference(BaseModel):
    expected_status: Literal[
        "running", "needs_input", "complete", "partial", "failed"
    ]

    expected_missing_inputs: list[str] = Field(default_factory=list)
    expected_unmet_requirement_ids: list[str] = Field(default_factory=list)
    expected_weather_missing_dates: list[date] = Field(default_factory=list)

    everyday_clothing_days: int | None = Field(default=None, ge=1)
    essential_quantities: dict[str, int] = Field(default_factory=dict)
    # Garments in-season history should favor, and off-season ones it should not.
    preferred_item_ids: list[int] = Field(default_factory=list)
    off_season_item_ids: list[int] = Field(default_factory=list)


class PackingEvalCase(BaseModel):
    case_id: int
    description: str
    inputs: PackingEvalInput
    reference_output: PackingReference


class PackingEvalOutput(BaseModel):
    status: Literal[
        "running", "needs_input", "complete", "partial", "failed"
    ]

    missing_inputs: list[str]
    result: PackingRecommendation | None
    repair_attempts: int
