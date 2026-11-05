import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.images.constants import ClassificationStatus, ImageStatus


class Image(Base):
    __tablename__ = "images"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="ck_images_size_positive"),
        CheckConstraint("width > 0", name="ck_images_width_positive"),
        CheckConstraint("height > 0", name="ck_images_height_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[ImageStatus] = mapped_column(
        SAEnum(ImageStatus, native_enum=False, create_constraint=True),
        default=ImageStatus.PENDING,
    )
    classification_status: Mapped[ClassificationStatus] = mapped_column(
        SAEnum(ClassificationStatus, native_enum=False, create_constraint=True),
        default=ClassificationStatus.PENDING,
    )
    classification_result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    model_revision: Mapped[str | None] = mapped_column(String(255))
    taxonomy_version: Mapped[str | None] = mapped_column(String(100))
    processing_token: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
