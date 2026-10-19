import uuid
from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.trips.models import Trip

if TYPE_CHECKING:
    from src.calendar_entries.models import CalendarEntry
    from src.clothing_items.models import ClothingItem
    from src.outfits.models import Outfit


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    google_sub: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
    )

    display_name: Mapped[str] = mapped_column(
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

    onboarding_completed: Mapped[bool] = mapped_column(default=False)

    trips: Mapped[list["Trip"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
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
