from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio.session import AsyncSession

from src.database import get_db
from src.outfits.service import OutfitsService


async def get_outfits_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OutfitsService:
    return OutfitsService(session)
