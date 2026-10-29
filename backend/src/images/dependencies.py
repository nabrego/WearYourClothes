from functools import lru_cache
from typing import Annotated

from botocore.exceptions import BotoCoreError
from fastapi import Depends
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.images.exceptions import ImageStorageUnavailable
from src.images.service import ImageService
from src.storage.service import R2StorageService


@lru_cache
def get_image_storage() -> R2StorageService:
    # Load credentials only when image endpoints are used, not on API import.
    try:
        from src.storage.config import storage_settings
        from src.storage.r2_client import s3

        return R2StorageService(bucket_name=storage_settings.r2_bucket, s3_client=s3)
    except (ValidationError, BotoCoreError) as exc:
        raise ImageStorageUnavailable() from exc


async def get_images_service(
    session: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[R2StorageService, Depends(get_image_storage)],
) -> ImageService:
    return ImageService(session, storage)
