import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Numeric, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.properties import ForeignKey

from src.clothing_items.constants import (
    ClothingCategory,
    ClothingStatus,
    ClothingType,
    Formality,
    WarmthLevel,
)
from src.database import Base
from src.images.models import Image

if TYPE_CHECKING:
    from src.outfits.models import Outfit
    from src.users.models import User


class ClothingItem(Base):
    __tablename__ = "clothing_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(String(100))

    image_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("images.id", name="fk_clothing_items_image_id", ondelete="RESTRICT"),
        unique=True,
    )

    image: Mapped[Image] = relationship()

    category: Mapped[ClothingCategory] = mapped_column(SAEnum(ClothingCategory))

    clothing_type: Mapped[ClothingType] = mapped_column(SAEnum(ClothingType))

    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))

    purchase_date: Mapped[date | None] = mapped_column(Date)

    warmth_level: Mapped[WarmthLevel | None] = mapped_column(SAEnum(WarmthLevel))

    formality: Mapped[Formality | None] = mapped_column(SAEnum(Formality))

    status: Mapped[ClothingStatus] = mapped_column(
        SAEnum(ClothingStatus),
        default=ClothingStatus.ACTIVE,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="clothing_items")

    outfits: Mapped[list["Outfit"]] = relationship(
        secondary="outfit_clothing_items",
        back_populates="clothing_items",
    )
