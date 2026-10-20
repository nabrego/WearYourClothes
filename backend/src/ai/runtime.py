"""Trusted per-run dependencies, deliberately kept outside serializable graph state."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from langchain_core.runnables import Runnable
from sqlalchemy.ext.asyncio import AsyncSession


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class PackingContext:
    user_id: UUID
    session: AsyncSession
    # Inject a structured-output runnable and HTTP client in tests/evaluations.
    draft_model: Runnable[Any, Any] | None = None
    weather_client: httpx.AsyncClient | None = None
    now: Callable[[], datetime] = field(default=utc_now)
