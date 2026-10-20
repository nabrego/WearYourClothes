"""Focused tests for user-scoped calendar entry operations."""

import os
import unittest
import uuid
from datetime import date
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

with patch.dict(
    os.environ, {"DATABASE_URL": "postgresql+asyncpg://test:test@localhost/test"}
):
    from src.auth import models as auth_models  # noqa: F401
    from src.calendar_entries.exceptions import (
        CalendarEntryConflict,
        CalendarEntryNotFound,
        InvalidCalendarEntryOutfit,
    )
    from src.calendar_entries.models import CalendarEntry
    from src.calendar_entries.schemas import (
        CalendarEntriesCreate,
        CalendarEntriesUpdate,
    )
    from src.calendar_entries.service import CalendarEntriesService
    from src.clothing_items import models as clothing_item_models  # noqa: F401
    from src.database import Base
    from src.outfits.models import Outfit
    from src.users import models as user_models  # noqa: F401


class CalendarEntryServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)

        self.session = Mock()
        self.session.scalar = AsyncMock(side_effect=self.db.scalar)
        self.session.scalars = AsyncMock(side_effect=self.db.scalars)
        self.session.add = self.db.add
        self.session.delete = AsyncMock(side_effect=self.db.delete)
        self.session.commit = AsyncMock(side_effect=self.db.commit)
        self.session.rollback = AsyncMock(side_effect=self.db.rollback)
        self.service = CalendarEntriesService(self.session)

        self.user_id = uuid.uuid4()
        self.outfit = Outfit(user_id=self.user_id, is_favorite=False)
        self.db.add(self.outfit)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    async def test_create_entry_assigns_owner(self):
        entry = await self.service.create_entry(
            data=CalendarEntriesCreate(
                outfit_id=self.outfit.id,
                calendar_date="2026-10-17",
            ),
            user_id=self.user_id,
        )

        self.assertEqual(entry.user_id, self.user_id)
        self.assertEqual(entry.outfit_id, self.outfit.id)

    async def test_create_rejects_another_users_outfit(self):
        other_outfit = Outfit(user_id=uuid.uuid4(), is_favorite=False)
        self.db.add(other_outfit)
        self.db.commit()

        with self.assertRaises(InvalidCalendarEntryOutfit):
            await self.service.create_entry(
                data=CalendarEntriesCreate(
                    outfit_id=other_outfit.id,
                    calendar_date="2026-10-17",
                ),
                user_id=self.user_id,
            )

    async def test_create_rejects_duplicate_date(self):
        data = CalendarEntriesCreate(
            outfit_id=self.outfit.id,
            calendar_date="2026-10-17",
        )
        await self.service.create_entry(data=data, user_id=self.user_id)

        with self.assertRaises(CalendarEntryConflict):
            await self.service.create_entry(data=data, user_id=self.user_id)

    async def test_update_is_partial(self):
        entry = await self.service.create_entry(
            data=CalendarEntriesCreate(
                outfit_id=self.outfit.id,
                calendar_date="2026-10-17",
            ),
            user_id=self.user_id,
        )

        updated = await self.service.update_entry(
            entry_id=entry.id,
            user_id=self.user_id,
            data=CalendarEntriesUpdate(calendar_date="2026-10-18"),
        )

        self.assertEqual(updated.outfit_id, self.outfit.id)
        self.assertEqual(updated.calendar_date.isoformat(), "2026-10-18")

    async def test_delete_entry(self):
        entry = await self.service.create_entry(
            data=CalendarEntriesCreate(
                outfit_id=self.outfit.id,
                calendar_date="2026-10-17",
            ),
            user_id=self.user_id,
        )

        await self.service.delete_entry(
            entry_id=entry.id,
            user_id=self.user_id,
        )

        self.assertIsNone(
            self.db.scalar(select(CalendarEntry).where(CalendarEntry.id == entry.id))
        )

    async def test_delete_hides_another_users_entry(self):
        other_entry = CalendarEntry(
            user_id=uuid.uuid4(),
            outfit_id=self.outfit.id,
            calendar_date=date(2026, 10, 17),
        )
        self.db.add(other_entry)
        self.db.commit()

        with self.assertRaises(CalendarEntryNotFound):
            await self.service.delete_entry(
                entry_id=other_entry.id,
                user_id=self.user_id,
            )

        self.assertIsNotNone(
            self.db.scalar(
                select(CalendarEntry).where(CalendarEntry.id == other_entry.id)
            )
        )


if __name__ == "__main__":
    unittest.main()
