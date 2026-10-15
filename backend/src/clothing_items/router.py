from fastapi import APIRouter

from src.clothing_items.schemas import (
    ClothingItemCreate,
    ClothingItemResponse,
    ClothingItemUpdate,
)

clothing_items_router = APIRouter()


@clothing_items_router.get("/", response_model=ClothingItemResponse)
async def get_clothing_item():
    return


@clothing_items_router.post("/", response_model=ClothingItemCreate)
async def create_clothing_item():
    return


@clothing_items_router.get("/{item_id}", response_model=ClothingItemResponse)
async def get_specific_clothing_item():
    return


@clothing_items_router.patch("/{item_id}", response_model=ClothingItemUpdate)
async def update_clothing_item():
    return


@clothing_items_router.delete("/{item_id}")
async def delete_clothing_item():
    return
