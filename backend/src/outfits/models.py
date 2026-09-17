import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Column, Table
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.properties import ForeignKey

from src.database import Base

if TYPE_CHECKING:
    from src.calendar_entries.models import CalendarEntry
    from src.clothing_items.models import ClothingItem
    from src.users.models import User

outfit_clothing_items = Table(
    "outfit_clothing_items",
    Base.metadata,
    Column("outfit_id", ForeignKey("outfits.id"), primary_key=True),
    Column("clothing_item_id", ForeignKey("clothing_items.id"), primary_key=True),
)


class Outfit(Base):
    __tablename__ = "outfits"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    is_favorite: Mapped[bool | None]

    user: Mapped["User"] = relationship(
        back_populates="outfits"
    )

    clothing_items: Mapped[list["ClothingItem"]] = relationship(
        secondary=outfit_clothing_items,
        back_populates="outfits",
    )

    calendar_entries: Mapped[list["CalendarEntry"]] = relationship(
        back_populates="outfit",
        cascade="all, delete-orphan",
    )
