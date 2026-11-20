import unittest
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from test_image_processing import TransactionFactory

from src.classification.exceptions import ImageDownloadError
from src.database import Base
from src.images.constants import ClassificationStatus, ImageStatus
from src.images.models import Image
from src.jobs.models import ImageProcessingJob
from src.jobs.service import ClaimedJob, JobService
from src.jobs.worker import ImageWorker


class JobTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(self.engine)
        self.factory = TransactionFactory(self.engine)
        self.jobs = JobService(self.factory)
        self.image_id = uuid.uuid4()
        with Session(self.engine) as db:
            db.add(
                Image(
                    id=self.image_id,
                    user_id=uuid.uuid4(),
                    original_filename="x.png",
                    object_key="x.png",
                    content_type="image/png",
                    size_bytes=10,
                    status=ImageStatus.UPLOADED,
                    expires_at=datetime.now(UTC),
                )
            )
            db.flush()
            db.add(
                ImageProcessingJob(
                    image_id=self.image_id,
                    available_at=datetime.now(UTC) - timedelta(seconds=1),
                )
            )
            db.commit()

    def tearDown(self):
        self.engine.dispose()

    def record(self):
        with Session(self.engine) as db:
            return db.scalar(select(ImageProcessingJob))

    async def test_claim_and_heartbeat_are_fenced(self):
        claim = await self.jobs.claim()
        self.assertIsNone(await self.jobs.claim())
        self.assertTrue(await self.jobs.heartbeat(claim))
        self.assertFalse(
            await self.jobs.heartbeat(
                ClaimedJob(claim.id, claim.image_id, uuid.uuid4())
            )
        )
        await self.jobs.finish(claim, error="timeout", retryable=True)
        self.assertEqual(self.record().status, "queued")
        self.assertIsNone(await self.jobs.claim())

    async def test_recovery_resets_only_owned_attempt(self):
        claim = await self.jobs.claim()
        with Session(self.engine) as db:
            job = db.get(ImageProcessingJob, claim.id)
            job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
            image = db.get(Image, self.image_id)
            image.status = ImageStatus.PROCESSING
            image.classification_status = ClassificationStatus.PROCESSING
            image.processing_token = claim.token
            db.commit()
        await self.jobs.recover()
        self.assertEqual(self.record().status, "queued")
        with Session(self.engine) as db:
            image = db.get(Image, self.image_id)
            self.assertEqual(image.status, ImageStatus.UPLOADED)
            self.assertIsNone(image.processing_token)
        await self.jobs.finish(claim, error="stale", retryable=False)
        self.assertEqual(self.record().status, "queued")

    async def test_retry_limit_and_permanent_failure(self):
        claim = await self.jobs.claim()
        with Session(self.engine) as db:
            db.get(ImageProcessingJob, claim.id).max_attempts = 1
            db.commit()
        await self.jobs.finish(claim, error="timeout", retryable=True)
        self.assertEqual(self.record().status, "failed")

    async def test_success_checks_image_outcome(self):
        claim = await self.jobs.claim()
        with Session(self.engine) as db:
            db.get(
                Image, self.image_id
            ).classification_status = ClassificationStatus.COMPLETED
            db.commit()
        await self.jobs.finish(claim)
        self.assertEqual(self.record().status, "completed")

    async def test_worker_propagates_retry_policy(self):
        jobs = Mock(lease_seconds=120)
        jobs.finish = AsyncMock()
        processor = Mock()
        processor.process = AsyncMock(
            side_effect=ImageDownloadError("timeout", retryable=True)
        )
        worker = ImageWorker(processor=processor, jobs=jobs)
        claim = ClaimedJob(uuid.uuid4(), self.image_id, uuid.uuid4())
        with self.assertLogs("src.jobs.worker", level="ERROR"):
            await worker.execute(claim)
        self.assertTrue(jobs.finish.call_args.kwargs["retryable"])
        processor.process.assert_awaited_once_with(
            image_id=self.image_id, processing_token=claim.token
        )


class WorkerLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_shutdown_stops_claiming_and_cancels_after_grace_period(self):
        import asyncio

        jobs = Mock(lease_seconds=120)
        jobs.recover = AsyncMock()
        jobs.claim = AsyncMock(
            return_value=ClaimedJob(uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
        )
        jobs.finish = AsyncMock()
        processor = Mock()
        worker = ImageWorker(processor=processor, jobs=jobs, shutdown_seconds=0.01)

        async def process(**kwargs):
            worker.stop.set()
            await asyncio.Event().wait()

        processor.process = AsyncMock(side_effect=process)
        await asyncio.wait_for(worker.run(), timeout=1)
        jobs.claim.assert_awaited_once()
        jobs.finish.assert_not_awaited()

    async def test_lost_heartbeat_stops_processing(self):
        import asyncio

        jobs = Mock(lease_seconds=120)
        jobs.heartbeat = AsyncMock(return_value=False)
        jobs.finish = AsyncMock()
        processor = Mock()
        processor.process = AsyncMock(side_effect=lambda **kwargs: None)

        async def process(**kwargs):
            await asyncio.Event().wait()

        processor.process.side_effect = process
        worker = ImageWorker(processor=processor, jobs=jobs, heartbeat_seconds=0.001)
        with self.assertLogs("src.jobs.worker", level="ERROR"):
            await asyncio.wait_for(
                worker.execute(ClaimedJob(uuid.uuid4(), uuid.uuid4(), uuid.uuid4())),
                timeout=1,
            )
        jobs.heartbeat.assert_awaited_once()
        jobs.finish.assert_awaited_once()

    async def test_job_exceeding_deadline_fails_without_retry(self):
        import asyncio

        jobs = Mock(lease_seconds=120)
        jobs.heartbeat = AsyncMock(return_value=True)
        jobs.finish = AsyncMock()
        processor = Mock()

        async def process(**kwargs):
            await asyncio.Event().wait()

        processor.process = AsyncMock(side_effect=process)
        worker = ImageWorker(
            processor=processor,
            jobs=jobs,
            heartbeat_seconds=60,
            job_timeout_seconds=0.01,
        )
        with self.assertLogs("src.jobs.worker", level="ERROR"):
            await asyncio.wait_for(
                worker.execute(ClaimedJob(uuid.uuid4(), uuid.uuid4(), uuid.uuid4())),
                timeout=1,
            )
        jobs.finish.assert_awaited_once()
        self.assertFalse(jobs.finish.call_args.kwargs["retryable"])
        self.assertIn("exceeded", jobs.finish.call_args.kwargs["error"])
