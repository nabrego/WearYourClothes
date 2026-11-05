from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select

from src.images.constants import ClassificationStatus, ImageStatus
from src.images.models import Image
from src.jobs.models import ImageProcessingJob


@dataclass(frozen=True)
class ClaimedJob:
    id: UUID
    image_id: UUID
    token: UUID


class JobService:
    def __init__(self, session_factory, *, lease_seconds: int = 120):
        self.session_factory = session_factory
        self.lease_seconds = lease_seconds

    async def claim(self) -> ClaimedJob | None:
        async with self.session_factory.begin() as session:
            job = await session.scalar(
                select(ImageProcessingJob)
                .where(
                    ImageProcessingJob.status == "queued",
                    ImageProcessingJob.available_at <= datetime.now(UTC),
                )
                .order_by(ImageProcessingJob.available_at, ImageProcessingJob.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            job.status = "running"
            job.attempts += 1
            job.lease_token = uuid4()
            job.lease_expires_at = datetime.now(UTC) + timedelta(
                seconds=self.lease_seconds
            )
            return ClaimedJob(job.id, job.image_id, job.lease_token)

    async def _owned(self, session, claim):
        return await session.scalar(
            select(ImageProcessingJob)
            .where(
                ImageProcessingJob.id == claim.id,
                ImageProcessingJob.status == "running",
                ImageProcessingJob.lease_token == claim.token,
            )
            .with_for_update()
        )

    async def heartbeat(self, claim: ClaimedJob) -> bool:
        async with self.session_factory.begin() as session:
            job = await self._owned(session, claim)
            if job is None:
                return False
            job.lease_expires_at = datetime.now(UTC) + timedelta(
                seconds=self.lease_seconds
            )
            return True

    async def finish(
        self, claim: ClaimedJob, *, error: str | None = None, retryable: bool = False
    ):
        async with self.session_factory.begin() as session:
            job = await self._owned(session, claim)
            if job is None:
                return
            image = await session.scalar(
                select(Image).where(Image.id == claim.image_id).with_for_update()
            )
            if (
                image is None
                or image.classification_status == ClassificationStatus.COMPLETED
            ):
                job.status = "completed"
                error = None
            elif error is None:
                error = "Processing returned without a completed classification"
                retryable = image.status in {
                    ImageStatus.UPLOADED,
                    ImageStatus.READY,
                    ImageStatus.PROCESSING,
                }
                job.status = (
                    "queued"
                    if retryable and job.attempts < job.max_attempts
                    else "failed"
                )
            else:
                job.status = (
                    "queued"
                    if retryable and job.attempts < job.max_attempts
                    else "failed"
                )
            if (
                image is not None
                and image.processing_token == claim.token
                and image.classification_status != ClassificationStatus.COMPLETED
            ):
                image.processing_token = None
                if image.status == ImageStatus.PROCESSING:
                    image.status = ImageStatus.UPLOADED
                image.classification_status = ClassificationStatus.FAILED
            job.last_error = error[:2000] if error else None
            job.lease_token = None
            job.lease_expires_at = None
            if job.status == "queued":
                job.available_at = datetime.now(UTC) + timedelta(
                    seconds=min(300, 5 * 2 ** (job.attempts - 1))
                )
            else:
                job.completed_at = datetime.now(UTC)

    async def recover(self):
        async with self.session_factory.begin() as session:
            jobs = (
                await session.scalars(
                    select(ImageProcessingJob)
                    .where(
                        ImageProcessingJob.status == "running",
                        ImageProcessingJob.lease_expires_at <= datetime.now(UTC),
                    )
                    .with_for_update(skip_locked=True)
                    .limit(100)
                )
            ).all()
            for job in jobs:
                image = await session.scalar(
                    select(Image).where(Image.id == job.image_id).with_for_update()
                )
                complete = (
                    image is None
                    or image.classification_status == ClassificationStatus.COMPLETED
                )
                if image is not None and image.processing_token == job.lease_token:
                    image.processing_token = None
                    if image.status == ImageStatus.PROCESSING:
                        image.status = ImageStatus.UPLOADED
                    if image.status != ImageStatus.DELETING and not complete:
                        image.classification_status = ClassificationStatus.FAILED
                job.status = (
                    "completed"
                    if complete
                    else ("queued" if job.attempts < job.max_attempts else "failed")
                )
                job.last_error = None if complete else "Worker lease expired"
                job.lease_token = None
                job.lease_expires_at = None
                job.available_at = datetime.now(UTC)
                if job.status != "queued":
                    job.completed_at = datetime.now(UTC)
