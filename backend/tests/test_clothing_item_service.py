"""Focused tests for clothing item creation and partial updates."""

import os
import unittest
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

from pydantic import ValidationError
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

with patch.dict(
    os.environ, {"DATABASE_URL": "postgresql+asyncpg://test:test@localhost/test"}
):
    from src.auth import models as auth_models  # noqa: F401
    from src.calendar_entries import models as calendar_models  # noqa: F401
    from src.clothing_items.constants import ClothingCategory, ClothingType
    from src.clothing_items.exceptions import (
        ClothingItemConflict,
        ClothingItemNotFound,
        InvalidCategoryForClothingType,
    )
    from src.clothing_items.models import ClothingItem, Color
    from src.clothing_items.schemas import ClothingItemCreate, ClothingItemUpdate
    from src.clothing_items.service import ClothingItemService
    from src.database import Base
    from src.images.constants import ImageStatus
    from src.images.exceptions import ImageNotFound, ImageNotReady
    from src.images.models import Image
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
        self.image = self.ready_image()

    def ready_image(self, user_id=None):
        image_id = uuid.uuid4()
        image = Image(
            id=image_id,
            user_id=user_id or self.user_id,
            original_filename="shirt.webp",
            staging_key=f"staging/{image_id}",
            object_key=f"images/{image_id}.webp",
            content_type="image/webp",
            size_bytes=100,
            status=ImageStatus.READY,
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
        self.db.add(image)
        self.db.commit()
        return image

    def create_data(self, **changes):
        return ClothingItemCreate(
            **(
                {
                    "name": "Shirt",
                    "image_id": self.image.id,
                    "category": ClothingCategory.TOP,
                    "clothing_type": ClothingType.SHORT_SLEEVE_T_SHIRT,
                    "purchase_price": "20.00",
                    "purchase_date": "2026-10-14",
                }
                | changes
            )
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    async def test_create_item_assigns_owner_and_colors(self):
        data = ClothingItemCreate(
            name="Black tee",
            image_id=self.image.id,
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
        self.assertEqual(item.image_id, self.image.id)
        self.assertEqual(item.image.id, self.image.id)
        self.assertEqual(item.status.value, "active")
        self.assertEqual(len(item.colors), 2)
        self.assertEqual(item.colors[0].color.name, "Black")

    async def test_create_rejects_mismatched_category(self):
        data = ClothingItemCreate(
            name="Jeans",
            image_id=self.image.id,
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
            image_id=self.image.id,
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
            image_id=self.image.id,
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

    async def test_attachment_hides_missing_and_other_users_images(self):
        other = self.ready_image(user_id=uuid.uuid4())
        for image_id in (uuid.uuid4(), other.id):
            with self.assertRaises(ImageNotFound):
                await self.service.create_item(
                    data=self.create_data(image_id=image_id), user_id=self.user_id
                )
        self.assertIsNone(self.db.scalar(select(ClothingItem)))

    async def test_only_ready_images_with_final_objects_can_be_attached(self):
        for status in (
            ImageStatus.PENDING,
            ImageStatus.UPLOADED,
            ImageStatus.PROCESSING,
            ImageStatus.FAILED,
            ImageStatus.DELETING,
        ):
            self.image.status = status
            self.db.commit()
            with self.assertRaises(ImageNotReady):
                await self.service.create_item(
                    data=self.create_data(), user_id=self.user_id
                )
        self.image.status = ImageStatus.READY
        self.image.object_key = None
        self.db.commit()
        with self.assertRaises(ImageNotReady):
            await self.service.create_item(
                data=self.create_data(), user_id=self.user_id
            )

    async def test_image_cannot_be_shared_between_clothing_items(self):
        await self.service.create_item(data=self.create_data(), user_id=self.user_id)
        with self.assertRaises(ClothingItemConflict):
            await self.service.create_item(
                data=self.create_data(), user_id=self.user_id
            )

    async def test_replace_image_keeps_old_image_for_explicit_cleanup(self):
        item = await self.service.create_item(
            data=self.create_data(), user_id=self.user_id
        )
        old_id = self.image.id
        self.assertEqual(item.image.id, old_id)
        replacement = self.ready_image()
        updated = await self.service.update_item(
            item_id=item.id,
            user_id=self.user_id,
            data=ClothingItemUpdate(image_id=replacement.id),
        )
        self.assertEqual(updated.image_id, replacement.id)
        self.assertEqual(updated.image.id, replacement.id)
        self.assertIsNotNone(self.db.get(Image, old_id))
        # Reusing the item's own current image is idempotent.
        await self.service.update_item(
            item_id=item.id,
            user_id=self.user_id,
            data=ClothingItemUpdate(image_id=replacement.id),
        )

    async def test_rejected_replacement_preserves_existing_attachment(self):
        item = await self.service.create_item(
            data=self.create_data(), user_id=self.user_id
        )
        item_id, image_id = item.id, self.image.id
        other = self.ready_image(user_id=uuid.uuid4())
        with self.assertRaises(ImageNotFound):
            await self.service.update_item(
                item_id=item_id,
                user_id=self.user_id,
                data=ClothingItemUpdate(image_id=other.id, name="Changed"),
            )
        self.assertEqual(self.db.get(ClothingItem, item_id).image_id, image_id)
        self.assertEqual(self.db.get(ClothingItem, item_id).name, "Shirt")

    async def test_replacement_cannot_take_another_items_image(self):
        first = await self.service.create_item(
            data=self.create_data(), user_id=self.user_id
        )
        first_id, first_image_id = first.id, first.image_id
        replacement = self.ready_image()
        await self.service.create_item(
            data=self.create_data(image_id=replacement.id), user_id=self.user_id
        )
        with self.assertRaises(ClothingItemConflict):
            await self.service.update_item(
                item_id=first_id,
                user_id=self.user_id,
                data=ClothingItemUpdate(image_id=replacement.id),
            )
        self.assertEqual(self.db.get(ClothingItem, first_id).image_id, first_image_id)

    async def test_database_enforces_unique_image_attachment(self):
        await self.service.create_item(data=self.create_data(), user_id=self.user_id)
        self.db.add(
            ClothingItem(
                user_id=self.user_id,
                name="Duplicate",
                image_id=self.image.id,
                category=ClothingCategory.TOP,
                clothing_type=ClothingType.SHORT_SLEEVE_T_SHIRT,
            )
        )
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    async def test_foreign_key_prevents_deleting_an_attached_image_record(self):
        await self.service.create_item(data=self.create_data(), user_id=self.user_id)
        self.db.execute(text("PRAGMA foreign_keys=ON"))
        self.db.delete(self.image)
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_requests_require_image_id_and_reject_arbitrary_keys(self):
        with self.assertRaises(ValidationError):
            self.create_data(image_key="someone/elses/image")
        with self.assertRaises(ValidationError):
            ClothingItemUpdate(image_key="someone/elses/image")
        with self.assertRaises(ValidationError):
            ClothingItemUpdate(image_id=None)


if __name__ == "__main__":
    unittest.main()
