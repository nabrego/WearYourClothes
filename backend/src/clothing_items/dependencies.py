from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.clothing_items.service import ClothingItemService
from src.database import get_db


async def get_clothing_items_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> ClothingItemService:
    return ClothingItemService(session)
