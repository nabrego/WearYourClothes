from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import CurrentUser
from src.trips.dependencies import get_trips_service
from src.trips.exceptions import (
    TripCreateError,
    TripDeleteError,
    TripUpdateError,
    UnableToCreateTrip,
    UnableToDeleteTrip,
    UnableToUpdateTrip,
)
from src.trips.models import Trip
from src.trips.schemas import TripCreate, TripResponse, TripUpdate
from src.trips.service import TripsService

trips_router = APIRouter()


@trips_router.get(
    "/",
    status_code=status.HTTP_200_OK,
    response_model=list[TripResponse],
)
async def get_trips(
    current_user: CurrentUser,
    service: Annotated[TripsService, Depends(get_trips_service)],
) -> list[Trip]:
    return await service.get_trips(user_id=current_user.id)


@trips_router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=TripResponse,
)
async def create_trip(
    trip_data: TripCreate,
    current_user: CurrentUser,
    service: Annotated[TripsService, Depends(get_trips_service)],
) -> Trip:
    try:
        return await service.create_trip(data=trip_data, user_id=current_user.id)
    except TripCreateError as exc:
        raise UnableToCreateTrip() from exc


@trips_router.get(
    "/{trip_id}",
    status_code=status.HTTP_200_OK,
    response_model=TripResponse,
)
async def get_specific_trip(
    current_user: CurrentUser,
    trip_id: int,
    service: Annotated[TripsService, Depends(get_trips_service)],
) -> Trip:
    return await service.get_trip(trip_id=trip_id, user_id=current_user.id)


@trips_router.patch(
    "/{trip_id}",
    status_code=status.HTTP_200_OK,
    response_model=TripResponse,
)
async def update_trip(
    trip_data: TripUpdate,
    current_user: CurrentUser,
    trip_id: int,
    service: Annotated[TripsService, Depends(get_trips_service)],
) -> Trip:
    try:
        return await service.update_trip(
            trip_id=trip_id,
            user_id=current_user.id,
            data=trip_data,
        )
    except TripUpdateError as exc:
        raise UnableToUpdateTrip() from exc


@trips_router.delete(
    "/{trip_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_trip(
    current_user: CurrentUser,
    trip_id: int,
    service: Annotated[TripsService, Depends(get_trips_service)],
) -> None:
    try:
        await service.delete_trip(trip_id=trip_id, user_id=current_user.id)
    except TripDeleteError as exc:
        raise UnableToDeleteTrip() from exc
