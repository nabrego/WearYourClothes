from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base

if TYPE_CHECKING:
    from src.calendar_entries.models import CalendarEntry
    from src.clothing_items.models import ClothingItem
    from src.outfits.models import Outfit

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(
        String(255),
        unique=False,
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    clothing_items: Mapped[list["ClothingItem"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    outfits: Mapped[list["Outfit"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    calendar_entries: Mapped[list["CalendarEntry"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
