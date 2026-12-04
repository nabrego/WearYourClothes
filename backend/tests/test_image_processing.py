"""Offline processing tests using real transactions and mocked analysis."""

import unittest
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from botocore.exceptions import ClientError, EndpointConnectionError
from PIL import Image as PILImage
from sqlalchemy import create_engine, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from src.auth import models as auth_models  # noqa: F401
from src.calendar_entries import models as calendar_models  # noqa: F401
from src.classification.exceptions import (
    ImageClassificationError,
    ImageDownloadError,
    InvalidImageError,
)
from src.classification.processing import ImageProcessor
from src.classification.utils import open_image
from src.clothing_items import models as clothing_models  # noqa: F401
from src.clothing_items.constants import ClothingType
from src.database import Base
from src.images.constants import ClassificationStatus, ImageStatus
from src.images.models import Image
from src.outfits import models as outfit_models  # noqa: F401
from src.users import models as user_models  # noqa: F401


class TransactionFactory:
    """Expose the async transaction API over SQLite without extra dependencies."""

    def __init__(self, engine):
        self.engine = engine
        self.active = 0
        self.fail_commit = False

    @asynccontextmanager
    async def begin(self):
        with Session(self.engine, expire_on_commit=False) as session:
            self.active += 1
            try:
                with session.begin():

                    async def scalar(statement):
                        return session.scalar(statement)

                    async def execute(statement):
                        return session.execute(statement)

                    async def scalars(statement):
                        return session.scalars(statement)

                    yield SimpleNamespace(
                        scalar=scalar, execute=execute, scalars=scalars
                    )
                    if self.fail_commit:
                        self.fail_commit = False
                        raise SQLAlchemyError("simulated commit failure")
            finally:
                self.active -= 1


class ImageProcessorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(self.engine)
        self.factory = TransactionFactory(self.engine)
        self.image_id = uuid.uuid4()
        with Session(self.engine) as session:
            session.add(
                Image(
                    id=self.image_id,
                    user_id=uuid.uuid4(),
                    original_filename="shirt.png",
                    object_key=f"images/{self.image_id}.png",
                    content_type="image/png",
                    size_bytes=100,
                    status=ImageStatus.UPLOADED,
                    expires_at=datetime.now(UTC) - timedelta(minutes=1),
                )
            )
            session.commit()
        self.storage = Mock()
        self.classifier = Mock()
        self.classifier.classify = AsyncMock()
        self.classifier.classify.return_value = (ClothingType.BUTTON_UP_SHIRT, 0.31)
        self.processor = ImageProcessor(
            storage=self.storage,
            classifier=self.classifier,
            session_factory=self.factory,
        )
        self.open_patch = patch(
            "src.classification.processing.open_image", side_effect=self.open_original
        )
        self.analysis_patch = patch(
            "src.classification.processing.prepare_for_classification",
            side_effect=self.make_analysis,
        )
        self.open_mock = self.open_patch.start()
        self.analysis_mock = self.analysis_patch.start()
        self.addCleanup(self.open_patch.stop)
        self.addCleanup(self.analysis_patch.stop)

    def tearDown(self):
        self.engine.dispose()

    def open_original(self, **kwargs):
        self.assertEqual(self.factory.active, 0)
        return PILImage.new("RGBA", (20, 30), "blue")

    def make_analysis(self, *, image):
        self.assertEqual(self.factory.active, 0)
        return image.convert("RGB")

    def record(self):
        with Session(self.engine) as session:
            return session.get(Image, self.image_id)

    def change(self, **values):
        with Session(self.engine) as session:
            session.execute(
                update(Image).where(Image.id == self.image_id).values(**values)
            )
            session.commit()

    async def test_success_persists_validation_and_one_suggestion(self):
        await self.processor.process(image_id=self.image_id)
        record = self.record()
        self.assertEqual(record.status, ImageStatus.READY)
        self.assertEqual((record.width, record.height), (20, 30))
        self.assertEqual(record.classification_status, ClassificationStatus.COMPLETED)
        self.assertIsNone(record.processing_token)
        self.assertEqual(
            record.classification_result,
            {
                "suggestions": [
                    {
                        "clothing_type": "button_up_shirt",
                        "category": "top",
                        "score": 0.31,
                    }
                ]
            },
        )
        self.storage.delete_object.assert_not_called()
        await self.processor.process(image_id=self.image_id)
        self.classifier.classify.assert_called_once()

    async def test_missing_and_ineligible_images_are_skipped(self):
        await self.processor.process(image_id=uuid.uuid4())
        for status in (
            ImageStatus.PENDING,
            ImageStatus.DELETING,
            ImageStatus.FAILED,
            ImageStatus.PROCESSING,
        ):
            self.change(status=status)
            await self.processor.process(image_id=self.image_id)
        self.open_mock.assert_not_called()

    async def test_active_classification_is_skipped(self):
        self.change(
            status=ImageStatus.READY,
            classification_status=ClassificationStatus.PROCESSING,
        )
        await self.processor.process(image_id=self.image_id)
        self.open_mock.assert_not_called()

    async def test_active_upload_url_does_not_delay_processing(self):
        self.change(expires_at=datetime.now(UTC) + timedelta(minutes=1))
        await self.processor.process(image_id=self.image_id)
        self.assertEqual(self.record().status, ImageStatus.READY)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.COMPLETED
        )
        self.assertIsNone(self.record().processing_token)
        self.classifier.classify.assert_called_once()

    async def test_invalid_original_is_failed_and_error_propagates(self):
        self.open_mock.side_effect = InvalidImageError("invalid bytes")
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(InvalidImageError),
        ):
            await self.processor.process(image_id=self.image_id)
        record = self.record()
        self.assertEqual(record.status, ImageStatus.FAILED)
        self.assertEqual(record.classification_status, ClassificationStatus.FAILED)
        self.assertIsNone(record.processing_token)
        self.classifier.classify.assert_not_called()

    async def test_transient_download_is_retryable_and_can_succeed_later(self):
        self.open_mock.side_effect = ImageDownloadError("timeout", retryable=True)
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageDownloadError),
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertEqual(self.record().status, ImageStatus.UPLOADED)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.FAILED
        )
        self.open_mock.side_effect = self.open_original
        await self.processor.process(image_id=self.image_id)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.COMPLETED
        )

    async def test_permanent_download_failure_marks_original_failed(self):
        self.open_mock.side_effect = ImageDownloadError(
            "missing object", object_missing=True
        )
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageDownloadError),
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertEqual(self.record().status, ImageStatus.FAILED)

    async def test_analysis_failures_preserve_ready_image_for_manual_entry(self):
        for failing_mock in (self.analysis_mock, self.classifier.classify):
            self.change(
                status=ImageStatus.UPLOADED,
                classification_status=ClassificationStatus.PENDING,
            )
            failing_mock.side_effect = RuntimeError("model failed")
            with (
                self.assertLogs("src.classification.processing", level="ERROR"),
                self.assertRaises(ImageClassificationError),
            ):
                await self.processor.process(image_id=self.image_id)
            self.assertEqual(self.record().status, ImageStatus.READY)
            self.assertEqual(
                self.record().classification_status, ClassificationStatus.FAILED
            )
            self.assertIsNone(self.record().classification_result)
            self.assertIsNone(self.record().processing_token)
            failing_mock.side_effect = (
                self.make_analysis if failing_mock is self.analysis_mock else None
            )

    async def test_retryable_classifier_error_keeps_retryable_flag(self):
        self.classifier.classify.side_effect = ImageClassificationError(
            "OpenAI is temporarily unavailable", retryable=True
        )
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageClassificationError) as caught,
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertTrue(caught.exception.retryable)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.FAILED
        )

    async def test_nan_score_is_rejected(self):
        self.classifier.classify.return_value = (
            ClothingType.BUTTON_UP_SHIRT,
            float("nan"),
        )
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageClassificationError),
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertEqual(self.record().status, ImageStatus.READY)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.FAILED
        )

    async def test_configuration_failure_does_not_invalidate_previously_ready_image(
        self,
    ):
        self.change(status=ImageStatus.READY)
        self.open_mock.side_effect = ImageDownloadError("access denied")
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageDownloadError),
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertEqual(self.record().status, ImageStatus.READY)
        self.assertEqual(
            self.record().classification_status, ClassificationStatus.FAILED
        )

    async def test_newer_success_cannot_be_replaced_by_stale_success(self):
        new_token = uuid.uuid4()

        def classify(**kwargs):
            self.change(processing_token=new_token)
            return ClothingType.BUTTON_UP_SHIRT, 0.31

        self.classifier.classify.side_effect = classify
        await self.processor.process(image_id=self.image_id)
        record = self.record()
        self.assertEqual(record.processing_token, new_token)
        self.assertEqual(record.classification_status, ClassificationStatus.PROCESSING)
        self.assertIsNone(record.classification_result)

    async def test_failure_recording_error_does_not_hide_original_exception(self):
        def classify(**kwargs):
            self.factory.fail_commit = True
            raise RuntimeError("original inference failure")

        self.classifier.classify.side_effect = classify
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(ImageClassificationError) as caught,
        ):
            await self.processor.process(image_id=self.image_id)
        self.assertIsInstance(caught.exception.__cause__, RuntimeError)

    async def test_database_failure_rolls_back_and_records_failure_in_new_session(self):
        def classify(**kwargs):
            self.factory.fail_commit = True
            return ClothingType.BUTTON_UP_SHIRT, 0.31

        self.classifier.classify.side_effect = classify
        with (
            self.assertLogs("src.classification.processing", level="ERROR"),
            self.assertRaises(SQLAlchemyError),
        ):
            await self.processor.process(image_id=self.image_id)
        record = self.record()
        self.assertEqual(record.status, ImageStatus.READY)
        self.assertEqual(record.classification_status, ClassificationStatus.FAILED)
        self.assertIsNone(record.classification_result)
        self.assertIsNone(record.processing_token)

    async def test_new_attempt_or_deletion_cannot_be_overwritten_by_old_job(self):
        for values in (
            {"processing_token": uuid.uuid4()},
            {"status": ImageStatus.DELETING},
        ):
            self.change(
                status=ImageStatus.UPLOADED,
                classification_status=ClassificationStatus.PENDING,
            )

            def classify(_values=values, **kwargs):
                self.change(**_values)
                raise RuntimeError("old attempt failed")

            self.classifier.classify.side_effect = classify
            with (
                self.assertLogs("src.classification.processing", level="ERROR"),
                self.assertRaises(ImageClassificationError),
            ):
                await self.processor.process(image_id=self.image_id)
            record = self.record()
            for field, value in values.items():
                self.assertEqual(getattr(record, field), value)
            self.assertEqual(
                record.classification_status, ClassificationStatus.PROCESSING
            )


