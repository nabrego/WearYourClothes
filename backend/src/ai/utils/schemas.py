"""Typed contracts between packing workflow nodes.

Cross-model checks (ownership, item uniqueness, bag IDs, and requirement coverage)
remain the responsibility of validate_draft, not schema validation.
"""

from datetime import date
from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class DailyWeather(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    date: date
    source_kind: Literal["forecast", "seasonal_estimate"]
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    precipitation_probability_percent: float | None = Field(default=None, ge=0, le=100)
    precipitation_mm: float | None = Field(default=None, ge=0)
    wind_speed_max_kmh: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def temperature_range_is_valid(self) -> Self:
        if (
            self.temperature_min_c is not None
            and self.temperature_max_c is not None
            and self.temperature_min_c > self.temperature_max_c
        ):
            raise ValueError("Minimum temperature cannot exceed maximum temperature")
        return self


class WeatherContext(BaseModel):
    """A completed weather lookup, including an unavailable or partial result."""

    source: str
    retrieved_at: AwareDatetime
    timezone: str
    daily: list[DailyWeather] = Field(default_factory=list)
    missing_dates: list[date] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def coverage_is_consistent(self) -> Self:
        dates = [day.date for day in self.daily]
        if len(dates) != len(set(dates)):
            raise ValueError("Weather dates must be unique")
        if set(dates).intersection(self.missing_dates):
            raise ValueError("Covered weather dates cannot also be missing")
        return self


class PackingRequirement(BaseModel):
    """A need such as everyday_tops or wedding_formal_outfit.

    Use descriptive categories to support essentials absent from the wardrobe
    enums, such as underwear. Quantity counts units for items, clothing days for
    everyday_outfits, and complete ensembles for event_outfit.
    """

    id: str = Field(min_length=1)
    description: str
    category: str
    quantity: int = Field(gt=0)
    event_ids: list[int] = Field(default_factory=list)
    # Computed by Python, never by the model, for deterministic coverage checks.
    eligible_item_ids: list[int] = Field(default_factory=list)
    coverage: Literal["items", "everyday_outfits", "event_outfit"] = "items"
    allow_untracked: bool = False
    # User-facing advice shown when the wardrobe can't meet this requirement.
    suggestion: str | None = None


class PackingRequirements(BaseModel):
    requirements: list[PackingRequirement] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    luggage_guidance: str | None = None


class ItemPlacement(BaseModel):
    """An assignment to a bag or the outfit worn during travel."""

    kind: Literal["bag", "worn", "unassigned"]
    bag_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def bag_id_matches_kind(self) -> Self:
        if (self.kind == "bag") != (self.bag_id is not None):
            raise ValueError("A bag ID is required only for a bag placement")
        return self


class PackedClothingItem(BaseModel):
    """An owned physical garment; quantity is implicitly one."""

    item_id: int = Field(gt=0)
    placement: ItemPlacement
    requirement_ids: list[str] = Field(default_factory=list)
    explanation: str


class UntrackedEssential(BaseModel):
    """Recommended essentials whose ownership has not been established."""

    name: str
    category: str = Field(
        min_length=1, description="Exact category of the essential requirement"
    )
    quantity: int = Field(gt=0)
    placement: ItemPlacement
    requirement_ids: list[str] = Field(default_factory=list)
    explanation: str


class UnmetRequirement(BaseModel):
    requirement_id: str
    explanation: str


class UnmetNeed(UnmetRequirement):
    """A verified shortage as shown to the user; never produced by the model."""

    suggestion: str | None = None


class PackingDraft(BaseModel):
    items: list[PackedClothingItem]
    essentials: list[UntrackedEssential]
    unmet_requirements: list[UnmetRequirement]
    assumptions: list[str]


class ValidationIssue(BaseModel):
    code: str
    message: str
    severity: Literal["error", "warning"]
    item_id: int | None = Field(default=None, gt=0)
    requirement_id: str | None = None


class ValidationReport(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


class PackingRecommendation(BaseModel):
    """Public output assembled after validation; capacity is only an estimate."""

    trip_id: int = Field(gt=0)
    items: list[PackedClothingItem]
    essentials: list[UntrackedEssential]
    unmet_requirements: list[UnmetNeed]
    assumptions: list[str]
    warnings: list[str]
    capacity_assessment: Literal["unknown", "estimated"] = "unknown"
    weather_missing_dates: list[date] = Field(default_factory=list)
    # The daily weather the list was planned for, forecast or typical.
    weather: list[DailyWeather] = Field(default_factory=list)
