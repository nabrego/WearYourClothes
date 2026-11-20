"""Exercise ownership and upload lifecycle behavior without contacting R2."""

import unittest
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

from botocore.exceptions import ClientError, EndpointConnectionError
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.auth import models as auth_models  # noqa: F401
from src.calendar_entries import models as calendar_models  # noqa: F401
from src.clothing_items.constants import ClothingCategory, ClothingType
from src.clothing_items.models import ClothingItem
from src.database import Base
from src.images.constants import (
    MAX_IMAGE_SIZE_BYTES,
    MAX_UNFINISHED_IMAGES_PER_USER,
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
from src.images.schemas import ImageCreate, ImageUpdate
from src.images.service import ImageService
from src.jobs.models import ImageProcessingJob
from src.outfits import models as outfit_models  # noqa: F401
from src.storage.service import R2StorageService
from src.users import models as user_models  # noqa: F401


class ImageServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.session = Mock()
        self.session.scalar = AsyncMock(side_effect=self.db.scalar)
        self.session.scalars = AsyncMock(side_effect=self.db.scalars)
        self.session.add = self.db.add
        self.session.commit = AsyncMock(side_effect=self.db.commit)
        self.session.rollback = AsyncMock(side_effect=self.db.rollback)
        self.session.delete = AsyncMock(side_effect=self.db.delete)
        self.storage = Mock(spec=R2StorageService)
        self.storage.generate_image_key.side_effect = (
            R2StorageService.generate_image_key.__get__(self.storage, R2StorageService)
        )
        self.storage.generate_upload_url.return_value = "https://example.com/upload"
        self.storage.generate_download_url.return_value = "https://example.com/download"
        self.storage.head_object.return_value = {
            "ContentLength": 100,
            "ContentType": "image/jpeg",
        }
        self.service = ImageService(self.session, self.storage)
        self.user_id = uuid.uuid4()
        self.data = ImageCreate(
            original_filename="shirt.jpg", content_type="image/jpeg", size_bytes=100
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    async def create_image(self):
        result = await self.service.create_image(data=self.data, user_id=self.user_id)
        return self.db.get(Image, result.image.id)

    async def test_create_assigns_owner_and_server_generated_key(self):
        result = await self.service.create_image(data=self.data, user_id=self.user_id)
        image = self.db.get(Image, result.image.id)
        self.assertEqual(image.user_id, self.user_id)
        self.assertEqual(image.object_key, f"images/{self.user_id}/{image.id}.jpg")
        self.storage.generate_upload_url.assert_called_once_with(
            key=image.object_key,
            content_type="image/jpeg",
            content_length=100,
            expires_in=600,
        )
        self.assertEqual(result.image.status, ImageStatus.PENDING)
        self.assertEqual(
            result.headers, {"Content-Type": "image/jpeg", "If-None-Match": "*"}
        )
        self.assertNotIn("object_key", result.image.model_dump())

    async def test_create_rejects_user_with_too_many_unfinished_images(self):
        for _ in range(MAX_UNFINISHED_IMAGES_PER_USER):
            await self.service.create_image(data=self.data, user_id=self.user_id)
        with self.assertRaises(TooManyUnfinishedImages):
            await self.service.create_image(data=self.data, user_id=self.user_id)
        # The cap is per user.
        await self.service.create_image(data=self.data, user_id=uuid.uuid4())

    async def test_other_users_images_are_hidden_for_all_operations(self):
        image = await self.create_image()
        other_user = uuid.uuid4()
        for method, extra in (
            (self.service.get_image, {}),
            (self.service.complete_upload, {}),
            (self.service.get_download_url, {}),
            (self.service.update_image, {"data": ImageUpdate(original_filename="x")}),
            (self.service.delete_image, {}),
        ):
            with (
                self.subTest(method=method.__name__),
                self.assertRaises(ImageNotFound),
            ):
                await method(image_id=image.id, user_id=other_user, **extra)
        self.assertEqual(await self.service.get_images(user_id=other_user), [])
        self.storage.head_object.assert_not_called()
        self.storage.delete_object.assert_not_called()

    async def test_completion_is_idempotent_and_does_not_mark_unvalidated_image_ready(
        self,
    ):
        image = await self.create_image()
        for _ in range(2):
            completed = await self.service.complete_upload(
                image_id=image.id, user_id=self.user_id
            )
            self.assertEqual(completed.status, ImageStatus.UPLOADED)
        self.storage.head_object.assert_called_once_with(key=image.object_key)
        jobs = self.db.scalars(select(ImageProcessingJob)).all()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].image_id, image.id)
        self.assertEqual(jobs[0].status, "queued")
        with self.assertRaises(ImageNotReady):
            await self.service.get_download_url(image_id=image.id, user_id=self.user_id)

    async def test_completion_rejects_wrong_size_or_type_and_removes_object(self):
        for metadata in (
            {"ContentLength": 101, "ContentType": "image/jpeg"},
            {"ContentLength": 100, "ContentType": "text/html"},
        ):
            image = await self.create_image()
            self.storage.delete_object.reset_mock()
            self.storage.head_object.return_value = metadata
            with self.assertRaises(InvalidImageUpload):
                await self.service.complete_upload(
                    image_id=image.id, user_id=self.user_id
                )
            self.storage.delete_object.assert_called_once_with(key=image.object_key)
            self.assertEqual(image.status, ImageStatus.FAILED)
            self.assertEqual(self.db.scalars(select(ImageProcessingJob)).all(), [])

    async def test_rejected_upload_stays_pending_when_storage_delete_fails(self):
        image = await self.create_image()
        self.storage.head_object.return_value = {
            "ContentLength": 101,
            "ContentType": "image/jpeg",
        }
        self.storage.delete_object.side_effect = ClientError(
            {"Error": {"Code": "InternalError"}}, "DeleteObject"
        )
        with self.assertRaises(InvalidImageUpload):
            await self.service.complete_upload(image_id=image.id, user_id=self.user_id)
        self.assertEqual(image.status, ImageStatus.PENDING)

    async def test_completion_rejects_missing_object_but_distinguishes_storage_outage(
        self,
    ):
        image = await self.create_image()
        for code, error in (
            ("404", InvalidImageUpload),
            ("AccessDenied", ImageStorageUnavailable),
        ):
            self.storage.head_object.side_effect = ClientError(
                {"Error": {"Code": code}}, "HeadObject"
            )
            with self.assertRaises(error):
                await self.service.complete_upload(
                    image_id=image.id, user_id=self.user_id
                )

    async def test_expired_upload_cannot_complete(self):
        image = await self.create_image()
        image.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        self.db.commit()
        with self.assertRaises(ImageUploadExpired):
            await self.service.complete_upload(image_id=image.id, user_id=self.user_id)
        self.storage.head_object.assert_not_called()

    async def test_download_signs_ready_original_key(self):
        image = await self.create_image()
        image.status = ImageStatus.READY
        self.db.commit()
        result = await self.service.get_download_url(
            image_id=image.id, user_id=self.user_id
        )
        self.assertEqual(result.url, "https://example.com/download")
        self.storage.generate_download_url.assert_called_once_with(
            key=image.object_key, expires_in=900
        )

    async def test_batch_download_signs_only_ready_images_the_user_owns(self):
        ready = await self.create_image()
        ready.status = ImageStatus.READY
        pending = await self.create_image()
        other_user = self.user_id
        self.user_id = uuid.uuid4()
        foreign = await self.create_image()
        foreign.status = ImageStatus.READY
        self.user_id = other_user
        self.db.commit()

        result = await self.service.get_download_urls(
            image_ids=[ready.id, pending.id, foreign.id, uuid.uuid4()],
            user_id=self.user_id,
        )
        self.assertEqual(list(result), [ready.id])
        self.assertEqual(result[ready.id].url, "https://example.com/download")
        self.storage.generate_download_url.assert_called_once_with(
            key=ready.object_key, expires_in=900
        )

    async def test_metadata_update_preserves_storage_fields(self):
        image = await self.create_image()
        object_key = image.object_key
        updated = await self.service.update_image(
            image_id=image.id,
            user_id=self.user_id,
            data=ImageUpdate(original_filename="renamed.jpg"),
        )
        self.assertEqual(updated.original_filename, "renamed.jpg")
        self.assertEqual(updated.object_key, object_key)
        self.assertEqual(updated.status, ImageStatus.PENDING)

    async def test_delete_removes_single_object_and_record(self):
        image = await self.create_image()
        image.status = ImageStatus.READY
        self.db.commit()
        image_id = image.id
        await self.service.delete_image(image_id=image_id, user_id=self.user_id)
        self.storage.delete_object.assert_called_once_with(key=image.object_key)
        self.assertIsNone(self.db.get(Image, image_id))

    async def test_failed_delete_retains_retryable_record(self):
        image = await self.create_image()
        self.storage.delete_object.side_effect = EndpointConnectionError(
            endpoint_url="https://example.com"
        )
        with self.assertRaises(ImageStorageUnavailable):
            await self.service.delete_image(image_id=image.id, user_id=self.user_id)
        self.assertEqual(self.db.get(Image, image.id).status, ImageStatus.DELETING)
        with self.assertRaises(ImageConflict):
            await self.service.complete_upload(image_id=image.id, user_id=self.user_id)
        self.storage.delete_object.side_effect = None
        await self.service.delete_image(image_id=image.id, user_id=self.user_id)
        self.assertIsNone(self.db.get(Image, image.id))

    async def test_processing_and_attached_images_cannot_be_deleted(self):
        image = await self.create_image()
        image.status = ImageStatus.PROCESSING
        self.db.commit()
        with self.assertRaises(ImageConflict):
            await self.service.delete_image(image_id=image.id, user_id=self.user_id)
        image.status = ImageStatus.READY
        image.object_key = "images/attached.webp"
        self.db.add(
            ClothingItem(
                user_id=self.user_id,
                name="Shirt",
                image_id=image.id,
                category=ClothingCategory.TOP,
                clothing_type=ClothingType.SHORT_SLEEVE_T_SHIRT,
            )
        )
        self.db.commit()
        with self.assertRaises(ImageConflict):
            await self.service.delete_image(image_id=image.id, user_id=self.user_id)
        self.storage.delete_object.assert_not_called()

    async def test_database_failures_roll_back_with_domain_errors(self):
        self.session.commit.side_effect = SQLAlchemyError("database unavailable")
        with self.assertRaises(ImageCreateError):
            await self.service.create_image(data=self.data, user_id=self.user_id)
        self.assertIsNone(self.db.scalar(select(Image)))
        self.session.commit.side_effect = self.db.commit
        image = await self.create_image()
        self.session.commit.side_effect = SQLAlchemyError("database unavailable")
        with self.assertRaises(ImageUpdateError):
            await self.service.update_image(
                image_id=image.id,
                user_id=self.user_id,
                data=ImageUpdate(original_filename="changed.jpg"),
            )
        with self.assertRaises(ImageDeleteError):
            await self.service.delete_image(image_id=image.id, user_id=self.user_id)
        self.storage.delete_object.assert_not_called()


class ImageSchemaTests(unittest.TestCase):
    def test_rejects_unsupported_types_and_invalid_sizes(self):
        for content_type, size in (
            ("image/svg+xml", 100),
            ("image/jpeg", 0),
            ("image/jpeg", MAX_IMAGE_SIZE_BYTES + 1),
        ):
            with self.assertRaises(ValidationError):
                ImageCreate(
                    original_filename="image",
                    content_type=content_type,
                    size_bytes=size,
                )

    def test_rejects_client_changes_to_ownership_keys_and_status(self):
        for payload in (
            {"status": "ready"},
            {"object_key": "someone/else"},
            {"user_id": str(uuid.uuid4())},
            {"original_filename": None},
        ):
            with self.assertRaises(ValidationError):
                ImageUpdate(**payload)
        self.assertEqual(ImageUpdate().model_dump(exclude_unset=True), {})
