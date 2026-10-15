"""Focused tests for clothing item creation and partial updates."""

import os
import unittest
import uuid
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

with patch.dict(
    os.environ, {"DATABASE_URL": "postgresql+asyncpg://test:test@localhost/test"}
):
    from src.auth import models as auth_models  # noqa: F401
    from src.calendar_entries import models as calendar_models  # noqa: F401
    from src.clothing_items.constants import ClothingCategory, ClothingType
    from src.clothing_items.exceptions import (
        ClothingItemNotFound,
        InvalidCategoryForClothingType,
    )
    from src.clothing_items.models import ClothingItem, Color
    from src.clothing_items.schemas import ClothingItemCreate, ClothingItemUpdate
    from src.clothing_items.service import ClothingItemService
    from src.database import Base
    from src.outfits import models as outfit_models  # noqa: F401
    from src.users import models as user_models  # noqa: F401


class ClothingItemServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.db.add_all(
            [
                Color(id=1, name="Black", hex="#000000"),
                Color(id=2, name="White", hex="#FFFFFF"),
            ]
        )
        self.db.commit()

        self.session = Mock()
        self.session.scalar = AsyncMock(side_effect=self.db.scalar)
        self.session.scalars = AsyncMock(side_effect=self.db.scalars)
        self.session.add = self.db.add
        self.session.commit = AsyncMock(side_effect=self.db.commit)
        self.session.rollback = AsyncMock(side_effect=self.db.rollback)
        self.service = ClothingItemService(self.session)
        self.user_id = uuid.uuid4()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    async def test_create_item_assigns_owner_and_colors(self):
        data = ClothingItemCreate(
            name="Black tee",
            image_key="users/example/black-tee.jpg",
            category=ClothingCategory.TOP,
            clothing_type=ClothingType.SHORT_SLEEVE_T_SHIRT,
            purchase_price="20.00",
            purchase_date="2026-10-14",
            colors=[
                {"color_id": 1, "percent_coverage": 90},
                {"color_id": 2, "percent_coverage": 10},
            ],
        )

        item = await self.service.create_item(data=data, user_id=self.user_id)

        self.assertEqual(item.user_id, self.user_id)
        self.assertEqual(item.status.value, "active")
        self.assertEqual(len(item.colors), 2)
        self.assertEqual(item.colors[0].color.name, "Black")

    async def test_create_rejects_mismatched_category(self):
        data = ClothingItemCreate(
            name="Jeans",
            image_key="users/example/jeans.jpg",
            category=ClothingCategory.TOP,
            clothing_type=ClothingType.JEANS,
            purchase_price="50.00",
            purchase_date="2026-10-14",
        )

        with self.assertRaises(InvalidCategoryForClothingType):
            await self.service.create_item(data=data, user_id=self.user_id)

        self.assertIsNone(self.db.scalar(select(ClothingItem)))

    async def test_update_is_partial_and_derives_category_from_type(self):
        item = ClothingItem(
            user_id=self.user_id,
            name="Tee",
            image_key="users/example/tee.jpg",
            category=ClothingCategory.TOP,
            clothing_type=ClothingType.SHORT_SLEEVE_T_SHIRT,
        )
        self.db.add(item)
        self.db.commit()

        updated = await self.service.update_item(
            item_id=item.id,
            user_id=self.user_id,
            data=ClothingItemUpdate(clothing_type=ClothingType.JACKET),
        )

        self.assertEqual(updated.name, "Tee")
        self.assertEqual(updated.clothing_type, ClothingType.JACKET)
        self.assertEqual(updated.category, ClothingCategory.OUTERWEAR)

    async def test_update_hides_another_users_item(self):
        item = ClothingItem(
            user_id=uuid.uuid4(),
            name="Private",
            image_key="users/other/private.jpg",
            category=ClothingCategory.TOP,
            clothing_type=ClothingType.BLOUSE,
        )
        self.db.add(item)
        self.db.commit()

        with self.assertRaises(ClothingItemNotFound):
            await self.service.update_item(
                item_id=item.id,
                user_id=self.user_id,
                data=ClothingItemUpdate(name="Stolen"),
            )


if __name__ == "__main__":
    unittest.main()