class OpenImageTests(unittest.TestCase):
    def setUp(self):
        self.storage = Mock()
        with BytesIO() as buffer:
            PILImage.new("RGB", (10, 20), "blue").save(buffer, format="PNG")
            self.storage.download_bytes.return_value = buffer.getvalue()

    def test_valid_original_decodes_without_model_loading(self):
        with open_image(
            storage=self.storage, key="image", expected_content_type="image/png"
        ) as image:
            self.assertEqual(image.size, (10, 20))
            self.assertEqual(image.mode, "RGBA")

    def test_invalid_bytes_type_and_dimensions_are_rejected(self):
        with self.assertRaises(InvalidImageError):
            open_image(
                storage=self.storage, key="image", expected_content_type="image/jpeg"
            )
        with (
            patch("src.classification.utils.MAX_IMAGE_PIXELS", 100),
            self.assertRaises(InvalidImageError),
        ):
            open_image(storage=self.storage, key="image")
        self.storage.download_bytes.return_value = b"invalid bytes"
        with self.assertRaises(InvalidImageError):
            open_image(storage=self.storage, key="image")

    def test_camera_jpeg_with_embedded_image_uses_first_frame(self):
        with BytesIO() as buffer:
            PILImage.new("RGB", (10, 20), "blue").save(
                buffer,
                format="MPO",
                save_all=True,
                append_images=[PILImage.new("RGB", (4, 4), "red")],
            )
            self.storage.download_bytes.return_value = buffer.getvalue()
        with open_image(
            storage=self.storage, key="image", expected_content_type="image/jpeg"
        ) as image:
            self.assertEqual(image.size, (10, 20))
            red, _, blue, _ = image.getpixel((5, 5))
            self.assertLess(red, 30)
            self.assertGreater(blue, 220)
        with self.assertRaises(InvalidImageError):
            open_image(
                storage=self.storage, key="image", expected_content_type="image/png"
            )

    def test_animated_webp_is_still_rejected(self):
        with BytesIO() as buffer:
            PILImage.new("RGB", (8, 8), "blue").save(
                buffer,
                format="WEBP",
                save_all=True,
                append_images=[PILImage.new("RGB", (8, 8), "red")],
            )
            self.storage.download_bytes.return_value = buffer.getvalue()
        with self.assertRaises(InvalidImageError):
            open_image(
                storage=self.storage, key="image", expected_content_type="image/webp"
            )

    def test_download_size_error_is_invalid_image(self):
        self.storage.download_bytes.side_effect = ValueError("too large")
        with self.assertRaises(InvalidImageError):
            open_image(storage=self.storage, key="image")

    def test_r2_error_retryability(self):
        for code, status, retryable in (
            ("NoSuchKey", 404, False),
            ("AccessDenied", 403, False),
            ("InternalError", 500, True),
            ("SlowDown", 429, True),
        ):
            self.storage.download_bytes.side_effect = ClientError(
                {
                    "Error": {"Code": code},
                    "ResponseMetadata": {"HTTPStatusCode": status},
                },
                "GetObject",
            )
            with self.assertRaises(ImageDownloadError) as caught:
                open_image(storage=self.storage, key="image")
            self.assertEqual(caught.exception.retryable, retryable)
            self.assertEqual(caught.exception.object_missing, code == "NoSuchKey")
        self.storage.download_bytes.side_effect = EndpointConnectionError(
            endpoint_url="https://r2.example"
        )
        with self.assertRaises(ImageDownloadError) as caught:
            open_image(storage=self.storage, key="image")
        self.assertTrue(caught.exception.retryable)
