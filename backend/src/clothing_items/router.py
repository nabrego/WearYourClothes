from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import CurrentUser
from src.clothing_items.dependencies import get_clothing_items_service
from src.clothing_items.exceptions import (
    ClothingItemCreateError,
    ClothingItemDeleteError,
    ClothingItemUpdateError,
    UnableToCreateClothingItem,
    UnableToDeleteClothingItem,
    UnableToUpdateClothingItem,
)
from src.clothing_items.models import ClothingItem
from src.clothing_items.schemas import (
    ClothingItemCreate,
    ClothingItemResponse,
    ClothingItemUpdate,
)
from src.clothing_items.service import ClothingItemService

clothing_items_router = APIRouter()

@clothing_items_router.get(
    "/",
    status_code=status.HTTP_200_OK,
    response_model=list[ClothingItemResponse],
)
async def get_clothing_items(
    current_user: CurrentUser,
    service: Annotated[ClothingItemService, Depends(get_clothing_items_service)],
) -> list[ClothingItem]:
    return await service.get_items(user_id=current_user.id)


@clothing_items_router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=ClothingItemResponse,
)
async def create_clothing_item(
    clothing_item_data: ClothingItemCreate,
    current_user: CurrentUser,
    service: Annotated[ClothingItemService, Depends(get_clothing_items_service)],
) -> ClothingItem:
    try:
        return await service.create_item(
            data=clothing_item_data,
            user_id=current_user.id
        )
    except ClothingItemCreateError as exc:
        raise UnableToCreateClothingItem() from exc


@clothing_items_router.get(
    "/{item_id}",
    status_code=status.HTTP_200_OK,
    response_model=ClothingItemResponse,
)
async def get_specific_clothing_item(
    current_user: CurrentUser,
    item_id: int,
    service: Annotated[ClothingItemService, Depends(get_clothing_items_service)],
) -> ClothingItem:
    return await service.get_item(
        user_id=current_user.id,
        item_id=item_id
    )


@clothing_items_router.patch(
    "/{item_id}",
    status_code=status.HTTP_200_OK,
    response_model=ClothingItemResponse,
)
async def update_clothing_item(
    clothing_item_data: ClothingItemUpdate,
    current_user: CurrentUser,
    item_id: int,
    service: Annotated[ClothingItemService, Depends(get_clothing_items_service)],
) -> ClothingItem:
    try:
        return await service.update_item(
            item_id=item_id,
            user_id=current_user.id,
            data=clothing_item_data
        )
    except ClothingItemUpdateError as exc:
        raise UnableToUpdateClothingItem() from exc


@clothing_items_router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_clothing_item(
    current_user: CurrentUser,
    item_id: int,
    service: Annotated[ClothingItemService, Depends(get_clothing_items_service)],
) -> None:
    try:
        await service.delete_item(
            item_id=item_id,
            user_id=current_user.id
        )
    except ClothingItemDeleteError as exc:
        raise UnableToDeleteClothingItem() from exc
