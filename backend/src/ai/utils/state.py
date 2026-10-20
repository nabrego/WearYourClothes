from typing import Literal

from pydantic import BaseModel, Field

from src.ai.utils.schemas import (
    PackingDraft,
    PackingRecommendation,
    PackingRequirements,
    ValidationReport,
    WeatherContext,
)
from src.ai.utils.snapshots import TripSnapshot, WardrobeItemSnapshot


class PackingState(BaseModel):
    """Serializable state for one run; clients and trusted identity live in runtime context.

    None means a stage has not produced its result yet. An empty wardrobe means
    loading succeeded but found no eligible clothes. Nodes return field updates;
    draft and validation updates replace previous attempts rather than append.
    """

    trip_id: int = Field(gt=0)
    trip: TripSnapshot | None = None
    wardrobe: list[WardrobeItemSnapshot] | None = None
    weather: WeatherContext | None = None
    requirements: PackingRequirements | None = None
    draft: PackingDraft | None = None
    validation: ValidationReport | None = None
    repair_attempts: int = Field(default=0, ge=0)
    result: PackingRecommendation | None = None
    status: Literal["running", "needs_input", "complete", "partial", "failed"] = (
        "running"
    )
    questions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
