from typing import Literal

from pydantic import BaseModel, Field

from src.ai.utils.schemas import (
    PackingDraft,
    PackingRecommendation,
    PackingRequirements,
    ValidationReport,
    WeatherContext,
)
from src.ai.utils.snapshots import (
    OutfitPreference,
    TripSnapshot,
    WardrobeItemSnapshot,
)


class PackingInput(BaseModel):
    """Only the trip identifier is accepted from the caller."""

    trip_id: int = Field(gt=0)


class PackingState(PackingInput):
    """Serializable state for one run; clients and trusted identity live in runtime context.

    None means a stage has not produced its result yet. An empty wardrobe means
    loading succeeded but found no eligible clothes. Nodes return field updates;
    draft and validation updates replace previous attempts rather than append.
    """

    trip: TripSnapshot | None = None
    wardrobe: list[WardrobeItemSnapshot] | None = None
    # Top outfits by seasonal wear; empty when the user has no usable history.
    preferred_outfits: list[OutfitPreference] = Field(default_factory=list)
    weather: WeatherContext | None = None
    requirements: PackingRequirements | None = None
    draft: PackingDraft | None = None
    validation: ValidationReport | None = None
    repair_attempts: int = Field(default=0, ge=0)
    result: PackingRecommendation | None = None
    status: Literal["running", "needs_input", "complete", "partial", "failed"] = (
        "running"
    )
    missing_inputs: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
