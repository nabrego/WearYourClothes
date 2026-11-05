import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import case, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from src.classification.exceptions import (
    ImageClassificationError,
    ImageDownloadError,
    ImageUploadNotSettledError,
    InvalidImageError,
)
from src.classification.utils import composite_cutout_on_white, open_image
from src.clothing_items.constants import TYPE_CATEGORY
from src.images.constants import ClassificationStatus, ImageStatus
from src.images.models import Image
from src.storage.service import R2StorageService

if TYPE_CHECKING:
    from src.classification.classifier import FashionClassifier

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProcessingAttempt:
    image_id: UUID
    token: UUID
    object_key: str
    content_type: str


class ImageProcessor:
    def __init__(
        self,
        *,
        storage: R2StorageService,
        classifier: "FashionClassifier",
        session_factory: async_sessionmaker[AsyncSession],
    ):
        self.storage = storage
        self.classifier = classifier
        self.session_factory = session_factory

    async def _claim(self, image_id: UUID) -> ProcessingAttempt | None:
        async with self.session_factory.begin() as session:
            record = await session.scalar(
                select(Image).where(Image.id == image_id).with_for_update()
            )
            if record is None:
                logger.info("Image %s is missing; skipping", image_id)
                return None
            if record.status not in {ImageStatus.UPLOADED, ImageStatus.READY} or (
                record.classification_status
                not in {ClassificationStatus.PENDING, ClassificationStatus.FAILED}
            ):
                logger.info(
                    "Image %s is not eligible for processing; skipping", image_id
                )
                return None
            expiry = record.expires_at
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=UTC)
            if expiry > datetime.now(UTC):
                raise ImageUploadNotSettledError("Retry after the upload URL expires")
            token = uuid4()
            record.processing_token = token
            if record.status != ImageStatus.READY:
                record.status = ImageStatus.PROCESSING
            record.classification_status = ClassificationStatus.PROCESSING
            record.classification_result = None
            return ProcessingAttempt(
                image_id, token, record.object_key, record.content_type
            )

    def _owned_update(self, attempt: ProcessingAttempt):
        return update(Image).where(
            Image.id == attempt.image_id,
            Image.processing_token == attempt.token,
            Image.status.in_([ImageStatus.PROCESSING, ImageStatus.READY]),
            Image.classification_status == ClassificationStatus.PROCESSING,
        )

    async def _save_validated(
        self, attempt: ProcessingAttempt, *, width: int, height: int
    ) -> bool:
        async with self.session_factory.begin() as session:
            result = await session.execute(
                self._owned_update(attempt)
                .values(status=ImageStatus.READY, width=width, height=height)
                .returning(Image.id)
            )
            return result.scalar_one_or_none() is not None

    async def _save_result(
        self, attempt: ProcessingAttempt, result: dict[str, Any]
    ) -> None:
        async with self.session_factory.begin() as session:
            await session.execute(
                self._owned_update(attempt).values(
                    classification_result=result,
                    classification_status=ClassificationStatus.COMPLETED,
                    processing_token=None,
                )
            )

    async def _record_failure(
        self, attempt: ProcessingAttempt, *, invalid_image: bool = False
    ) -> None:
        try:
            async with self.session_factory.begin() as session:
                status = (
                    ImageStatus.FAILED
                    if invalid_image
                    else case(
                        (Image.status == ImageStatus.READY, ImageStatus.READY.name),
                        else_=ImageStatus.UPLOADED.name,
                    )
                )
                await session.execute(
                    self._owned_update(attempt).values(
                        status=status,
                        classification_status=ClassificationStatus.FAILED,
                        classification_result=None,
                        processing_token=None,
                    )
                )
        except SQLAlchemyError:
            logger.exception(
                "Could not persist processing failure for image %s", attempt.image_id
            )

    async def process(self, *, image_id: UUID) -> None:
        attempt = None
        original = None
        classification_image = None
        stage = "claim"
        try:
            attempt = await self._claim(image_id)
            if attempt is None:
                return
            stage = "download and validation"
            original = await run_in_threadpool(
                open_image,
                storage=self.storage,
                key=attempt.object_key,
                expected_content_type=attempt.content_type,
            )
            stage = "save validated image"
            if not await self._save_validated(
                attempt, width=original.width, height=original.height
            ):
                logger.info("Image %s processing ownership changed; stopping", image_id)
                return
            stage = "classification"
            try:
                classification_image = await run_in_threadpool(
                    composite_cutout_on_white, image=original
                )
                clothing_type, score = await run_in_threadpool(
                    self.classifier.classify, image=classification_image
                )
                score = float(score)
                if not math.isfinite(score):
                    raise ValueError("Classifier returned a non-finite score")
                result = {
                    "suggestions": [
                        {
                            "clothing_type": clothing_type.value,
                            "category": TYPE_CATEGORY[clothing_type].value,
                            "score": score,
                        }
                    ]
                }
            except Exception as exc:
                raise ImageClassificationError("Image analysis failed") from exc
            stage = "save classification"
            await self._save_result(attempt, result)
        except ImageUploadNotSettledError:
            logger.info("Image %s upload URL is still active; retry later", image_id)
            raise
        except (InvalidImageError, ImageDownloadError) as exc:
            logger.exception("Image %s failed during %s", image_id, stage)
            if attempt is not None:
                await self._record_failure(
                    attempt,
                    invalid_image=isinstance(exc, InvalidImageError)
                    or (isinstance(exc, ImageDownloadError) and exc.object_missing),
                )
            raise
        except Exception:
            logger.exception("Image %s failed during %s", image_id, stage)
            if attempt is not None:
                await self._record_failure(attempt)
            raise
        finally:
            if classification_image is not None:
                classification_image.close()
            if original is not None:
                original.close()
