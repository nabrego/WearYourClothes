from pydantic import BaseModel, ConfigDict, Field

from src.calendar_entries.schemas import CalendarEntriesResponse
from src.clothing_items.schemas import ClothingItemResponse


class OutfitCreate(BaseModel):
    is_favorite: bool = False
    clothing_item_ids: list[int] = Field(min_length=1, max_length=18)


class OutfitUpdate(BaseModel):
    is_favorite: bool | None = None
    clothing_item_ids: list[int] | None = None


class OutfitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_favorite: bool | None
    clothing_items: list[ClothingItemResponse]
    calendar_entries: list[CalendarEntriesResponse]
