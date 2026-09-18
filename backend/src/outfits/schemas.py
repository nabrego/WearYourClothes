from pydantic import BaseModel, ConfigDict

from src.calendar_entries.schemas import CalendarEntriesResponse
from src.clothing_items.schemas import ClothingItemColorResponse


class OutfitCreate(BaseModel):
    is_favorite: bool = False
    clothing_item_ids: list[int]

class OutfitUpdate(BaseModel):
    is_favorite: bool | None = None
    clothing_item_ids: list[int] | None = None

class OutfitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_faorite: bool | None
    clothing_items: list[ClothingItemColorResponse]
    calendar_entries: list[CalendarEntriesResponse]
