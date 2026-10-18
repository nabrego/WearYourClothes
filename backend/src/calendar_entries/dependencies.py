from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio.session import AsyncSession

from src.calendar_entries.service import CalendarEntriesService
from src.database import get_db


async def get_calendar_entries_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CalendarEntriesService:
    return CalendarEntriesService(session)
