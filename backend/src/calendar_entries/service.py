from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio.session import AsyncSession

from src.calendar_entries.exceptions import (
    CalendarEntryConflict,
    CalendarEntryCreateError,
    CalendarEntryDeleteError,
    CalendarEntryNotFound,
    CalendarEntryUpdateError,
    InvalidCalendarEntryOutfit,
)
from src.calendar_entries.models import CalendarEntry
from src.calendar_entries.schemas import CalendarEntriesCreate, CalendarEntriesUpdate
from src.outfits.models import Outfit


class CalendarEntriesService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_entry(
        self,
        *,
        entry_id: int,
        user_id: UUID,
    ) -> CalendarEntry:
        statement = select(CalendarEntry).where(
            CalendarEntry.id == entry_id,
            CalendarEntry.user_id == user_id,
        )

        calendar_entry = await self.session.scalar(statement)
        if calendar_entry is None:
            raise CalendarEntryNotFound()

        return calendar_entry

    async def get_entries(self, *, user_id: UUID) -> list[CalendarEntry]:
        statement = (
            select(CalendarEntry)
            .where(CalendarEntry.user_id == user_id)
            .order_by(CalendarEntry.calendar_date.asc())
        )

        calendar_entries = await self.session.scalars(statement)

        return list(calendar_entries.all())

    async def create_entry(
        self,
        *,
        data: CalendarEntriesCreate,
        user_id: UUID,
    ) -> CalendarEntry:
        try:
            outfit_id = await self.session.scalar(
                select(Outfit.id).where(
                    Outfit.id == data.outfit_id,
                    Outfit.user_id == user_id,
                )
            )
            if outfit_id is None:
                raise InvalidCalendarEntryOutfit()

            calendar_entry = CalendarEntry(
                user_id=user_id,
                **data.model_dump(),
            )
            self.session.add(calendar_entry)
            await self.session.commit()
        except InvalidCalendarEntryOutfit:
            await self.session.rollback()
            raise
        except IntegrityError as exc:
            await self.session.rollback()
            raise CalendarEntryConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise CalendarEntryCreateError() from exc

        return await self.get_entry(entry_id=calendar_entry.id, user_id=user_id)

    async def update_entry(
        self,
        *,
        entry_id: int,
        user_id: UUID,
        data: CalendarEntriesUpdate,
    ) -> CalendarEntry:
        calendar_entry = await self.get_entry(entry_id=entry_id, user_id=user_id)
        changes = data.model_dump(exclude_unset=True)

        try:
            if "outfit_id" in changes:
                outfit_id = await self.session.scalar(
                    select(Outfit.id).where(
                        Outfit.id == changes["outfit_id"],
                        Outfit.user_id == user_id,
                    )
                )
                if outfit_id is None:
                    raise InvalidCalendarEntryOutfit()

            for field, value in changes.items():
                setattr(calendar_entry, field, value)

            await self.session.commit()
        except InvalidCalendarEntryOutfit:
            await self.session.rollback()
            raise
        except IntegrityError as exc:
            await self.session.rollback()
            raise CalendarEntryConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise CalendarEntryUpdateError() from exc

        return await self.get_entry(entry_id=calendar_entry.id, user_id=user_id)

    async def delete_entry(self, *, entry_id: int, user_id: UUID) -> None:
        calendar_entry = await self.get_entry(entry_id=entry_id, user_id=user_id)

        try:
            await self.session.delete(calendar_entry)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise CalendarEntryDeleteError() from exc
