from fastapi import HTTPException, status


class OutfitCreateError(Exception):
    """The outfit could not be created."""


class OutfitUpdateError(Exception):
    """The outfit could not be updated."""


class OutfitDeleteError(Exception):
    """The outfit could not be deleted"""


class UnableToCreateOutfit(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create outfit. Please try again.",
        )


class UnableToUpdateOutfit(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update outfit. Please try again.",
        )


class UnableToDeleteOutfit(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete outfit. Please try again.",
        )


class OutfitNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outfit not found.",
        )


class OutfitClothingItemLimitExceeded(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Outfit clothing item limit exceeded.",
        )


class InvalidOutfitSelection(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="One or more selected clothing items in the outfit is invalid.",
        )


class InvalidOutfitComposition(HTTPException):
    def __init__(self, violations: list[str]) -> None:
        self.violations = violations
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "Invalid outfit composition.",
                "violations": violations,
            },
        )
