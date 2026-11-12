from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.images.constants import (
    MAX_IMAGE_SIZE_BYTES,
    ClassificationStatus,
    ImageContentType,
    ImageStatus,
)


class ImageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_filename: str = Field(min_length=1, max_length=255)
    content_type: ImageContentType
    size_bytes: int = Field(gt=0, le=MAX_IMAGE_SIZE_BYTES)


class ImageUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_filename: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("original_filename")
    @classmethod
    def required_fields_cannot_be_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class ImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    content_type: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    status: ImageStatus
    classification_status: ClassificationStatus
    classification_result: dict[str, Any] | None = None
    model_revision: str | None = None
    taxonomy_version: str | None = None
    expires_at: datetime
    created_at: datetime
    updated_at: datetime


class ImageUploadResponse(BaseModel):
    image: ImageResponse
    upload_url: str
    expires_at: datetime
    headers: dict[str, str]


class ImageURLResponse(BaseModel):
    url: str
    expires_at: datetime


class ImageURLBatchResponse(BaseModel):
    # Keyed by image id. Images that are missing, not owned or not ready are left out.
    urls: dict[UUID, ImageURLResponse]
