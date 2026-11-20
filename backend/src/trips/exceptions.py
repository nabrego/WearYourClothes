from fastapi import HTTPException, status

from src.trips.constants import MAX_TRIP_DAYS


class TripCreateError(Exception):
    """The trip could not be created."""


class TripUpdateError(Exception):
    """The trip could not be updated."""


class TripDeleteError(Exception):
    """The trip could not be deleted."""


class TripNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")


class PackingRecommendationNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No packing list has been generated for this trip yet.",
        )


class PackingRecommendationSaveError(Exception):
    """The packing recommendation could not be saved."""


class UnableToSavePackingRecommendation(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The packing list was generated but could not be saved. Please try again.",
        )


class InvalidTripDates(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Departure date must be on or after arrival date",
        )


class TripTooLong(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Trips can be at most {MAX_TRIP_DAYS} days long",
        )


class InvalidTripEventDates(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Event dates must fall within the trip dates",
        )


class InvalidTripLaundrySettings(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Laundry interval requires laundry availability",
        )


class TripConflict(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="Trip data conflicts with database constraints",
        )


class UnableToCreateTrip(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create trip. Please try again.",
        )


class UnableToUpdateTrip(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update trip. Please try again.",
        )


class UnableToDeleteTrip(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete trip. Please try again.",
        )
