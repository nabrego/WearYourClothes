import enum
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Integer, Numeric, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.properties import ForeignKey

from src.database import Base

if TYPE_CHECKING:
    from src.outfits.models import Outfit
    from src.users.models import User


class ClothingCategory(str, enum.Enum):
    TOP = "top"
    BOTTOM = "bottom"
    OUTERWEAR = "outerwear"
    FOOTWEAR = "footwear"
    ACCESSORY = "accessory"


class WarmthLevel(str, enum.Enum):
    LIGHT = "light"
    MEDIUM = "medium"
    HEAVY = "heavy"


class Formality(str, enum.Enum):
    CASUAL = "casual"
    ATHLETIC = "athletic"
    BUSINESS = "business"
    FORMAL = "formal"


class ClothingStatus(str, enum.Enum):
    ACTIVE = "active"
    RETIRED = "retired"
    DONATED = "donated"


class ClothingItem(Base):
    __tablename__ = "clothing_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    name: Mapped[str | None] = mapped_column(String(100))

    image_key: Mapped[str] = mapped_column(String(512), unique=True)

    category: Mapped[ClothingCategory] = mapped_column(SAEnum(ClothingCategory))

    subcategory: Mapped[str | None] = mapped_column(String(50))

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

    user: Mapped["User"] = relationship(
        back_populates="clothing_items"
    )

    colors: Mapped[list["ClothingItemColor"]] = relationship(
        back_populates="clothing_item",
        cascade="all, delete-orphan",
    )

    outfits: Mapped[list["Outfit"]] = relationship(
        secondary="outfit_clothing_items",
        back_populates="clothing_items",
    )

class Color(Base):
    __tablename__ = "colors"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    hex: Mapped[str] = mapped_column(
        String(7),
        unique=True,
        nullable=False,
    )

    # Allows us to navigate from color to clothing_item
    clothing_associations: Mapped[list["ClothingItemColor"]] = relationship(
        back_populates="color"
    )



class ClothingItemColor(Base):
    __tablename__ = "clothing_item_colors"

    clothing_item_id: Mapped[int] = mapped_column(
        ForeignKey("clothing_items.id"),
        primary_key=True,
    )

    color_id: Mapped[int] = mapped_column(
        ForeignKey("colors.id"),
        primary_key=True,
    )

    percent_coverage: Mapped[int] = mapped_column(Integer)

    clothing_item: Mapped[ClothingItem] = relationship(
        back_populates="colors"
    )

    color: Mapped[Color] = relationship(
        back_populates="clothing_associations"
    )
