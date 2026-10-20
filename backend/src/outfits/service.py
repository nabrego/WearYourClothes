from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import selectinload

from src.clothing_items.models import ClothingItem, ClothingItemColor
from src.outfits.exceptions import (
    InvalidOutfitComposition,
    InvalidOutfitSelection,
    OutfitCreateError,
    OutfitDeleteError,
    OutfitNotFound,
    OutfitUpdateError,
)
from src.outfits.models import Outfit
from src.outfits.schemas import OutfitCreate, OutfitUpdate
from src.outfits.validation import validate_outfit_composition


class OutfitsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_outfit(
        self,
        *,
        outfit_id: int,
        user_id: UUID,
    ) -> Outfit:
        statement = (
            select(Outfit)
            .where(
                Outfit.id == outfit_id,
                Outfit.user_id == user_id,
            )
            .options(
                selectinload(Outfit.clothing_items)
                .selectinload(ClothingItem.colors)
                .selectinload(ClothingItemColor.color),
                selectinload(Outfit.calendar_entries),
            )
        )

        outfit = await self.session.scalar(statement)
        if outfit is None:
            raise OutfitNotFound()

        return outfit

    async def get_outfits(
        self,
        *,
        user_id: UUID,
    ) -> list[Outfit]:
        statement = (
            select(Outfit)
            .where(Outfit.user_id == user_id)
            .options(
                selectinload(Outfit.clothing_items)
                .selectinload(ClothingItem.colors)
                .selectinload(ClothingItemColor.color),
                selectinload(Outfit.calendar_entries),
            )
        )

        outfits = await self.session.scalars(statement)

        return list(outfits.all())

    async def create_outfit(
        self,
        *,
        outfit_data: OutfitCreate,
        user_id: UUID,
    ) -> Outfit:
        if len(outfit_data.clothing_item_ids) != len(
            set(outfit_data.clothing_item_ids)
        ):
            raise InvalidOutfitSelection()

        try:
            result = await self.session.scalars(
                select(ClothingItem).where(
                    ClothingItem.id.in_(outfit_data.clothing_item_ids),
                    ClothingItem.user_id == user_id,
                )
            )
            clothing_items = list(result.all())

            selected_ids = {item.id for item in clothing_items}
            if selected_ids != set(outfit_data.clothing_item_ids):
                raise InvalidOutfitSelection()

            validate_outfit_composition(clothing_items)

            outfit = Outfit(
                user_id=user_id,
                is_favorite=outfit_data.is_favorite,
                clothing_items=clothing_items,
            )

            self.session.add(outfit)
            await self.session.commit()
        except (InvalidOutfitComposition, InvalidOutfitSelection):
            await self.session.rollback()
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise OutfitCreateError() from exc

        return await self.get_outfit(outfit_id=outfit.id, user_id=user_id)

    async def update_outfit(
        self,
        *,
        outfit_data: OutfitUpdate,
        outfit_id: int,
        user_id: UUID,
    ) -> Outfit:
        outfit = await self.get_outfit(outfit_id=outfit_id, user_id=user_id)
        changes = outfit_data.model_dump(exclude_unset=True)
        clothing_item_ids = changes.pop("clothing_item_ids", None)

        try:
            if clothing_item_ids is not None:
                if len(clothing_item_ids) != len(set(clothing_item_ids)):
                    raise InvalidOutfitSelection()

                result = await self.session.scalars(
                    select(ClothingItem).where(
                        ClothingItem.id.in_(clothing_item_ids),
                        ClothingItem.user_id == user_id,
                    )
                )
                clothing_items = list(result.all())

                selected_ids = {item.id for item in clothing_items}
                if selected_ids != set(clothing_item_ids):
                    raise InvalidOutfitSelection()

                validate_outfit_composition(clothing_items)
                outfit.clothing_items = clothing_items

            for field, value in changes.items():
                setattr(outfit, field, value)

            await self.session.commit()
        except (InvalidOutfitComposition, InvalidOutfitSelection):
            await self.session.rollback()
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise OutfitUpdateError() from exc

        return await self.get_outfit(outfit_id=outfit.id, user_id=user_id)

    async def delete_outfit(
        self,
        *,
        outfit_id: int,
        user_id: UUID,
    ) -> None:
        outfit = await self.get_outfit(outfit_id=outfit_id, user_id=user_id)

        try:
            await self.session.delete(outfit)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise OutfitDeleteError() from exc
