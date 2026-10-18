from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import CurrentUser
from src.outfits.dependencies import get_outfits_service
from src.outfits.exceptions import (
    OutfitCreateError,
    OutfitDeleteError,
    OutfitUpdateError,
    UnableToCreateOutfit,
    UnableToDeleteOutfit,
    UnableToUpdateOutfit,
)
from src.outfits.models import Outfit
from src.outfits.schemas import OutfitCreate, OutfitResponse, OutfitUpdate
from src.outfits.service import OutfitsService

outfits_router = APIRouter()

@outfits_router.get(
    '/',
    status_code=status.HTTP_200_OK,
    response_model=OutfitResponse,
)
async def get_outfits(
    current_user: CurrentUser,
    service: Annotated[OutfitsService, Depends(get_outfits_service)],
) -> list[Outfit]:
    return await service.get_outfits(
        user_id=current_user.id
    )

@outfits_router.post(
    '/',
    status_code=status.HTTP_201_CREATED,
    response_model=OutfitResponse,
)
async def create_outfit(
    outfit_data: OutfitCreate,
    current_user: CurrentUser,
    service: Annotated[OutfitsService, Depends(get_outfits_service)],
) -> Outfit:
    try:
        return await service.create_outfit(
            outfit_data=outfit_data,
            user_id=current_user.id
        )
    except OutfitCreateError as exc:
        raise UnableToCreateOutfit() from exc

@outfits_router.get(
    '/{outfit_id}',
    status_code=status.HTTP_200_OK,
    response_model=list[OutfitResponse],
)
async def get_specific_outfit(
    current_user: CurrentUser,
    outfit_id: int,
    service: Annotated[OutfitsService, Depends(get_outfits_service)],
) -> Outfit:
    return await service.get_outfit(
        outfit_id=outfit_id,
        user_id=current_user.id,
    )

@outfits_router.patch(
    '/{outfit_id}',
    status_code=status.HTTP_200_OK,
    response_model=OutfitResponse,
)
async def update_outfit(
    outfit_data: OutfitUpdate,
    current_user: CurrentUser,
    outfit_id: int,
    service: Annotated[OutfitsService, Depends(get_outfits_service)],
) -> Outfit:
    try:
        return await service.update_outfit(
            outfit_data=outfit_data,
            outfit_id=outfit_id,
            user_id=current_user.id,
        )
    except OutfitUpdateError as exc:
        raise UnableToUpdateOutfit() from exc

@outfits_router.delete(
    '/{outfit_id}',
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_outfit(
    current_user: CurrentUser,
    outfit_id: int,
    service: Annotated[OutfitsService, Depends(get_outfits_service)],
) -> None:
    try:
        return await service.delete_outfit(
            outfit_id=outfit_id,
            user_id=current_user.id,
        )
    except OutfitDeleteError as exc:
        raise UnableToDeleteOutfit() from exc
