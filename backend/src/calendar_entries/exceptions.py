from fastapi import HTTPException, status


class CalendarEntryCreateError(Exception):
    """The calendar entry could not be created."""


class CalendarEntryUpdateError(Exception):
    """The calendar entry could not be updated."""


class CalendarEntryDeleteError(Exception):
    """The calendar entry could not be deleted."""


class CalendarEntryNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar entry not found.",
        )


class InvalidCalendarEntryOutfit(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The selected outfit is invalid.",
        )


class CalendarEntryConflict(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="A calendar entry already exists for this date.",
        )


class UnableToCreateCalendarEntry(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create calendar entry. Please try again.",
        )


class UnableToUpdateCalendarEntry(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update calendar entry. Please try again.",
        )


class UnableToDeleteCalendarEntry(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete calendar entry. Please try again.",
        )
