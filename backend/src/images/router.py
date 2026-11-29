from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from src.auth.dependencies import CurrentUser
from src.images.constants import MAX_URL_BATCH_SIZE
from src.images.dependencies import get_images_service
from src.images.exceptions import (
    ImageCreateError,
    ImageDeleteError,
    ImageUpdateError,
    UnableToCreateImage,
    UnableToDeleteImage,
    UnableToUpdateImage,
)
from src.images.models import Image
from src.images.schemas import (
    ImageCreate,
    ImageResponse,
    ImageUpdate,
    ImageUploadResponse,
    ImageURLBatchResponse,
    ImageURLResponse,
)
from src.images.service import ImageService
from src.rate_limit import limiter, user_key

images_router = APIRouter()


@images_router.get(
    "/", status_code=status.HTTP_200_OK, response_model=list[ImageResponse]
)
async def get_images(
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> list[Image]:
    return await service.get_images(user_id=current_user.id)


@images_router.post(
    "/uploads", status_code=status.HTTP_201_CREATED, response_model=ImageUploadResponse
)
@limiter.limit("30/minute;100/day", key_func=user_key)
async def create_image_upload(
    request: Request,
    image_data: ImageCreate,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> ImageUploadResponse:
    try:
        return await service.create_image(data=image_data, user_id=current_user.id)
    except ImageCreateError as exc:
        raise UnableToCreateImage() from exc


@images_router.get(
    "/urls", status_code=status.HTTP_200_OK, response_model=ImageURLBatchResponse
)
async def get_image_urls(
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
    ids: Annotated[list[UUID], Query(min_length=1, max_length=MAX_URL_BATCH_SIZE)],
) -> ImageURLBatchResponse:
    urls = await service.get_download_urls(
        image_ids=list(dict.fromkeys(ids)), user_id=current_user.id
    )
    return ImageURLBatchResponse(urls=urls)


@images_router.get(
    "/{image_id}", status_code=status.HTTP_200_OK, response_model=ImageResponse
)
async def get_specific_image(
    image_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> Image:
    return await service.get_image(image_id=image_id, user_id=current_user.id)


@images_router.post(
    "/{image_id}/complete", status_code=status.HTTP_200_OK, response_model=ImageResponse
)
async def complete_image_upload(
    image_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> Image:
    try:
        return await service.complete_upload(image_id=image_id, user_id=current_user.id)
    except ImageUpdateError as exc:
        raise UnableToUpdateImage() from exc


@images_router.get(
    "/{image_id}/url", status_code=status.HTTP_200_OK, response_model=ImageURLResponse
)
async def get_image_url(
    image_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> ImageURLResponse:
    return await service.get_download_url(image_id=image_id, user_id=current_user.id)


@images_router.patch(
    "/{image_id}", status_code=status.HTTP_200_OK, response_model=ImageResponse
)
async def update_image(
    image_id: UUID,
    image_data: ImageUpdate,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> Image:
    try:
        return await service.update_image(
            image_id=image_id, user_id=current_user.id, data=image_data
        )
    except ImageUpdateError as exc:
        raise UnableToUpdateImage() from exc


@images_router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(
    image_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ImageService, Depends(get_images_service)],
) -> None:
    try:
        await service.delete_image(image_id=image_id, user_id=current_user.id)
    except ImageDeleteError as exc:
        raise UnableToDeleteImage() from exc
