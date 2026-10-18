from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import CurrentUser
from src.calendar_entries.dependencies import get_calendar_entries_service
from src.calendar_entries.exceptions import (
    CalendarEntryCreateError,
    CalendarEntryDeleteError,
    CalendarEntryUpdateError,
    UnableToCreateCalendarEntry,
    UnableToDeleteCalendarEntry,
    UnableToUpdateCalendarEntry,
)
from src.calendar_entries.models import CalendarEntry
from src.calendar_entries.schemas import (
    CalendarEntriesCreate,
    CalendarEntriesResponse,
    CalendarEntriesUpdate,
)
from src.calendar_entries.service import CalendarEntriesService

calendar_entries_router = APIRouter()


@calendar_entries_router.get(
    "/",
    status_code=status.HTTP_200_OK,
    response_model=list[CalendarEntriesResponse],
)
async def get_calendar_entries(
    current_user: CurrentUser,
    service: Annotated[
        CalendarEntriesService,
        Depends(get_calendar_entries_service),
    ],
) -> list[CalendarEntry]:
    return await service.get_entries(user_id=current_user.id)


@calendar_entries_router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=CalendarEntriesResponse,
)
async def create_calendar_entry(
    calendar_entry_data: CalendarEntriesCreate,
    current_user: CurrentUser,
    service: Annotated[
        CalendarEntriesService,
        Depends(get_calendar_entries_service),
    ],
) -> CalendarEntry:
    try:
        return await service.create_entry(
            data=calendar_entry_data,
            user_id=current_user.id,
        )
    except CalendarEntryCreateError as exc:
        raise UnableToCreateCalendarEntry() from exc


@calendar_entries_router.get(
    "/{entry_id}",
    status_code=status.HTTP_200_OK,
    response_model=CalendarEntriesResponse,
)
async def get_specific_calendar_entry(
    current_user: CurrentUser,
    entry_id: int,
    service: Annotated[
        CalendarEntriesService,
        Depends(get_calendar_entries_service),
    ],
) -> CalendarEntry:
    return await service.get_entry(
        entry_id=entry_id,
        user_id=current_user.id,
    )


@calendar_entries_router.patch(
    "/{entry_id}",
    status_code=status.HTTP_200_OK,
    response_model=CalendarEntriesResponse,
)
async def update_calendar_entry(
    calendar_entry_data: CalendarEntriesUpdate,
    current_user: CurrentUser,
    entry_id: int,
    service: Annotated[
        CalendarEntriesService,
        Depends(get_calendar_entries_service),
    ],
) -> CalendarEntry:
    try:
        return await service.update_entry(
            entry_id=entry_id,
            user_id=current_user.id,
            data=calendar_entry_data,
        )
    except CalendarEntryUpdateError as exc:
        raise UnableToUpdateCalendarEntry() from exc


@calendar_entries_router.delete(
    "/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_calendar_entry(
    current_user: CurrentUser,
    entry_id: int,
    service: Annotated[
        CalendarEntriesService,
        Depends(get_calendar_entries_service),
    ],
) -> None:
    try:
        await service.delete_entry(
            entry_id=entry_id,
            user_id=current_user.id,
        )
    except CalendarEntryDeleteError as exc:
        raise UnableToDeleteCalendarEntry() from exc
