from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from src.clothing_items.models import ClothingItem
from src.images.constants import (
    DOWNLOAD_URL_TTL_SECONDS,
    MAX_UNFINISHED_IMAGES_PER_USER,
    UPLOAD_URL_TTL_SECONDS,
    ClassificationStatus,
    ImageStatus,
)
from src.images.exceptions import (
    ImageConflict,
    ImageCreateError,
    ImageDeleteError,
    ImageNotFound,
    ImageNotReady,
    ImageStorageUnavailable,
    ImageUpdateError,
    ImageUploadExpired,
    InvalidImageUpload,
    TooManyUnfinishedImages,
)
from src.images.models import Image
from src.images.schemas import (
    ImageCreate,
    ImageResponse,
    ImageUpdate,
    ImageUploadResponse,
    ImageURLResponse,
)
from src.jobs.models import ImageProcessingJob
from src.storage.service import R2StorageService


class ImageService:
    def __init__(self, session: AsyncSession, storage: R2StorageService):
        self.session = session
        self.storage = storage

    async def get_image(self, *, image_id: UUID, user_id: UUID) -> Image:
        image = await self.session.scalar(
            select(Image).where(Image.id == image_id, Image.user_id == user_id)
        )
        if image is None:
            raise ImageNotFound()
        return image

    async def get_images(self, *, user_id: UUID) -> list[Image]:
        images = await self.session.scalars(
            select(Image)
            .where(Image.user_id == user_id)
            .order_by(Image.created_at.desc(), Image.id.desc())
        )
        return list(images.all())

    async def _get_image_for_update(self, *, image_id: UUID, user_id: UUID) -> Image:
        image = await self.session.scalar(
            select(Image)
            .where(Image.id == image_id, Image.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if image is None:
            raise ImageNotFound()
        return image

    async def create_image(
        self, *, data: ImageCreate, user_id: UUID
    ) -> ImageUploadResponse:
        now = datetime.now(UTC)
        unfinished = await self.session.scalar(
            select(func.count())
            .select_from(Image)
            .where(
                Image.user_id == user_id,
                or_(
                    Image.status.in_([ImageStatus.UPLOADED, ImageStatus.PROCESSING]),
                    (Image.status == ImageStatus.PENDING) & (Image.expires_at > now),
                ),
            )
        )
        if unfinished >= MAX_UNFINISHED_IMAGES_PER_USER:
            raise TooManyUnfinishedImages()

        image_id = uuid4()
        expires_at = now + timedelta(seconds=UPLOAD_URL_TTL_SECONDS)
        object_key = self.storage.generate_image_key(
            user_id=user_id, image_id=image_id, content_type=data.content_type.value
        )
        try:
            upload_url = await run_in_threadpool(
                self.storage.generate_upload_url,
                key=object_key,
                content_type=data.content_type.value,
                content_length=data.size_bytes,
                expires_in=UPLOAD_URL_TTL_SECONDS,
            )
        except (BotoCoreError, ClientError) as exc:
            raise ImageStorageUnavailable() from exc

        image = Image(
            id=image_id,
            user_id=user_id,
            original_filename=data.original_filename,
            object_key=object_key,
            content_type=data.content_type.value,
            size_bytes=data.size_bytes,
            status=ImageStatus.PENDING,
            classification_status=ClassificationStatus.PENDING,
            expires_at=expires_at,
        )
        try:
            self.session.add(image)
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ImageConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ImageCreateError() from exc

        image = await self.get_image(image_id=image.id, user_id=user_id)
        return ImageUploadResponse(
            image=ImageResponse.model_validate(image),
            upload_url=upload_url,
            expires_at=expires_at,
            headers={"Content-Type": data.content_type.value, "If-None-Match": "*"},
        )

    async def complete_upload(self, *, image_id: UUID, user_id: UUID) -> Image:
        image = await self._get_image_for_update(image_id=image_id, user_id=user_id)
        if image.status in {
            ImageStatus.UPLOADED,
            ImageStatus.PROCESSING,
            ImageStatus.READY,
        }:
            return image
        if image.status != ImageStatus.PENDING:
            raise ImageConflict()
        expires_at = image.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            raise ImageUploadExpired()
        try:
            metadata = await run_in_threadpool(
                self.storage.head_object, key=image.object_key
            )
        except ClientError as exc:
            if str(exc.response.get("Error", {}).get("Code")) in {
                "404",
                "NoSuchKey",
                "NotFound",
            }:
                raise InvalidImageUpload() from exc
            raise ImageStorageUnavailable() from exc
        except BotoCoreError as exc:
            raise ImageStorageUnavailable() from exc
        if (
            metadata.get("ContentLength") != image.size_bytes
            or metadata.get("ContentType") != image.content_type
        ):
            await self._reject_upload(image)
            raise InvalidImageUpload()

        image.status = ImageStatus.UPLOADED
        try:
            self.session.add(ImageProcessingJob(image_id=image.id))
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ImageUpdateError() from exc
        return await self.get_image(image_id=image_id, user_id=user_id)

    async def _reject_upload(self, image: Image) -> None:
        """Remove a stored object that failed verification and retire its record."""
        try:
            await run_in_threadpool(self.storage.delete_object, key=image.object_key)
        except (BotoCoreError, ClientError):
            # Leave the row PENDING so a later delete can retry the cleanup.
            await self.session.rollback()
            return
        image.status = ImageStatus.FAILED
        try:
            await self.session.commit()
        except SQLAlchemyError:
            await self.session.rollback()

    async def update_image(
        self, *, image_id: UUID, user_id: UUID, data: ImageUpdate
    ) -> Image:
        image = await self._get_image_for_update(image_id=image_id, user_id=user_id)
        if image.status == ImageStatus.DELETING:
            raise ImageConflict()
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(image, field, value)
        try:
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ImageUpdateError() from exc
        return await self.get_image(image_id=image_id, user_id=user_id)

    async def get_download_url(
        self, *, image_id: UUID, user_id: UUID
    ) -> ImageURLResponse:
        image = await self.get_image(image_id=image_id, user_id=user_id)
        if image.status != ImageStatus.READY:
            raise ImageNotReady()
        expires_at = datetime.now(UTC) + timedelta(seconds=DOWNLOAD_URL_TTL_SECONDS)
        try:
            url = await run_in_threadpool(
                self.storage.generate_download_url,
                key=image.object_key,
                expires_in=DOWNLOAD_URL_TTL_SECONDS,
            )
        except (BotoCoreError, ClientError) as exc:
            raise ImageStorageUnavailable() from exc
        return ImageURLResponse(url=url, expires_at=expires_at)

    async def get_download_urls(
        self, *, image_ids: list[UUID], user_id: UUID
    ) -> dict[UUID, ImageURLResponse]:
        """Sign every ready image the user owns among ``image_ids``; skip the rest."""
        images = await self.session.scalars(
            select(Image).where(
                Image.id.in_(image_ids),
                Image.user_id == user_id,
                Image.status == ImageStatus.READY,
            )
        )
        keys = {image.id: image.object_key for image in images.all()}
        expires_at = datetime.now(UTC) + timedelta(seconds=DOWNLOAD_URL_TTL_SECONDS)

        # Presigning is local computation, so one threadpool hop covers the batch.
        def sign_all() -> dict[UUID, str]:
            return {
                image_id: self.storage.generate_download_url(
                    key=key, expires_in=DOWNLOAD_URL_TTL_SECONDS
                )
                for image_id, key in keys.items()
            }

        try:
            urls = await run_in_threadpool(sign_all)
        except (BotoCoreError, ClientError) as exc:
            raise ImageStorageUnavailable() from exc
        return {
            image_id: ImageURLResponse(url=url, expires_at=expires_at)
            for image_id, url in urls.items()
        }

    async def delete_image(self, *, image_id: UUID, user_id: UUID) -> None:
        image = await self._get_image_for_update(image_id=image_id, user_id=user_id)
        if image.status == ImageStatus.PROCESSING:
            raise ImageConflict()
        attached_item = await self.session.scalar(
            select(ClothingItem.id).where(ClothingItem.image_id == image.id)
        )
        if attached_item is not None:
            raise ImageConflict()
        image.status = ImageStatus.DELETING
        try:
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ImageDeleteError() from exc
        try:
            await run_in_threadpool(self.storage.delete_object, key=image.object_key)
        except (BotoCoreError, ClientError) as exc:
            raise ImageStorageUnavailable() from exc
        try:
            await self.session.delete(image)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ImageDeleteError() from exc
