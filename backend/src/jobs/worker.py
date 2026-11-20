import asyncio
import logging
import signal
from importlib import import_module

from sqlalchemy.exc import SQLAlchemyError

from src.classification.exceptions import ImageProcessingError
from src.jobs.service import JobService

logger = logging.getLogger(__name__)


class JobTimeout(Exception):
    """A job exceeded its processing deadline and will not be retried."""


class ImageWorker:
    def __init__(
        self,
        *,
        processor,
        jobs: JobService,
        poll_seconds=2,
        heartbeat_seconds=30,
        shutdown_seconds=60,
        job_timeout_seconds=300,
    ):
        if not 0 < heartbeat_seconds < jobs.lease_seconds:
            raise ValueError("Heartbeat interval must be shorter than the lease")
        if job_timeout_seconds <= 0:
            raise ValueError("Job timeout must be positive")
        self.processor = processor
        self.jobs = jobs
        self.poll_seconds = poll_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self.shutdown_seconds = shutdown_seconds
        self.job_timeout_seconds = job_timeout_seconds
        self.stop = asyncio.Event()

    async def _heartbeat(self, claim):
        while True:
            await asyncio.sleep(self.heartbeat_seconds)
            if not await self.jobs.heartbeat(claim):
                raise RuntimeError("Job lease ownership lost")

    async def execute(self, claim):
        processing = asyncio.create_task(
            self.processor.process(
                image_id=claim.image_id, processing_token=claim.token
            )
        )
        heartbeat = asyncio.create_task(self._heartbeat(claim))
        try:
            # The deadline bounds how long one image can occupy the worker; without
            # it the heartbeat would keep renewing the lease indefinitely.
            done, _ = await asyncio.wait(
                {processing, heartbeat},
                timeout=self.job_timeout_seconds,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if not done:
                raise JobTimeout(
                    f"Image processing exceeded {self.job_timeout_seconds} seconds"
                )
            if heartbeat in done:
                await heartbeat
            await processing
            await self.jobs.finish(claim)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Image job %s failed", claim.id)
            retryable = isinstance(exc, SQLAlchemyError) or (
                isinstance(exc, ImageProcessingError) and exc.retryable
            )
            try:
                await self.jobs.finish(claim, error=str(exc), retryable=retryable)
            except SQLAlchemyError:
                logger.exception(
                    "Could not finalize image job %s; lease recovery required", claim.id
                )
        finally:
            heartbeat.cancel()
            processing.cancel()
            await asyncio.gather(heartbeat, processing, return_exceptions=True)

    async def run(self):
        while not self.stop.is_set():
            try:
                await self.jobs.recover()
                claim = await self.jobs.claim()
                if claim is not None:
                    task = asyncio.create_task(self.execute(claim))
                    stopping = asyncio.create_task(self.stop.wait())
                    try:
                        done, _ = await asyncio.wait(
                            {task, stopping}, return_when=asyncio.FIRST_COMPLETED
                        )
                        if task not in done:
                            try:
                                await asyncio.wait_for(
                                    asyncio.shield(task), timeout=self.shutdown_seconds
                                )
                            except TimeoutError:
                                task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                    finally:
                        stopping.cancel()
                        await asyncio.gather(stopping, return_exceptions=True)
                    continue
            except SQLAlchemyError:
                logger.exception("Worker database operation failed")
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=self.poll_seconds)
            except TimeoutError:
                pass


async def main():
    from src.classification.classifier import FashionClassifier
    from src.classification.processing import ImageProcessor
    from src.database import SessionLocal, engine
    from src.images.dependencies import get_image_storage

    for name in (
        "auth",
        "users",
        "clothing_items",
        "outfits",
        "calendar_entries",
        "trips",
    ):
        import_module(f"src.{name}.models")
    logging.basicConfig(level=logging.INFO)
    worker = None
    try:
        storage = get_image_storage()
        classifier = await asyncio.to_thread(FashionClassifier)
        processor = ImageProcessor(
            storage=storage, classifier=classifier, session_factory=SessionLocal
        )
        worker = ImageWorker(processor=processor, jobs=JobService(SessionLocal))
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, worker.stop.set)
        await worker.run()
    finally:
        await engine.dispose()
        if worker is not None:
            for sig in (signal.SIGINT, signal.SIGTERM):
                asyncio.get_running_loop().remove_signal_handler(sig)


if __name__ == "__main__":
    asyncio.run(main())
