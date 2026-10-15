from fastapi import HTTPException, status


class ClothingItemCreateError(Exception):
    """The clothing item could not be created."""


class ClothingItemUpdateError(Exception):
    """The clothing item could not be updated."""


class ClothingItemDeleteError(Exception):
    """The clothing item could not be deleted."""


class ClothingItemNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found",
        )


class InvalidCategoryForClothingType(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Category does not match clothing type",
        )


class InvalidColorSelection(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="One or more selected colors are invalid",
        )


class ClothingItemConflict(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="A clothing item with this image already exists",
        )


class UnableToCreateClothingItem(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create clothing item. Please try again.",
        )


class UnableToUpdateClothingItem(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update clothing item. Please try again.",
        )


class UnableToDeleteClothingItem(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete clothing item. Please try again.",
        )
