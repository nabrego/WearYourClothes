from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import selectinload

from src.clothing_items.constants import TYPE_CATEGORY
from src.clothing_items.exceptions import (
    ClothingItemConflict,
    ClothingItemCreateError,
    ClothingItemDeleteError,
    ClothingItemNotFound,
    ClothingItemUpdateError,
    InvalidCategoryForClothingType,
    InvalidColorSelection,
)
from src.clothing_items.models import ClothingItem, ClothingItemColor, Color
from src.clothing_items.schemas import ClothingItemCreate, ClothingItemUpdate
from src.images.constants import ImageStatus
from src.images.exceptions import ImageNotFound, ImageNotReady
from src.images.models import Image


class ClothingItemService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _get_attachable_image(
        self, *, image_id: UUID, user_id: UUID, item_id: int | None = None
    ) -> Image:
        # Coordinate attachment with ImageService.delete_image's row lock.
        image = await self.session.scalar(
            select(Image)
            .where(Image.id == image_id, Image.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if image is None:
            raise ImageNotFound()
        if image.status != ImageStatus.READY or image.object_key is None:
            raise ImageNotReady()
        statement = select(ClothingItem.id).where(ClothingItem.image_id == image_id)
        if item_id is not None:
            statement = statement.where(ClothingItem.id != item_id)
        if await self.session.scalar(statement) is not None:
            raise ClothingItemConflict()
        return image

    async def get_item(self, *, item_id: int, user_id: UUID) -> ClothingItem:
        statement = (
            select(ClothingItem)
            .where(
                ClothingItem.id == item_id,
                ClothingItem.user_id == user_id,
            )
            .options(
                selectinload(ClothingItem.colors).selectinload(ClothingItemColor.color)
            )
        )

        clothing_item = await self.session.scalar(statement)
        if clothing_item is None:
            raise ClothingItemNotFound()

        return clothing_item

    async def get_items(self, *, user_id: UUID) -> list[ClothingItem]:
        statement = (
            select(ClothingItem)
            .where(
                ClothingItem.user_id == user_id,
            )
            .options(
                selectinload(ClothingItem.colors).selectinload(ClothingItemColor.color)
            )
            .order_by(ClothingItem.created_at.desc())
        )

        clothing_items = await self.session.scalars(statement)

        return list(clothing_items.all())

    async def create_item(
        self,
        *,
        data: ClothingItemCreate,
        user_id: UUID,
    ) -> ClothingItem:
        if TYPE_CATEGORY[data.clothing_type] != data.category:
            raise InvalidCategoryForClothingType()

        color_data = data.colors
        color_ids = [entry.color_id for entry in color_data]
        if len(color_ids) != len(set(color_ids)):
            raise InvalidColorSelection()

        try:
            await self._get_attachable_image(image_id=data.image_id, user_id=user_id)
            if color_ids:
                existing_color_ids = set(
                    await self.session.scalars(
                        select(Color.id).where(Color.id.in_(color_ids))
                    )
                )
                if existing_color_ids != set(color_ids):
                    raise InvalidColorSelection()

            item_values = data.model_dump(exclude={"colors", "status"})
            if data.status is not None:
                item_values["status"] = data.status

            item = ClothingItem(user_id=user_id, **item_values)
            item.colors = [
                ClothingItemColor(
                    color_id=entry.color_id,
                    percent_coverage=entry.percent_coverage,
                )
                for entry in color_data
            ]

            self.session.add(item)
            await self.session.commit()
        except (
            InvalidColorSelection,
            ImageNotFound,
            ImageNotReady,
            ClothingItemConflict,
        ):
            await self.session.rollback()
            raise
        except IntegrityError as exc:
            await self.session.rollback()
            raise ClothingItemConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ClothingItemCreateError() from exc

        return await self.get_item(item_id=item.id, user_id=user_id)

    async def update_item(
        self,
        *,
        item_id: int,
        user_id: UUID,
        data: ClothingItemUpdate,
    ) -> ClothingItem:
        item = await self.get_item(item_id=item_id, user_id=user_id)
        changes = data.model_dump(exclude_unset=True)

        requested_type = changes.get("clothing_type", item.clothing_type)
        requested_category = changes.get("category")

        if "clothing_type" in changes and "category" not in changes:
            changes["category"] = TYPE_CATEGORY[requested_type]
        elif (
            requested_category is not None
            and TYPE_CATEGORY[requested_type] != requested_category
        ):
            raise InvalidCategoryForClothingType()

        try:
            if data.image_id is not None:
                image = await self._get_attachable_image(
                    image_id=data.image_id, user_id=user_id, item_id=item_id
                )
                item.image = image
            for field, value in changes.items():
                setattr(item, field, value)
            await self.session.commit()
        except (ImageNotFound, ImageNotReady, ClothingItemConflict):
            await self.session.rollback()
            raise
        except IntegrityError as exc:
            await self.session.rollback()
            raise ClothingItemConflict() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ClothingItemUpdateError() from exc

        return await self.get_item(item_id=item.id, user_id=user_id)

    async def delete_item(self, *, item_id: int, user_id: UUID) -> None:
        clothing_item = await self.get_item(item_id=item_id, user_id=user_id)

        try:
            await self.session.delete(clothing_item)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ClothingItemDeleteError() from exc
