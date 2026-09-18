import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.properties import ForeignKey

from src.database import Base

if TYPE_CHECKING:
    from src.outfits.models import Outfit
    from src.users.models import User


class CalendarEntry(Base):
    __tablename__ = "calendar_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "calendar_date", name="uq_calendar_entries_user_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    outfit_id: Mapped[int] = mapped_column(
        ForeignKey("outfits.id"),
        nullable=False,
    )

    calendar_date: Mapped[date] = mapped_column(Date, nullable=False)

    user: Mapped["User"] = relationship(
        back_populates="calendar_entries"
    )

    outfit: Mapped["Outfit"] = relationship(
        back_populates="calendar_entries"
    )
