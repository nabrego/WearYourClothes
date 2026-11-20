from fastapi import HTTPException, status


class ImageCreateError(Exception):
    """The upload record or upload URL could not be created."""


class ImageUpdateError(Exception):
    """The image could not be updated."""


class ImageDeleteError(Exception):
    """The image could not be deleted."""


class ImageNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, "Image not found")


class ImageConflict(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT, "Image is in use or cannot be modified"
        )


class ImageNotReady(HTTPException):
    def __init__(self) -> None:
        super().__init__(status.HTTP_409_CONFLICT, "Image is not ready for download")


class ImageUploadExpired(HTTPException):
    def __init__(self) -> None:
        super().__init__(status.HTTP_410_GONE, "Image upload has expired")


class TooManyUnfinishedImages(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many images are still uploading or processing. "
            "Wait for them to finish and try again.",
        )


class InvalidImageUpload(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Uploaded object is missing or does not match the declared type and size",
        )


class ImageStorageUnavailable(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Image storage is unavailable. Please try again.",
        )


class UnableToCreateImage(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Unable to create image. Please try again.",
        )


class UnableToUpdateImage(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Unable to update image. Please try again.",
        )


class UnableToDeleteImage(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Unable to delete image. Please try again.",
        )
