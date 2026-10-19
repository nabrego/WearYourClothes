from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.trips.service import TripsService


async def get_trips_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TripsService:
    return TripsService(session)
